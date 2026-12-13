# Testing strategy

Goal: the agent, not the human, finds almost all bugs. The human's time is reserved for things only
a human with the real game and real habits can judge (see HUMAN_CHECKPOINTS.md).

## Local gate (P1-T02)
`uv run python scripts/check.py` runs ruff format/check, pyright (`src/` and the gate;
strict on `src/ctstudio/core`), import-linter, pytest with coverage, xenon (core), then
vulture. It stops at the first failure unless `--all`; `--fast` skips pyright and
coverage only. The normal gate reads pytest-cov's JSON report from a temporary directory
and fails unless core statement coverage is ≥ 85% and GUI ≥ 60% (REVIEW_CHECKLIST §6);
`--fast` does not enforce coverage. Each step prints status and duration; failed steps
also print captured output and exit status. In GitHub Actions, failed pytest cases also emit
annotations with only the test file and function name (never parametrized values), so a failed
public check identifies the case without requiring access to restricted job logs.
`xenon (core)` is active from P1-T04, when
arrive. Before that it explicitly skipped: xenon itself returned 0 on an absent or empty
package. P1-T03 added empty `core`, `cli` and `gui` package markers for import-linter.
Import-linter's three contracts protect core↛GUI/CLI/PySide6, CLI↛GUI, and application↛`spikes`,
including external packages via `include_external_packages = True`.
The unit test AST-scans `blender_bridge` for imports outside stdlib/`bpy` and project code
(`src`, `scripts`, `tests`) for imports of throwaway `spikes`. Tests copy the skeleton and
insert forbidden imports, so "kept" is not vacuous.
The gate prepends its active venv to child PATH: pyright probes `python` for installed
packages, and otherwise misdiagnoses PySide6 as missing in a copied tree.
The dev dependency `pyright[nodejs]` includes Node as a wheel, avoiding a network
bootstrap on a clean CI machine. Tool configuration is in
`pyproject.toml`, with the import-linter root in `.importlinter`.

## 1. Layers and markers
| Layer | Location | Marker | Runs | Speed target |
|---|---|---|---|---|
| Unit (pure core logic) | `tests/unit/` | — | every `check.py` | whole suite < 20 s |
| Contract (fakes ↔ recorded real tool help/outputs) | `tests/contract/` | — | every `check.py` | < 5 s |
| GUI (pytest-qt, offscreen) | `tests/gui/` | `gui` | every `check.py` (CI both OS) | < 60 s |
| Integration (real tools from `.tools/`) | `tests/integration/` | `integration` | before commit when touching tools/pipelines; nightly CI | minutes |
| End-to-end (fixture `.blend` → SZS) | `tests/e2e/` | `slow`, `integration` | before phase gates; nightly CI | minutes |
| Real data (user's own tracks) | `tests/realdata/` | `realdata` | only when `local_fixtures/` exists | varies |
| Benchmarks | `tests/benchmarks/` | `benchmark` | phase gates, deep cleans | — |
| External-endpoint dependent | anywhere | `network` | nightly CI only, never `check.py` | varies |

A `network` test depends on something outside the repo being reachable. It must **skip with a
precise reason** naming the endpoint when that precondition fails, never fail and never pass
vacuously — an offline machine is not a broken build. `check.py` excludes the marker (P1-T02);
the nightly integration workflow is the only place it runs and must surface skip reasons rather
than report green (P1-T07). First instance: TD-001, RiiStudio's update check.

Every test file sets a timeout (`pytest-timeout`, default 30 s unit, 600 s integration; 900 s for
the Wine/emulator suites that drive GUIs). **`pytest-timeout` must be installed for those marks to
do anything** — without the plugin pytest reports `PytestUnknownMarkWarning` and the marks are
silently inert, which is how they shipped through P0 (found at the P0 gate). It is in P1-T01's dev
group and every documented run command; if a run warns about an unknown `timeout` mark, the plugin
is missing and nothing is protected.

## 2. Fake tools and recordings
- Fakes implement only the CLI surface we use and never guess: anything their recordings do
  not pin down exits **121** ("not modelled", a code no real tool here uses) before any output
  or write. They are launched through the *real* process runner, so the runner is exercised too.
  P2-T04b: `tests/fakes/fake_wiimm.py` (wszst create/list/check/minimap --auto, wkclt decode,
  wkmpt decode/encode, wimgt encode, plus `version`/`help`), `wiimm_cli.py` (getopt as the
  real tools parse it, from their recorded `--xhelp`: unknown option → exit 110, an option
  another command owns → exit 108). P2-T04c: `fake_rszst.py` (import-brres, BRRES↔JSON,
  dump-presets, four-mesh recorded DAE only, marker-bearing stand-in archives, CRLF on
  Windows) and `rszst_cli.py` (clap errors/options from recorded help). Both use
  `fake_runtime.py` (call log, outcomes and per-tool line ends) and `install.py`. P2-T04d:
  `fake_abmatt.py` replays 26 pinned Windows 1.3.2 operations: exact DAE/textures and
  small OBJ, copied/cmd-file BRRES stand-ins, valid/malformed existing destinations,
  absent `wimgt`, frozen-Python errors and getopt exits. The missing-wimgt conversion
  writes a distinct `NO-TEXTURES` marker, which downstream fakes refuse, rather than
  masquerading as the normal archive. A changed source/command/marker or unrecorded argv
  is refused (121). P2-T04e: `fake_blender.py` installs the seventh executable, runs
  byte-matched recorded Python scripts with the test interpreter and `sys.argv` as
  Blender receives it, and uses the recorded 5.2.2 banner/quit, exception status,
  missing-file diagnostics and exact known-good `.blend` bytes. A script requiring
  `bpy` fails with an honest `ModuleNotFoundError`, not false real-Blender success;
  unrecorded scripts, file bytes and flags fail 121 before execution. Bridge jobs must
  set a nonzero `--python-exit-code` because Blender returns 0 on Python exceptions.
- **`fake_tools_path`** (`tests/conftest.py`) installs real executables for the fakes once per
  session into a folder with a space and `é`, puts it first on PATH, and gives each test its
  own call log (`fake_tools_path.calls()` → tool, argv, cwd, in call order). One file per
  call: a shared append-only file lost lines when probes ran in parallel on Windows (the C
  runtime's `O_APPEND` is a seek then a write). Windows: pip's console
  launcher (distlib `t64.exe`, from the pip wheel bundled with CPython) + a zip, so they are real
  `.exe` files; Linux: an executable sh/Python polyglot (a `#!` line cannot hold a path with
  spaces).
- Archives a fake writes carry a marker; a fake refuses (121) to read a real
  SZS/KMP/TEX0/BRRES, so fake and real outputs never mix.
- `tests/fakes/recordings/<tool>/<version>/` store captured real outputs (`--help`, `version`,
  `check` on good/bad inputs). Parsers are unit-tested against recordings.
- Linux recordings (P2-T08b/e) come from `record-linux.yml` (manual, and on pushes that
  change it), never from a developer machine: it bootstraps the pinned tools on ubuntu-latest,
  sets rszst.exe up through Wine (`wine_rszst.py`, which also records it in
  `installed.json`), runs `record_tool_help.py` and `record_tool_outputs.py` for Wiimm's
  tools, Blender, rszst and ABMatt, and uploads the `linux-*.json` files as an artifact. It
  never pushes; a person downloads, reviews and commits them. Recorded text hides the run
  folder as `<work>`, the tools folder as `<tools>` and ABMatt's process id as `<pid>`.
  `tests/unit/test_linux_ops.py` requires the same cases, file effects and inputs as the
  Windows recording, and the same exit codes apart from two measured ways of reporting a
  failure (`exit(-1)` is 4294967295 on Windows and 255 on Linux; a frozen-Python ABMatt
  crash exits -1 on Windows and 1 on Linux). Printed text may differ only in its listed
  ways (slashes, build name, Blender build minute, getopt wording, auto-add folder, ABMatt's
  backslashes, traceback line numbers, PyInstaller wording and one helper name, and the
  order of rszst's threaded progress bars).
  On Linux the fakes repeat the Linux help/version text and Wiimm option index
  (`fake_runtime.LINUX_REPLAYED`, P2-T08c); operation runs stay on the Windows recording.
- `scripts/record_tool_outputs.py` (P2-T04b/e) runs per-tool case tables from
  `scripts/ops_cases.py` and `scripts/wiimm_adapter_cases.py` on the generated or retained
  fixtures. `<os>-ops.json` keeps output, exit code, file effects (created/changed and
  first bytes), and input sizes/heads. The Wiimm fixture KCL/KMP and PNG bytes are
  retained beside each affected recording, with full SHA-256 so re-recording checks
  them byte-for-byte. The P2-T05a directory, empty directory and empty archive cases
  capture a critical distinction: real empty checks exit 2 without a summary; fake
  prefixes exit 0 and the adapter refuses to call them clean. P2-T05b adds
  `analyze --json` rows; the fake replays them only for the recorded stage, empty
  directory and unsupported file, never for an archive. P2-T05c records eight TEX0
  formats and mipmap counts; file effects of TEX0 outputs include the parsed header so
  replay checks the fake's format, size and image count. Ubuntu CI verifies
  translated fake replay and recorded parser behavior, not native Linux Wiimm output.
  `test_fake_wiimm.py`, `test_fake_rszst.py`, `test_fake_abmatt.py` and
  `test_fake_blender.py` replay through the same runner. ABMatt's captured elapsed
  seconds and frozen-Python PID are replaced by `<duration>` and `[<pid>]`; Blender
  report elapsed time becomes
  `<elapsed>` (its build timestamp is preserved); work paths are masked.
  `ops_replay.py` checks exit/stderr/file effects exactly; stdout exactly except when a
  fake cannot compute real KMP/KCL findings (`wszst check` then exits 0 instead of 2).
  The rszst case table stores the exact DAE and four PNGs under
  `rszst/5.11.5/inputs/`, because its modelled import accepts only those bytes and the
  recorded option combinations. Fake archives/JSON/sidecars/presets require exact
  marker-bearing contents; altered ones exit 121. The Windows operation recording is
  translated for the Linux fake using both platforms' captured help/version banners and
  the runner's LF progress-line normalization. This is a fake contract, not evidence of
  the real Linux converter's operation output. A native Linux operation recording is
  still pending. Cases needing an OS's native path behaviour are not replayed on the
  other OS. The ABMatt table stores its DAE/four PNGs and measured minimal OBJ under
  `abmatt/1.3.2/inputs/`; no Linux help or native operation recording exists for that
  release. Ubuntu CI checks the Windows-recording contract under a Linux executable with
  LF/newline and exit(-1) translation, not the real Linux ABMatt output or file contents.
  Blender retains a byte-identical 109,783-byte generated `.blend` and scripts under
  `blender/5.2.2/inputs/`, so re-recording uses stable bytes even when fixture generation
  changes. Its Windows-only diagnostics are compared on Ubuntu with path separators
  translated deliberately; CI does not measure real Linux Blender. The real Blender
  `bpy.py` case is separately asserted to fail honestly under the no-`bpy` fake; it
  cannot be an exact-output replay. A live environment-driven script output proves
  execution rather than a hard-coded recorded effect.
- `scripts/record_tool_help.py` (P2-T04a) re-records `<os>-help.json` for every pinned CLI
  through the app's process runner, with LF newlines and the install folder replaced by
  `<tool-dir>`. It refuses a tool whose installed version differs from the catalogue pin.
  `tests/fakes/help_contract.py` reads those recordings (Wiimm option tables, clap, ABMatt's
  pipe table, Blender) into the flags each subcommand accepts. `test_help_contract.py` checks
  every argv template in TOOLS.md against them, so a misspelt flag, a flag borrowed from
  another subcommand, or an unrecorded subcommand fails. After a version bump: bootstrap,
  re-run the recorder, delete the old version folder. For Wiimm it also writes
  `<os>-options.json` (every command, alias and option with its argument kind, from `--xhelp`)
  for the fakes' option parser.
- Contract tests fail if an adapter emits a flag absent from the recorded help of the pinned version,
  or if a parser can't handle a recording. Upgrading a tool = add a new recording folder, re-run.

## 3. Fixtures
- **Synthetic, generated, deterministic** (`scripts/fixtures/`): fixture `.blend` (course, KCL,
  skybox collections; opaque/cutout/translucent/grayscale textures), fixture KMP (via `wkmpt`),
  crafted bad variants (non-POT textures, unflagged KCL objects, out-of-range coordinates, missing
  materials, corrupt KCL/KMP bytes).
- **No golden binaries of tool outputs** (they change with tool versions). Assert structure instead:
  `wszst list` contents, parsed `check` issues, `inspect` results (formats, material settings),
  KCL/KMP reader stats.
- Generated fixtures are cached under `tests/fixtures/generated/` keyed by generator hash.

## 4. Real data (optional, local only)
The human may place their own track projects/SZS files in `local_fixtures/` (gitignored) with a
`local_fixtures/README.md` describing each. Tests marked `realdata` auto-skip when absent. The real
Wiimms auto-add build/use test also carries this marker and runs at HC1; synthetic fixture builds
must not require an auto-add library. Never upload game-derived inputs or auto-add contents to CI
or commit them.

## 5. GUI testing
- `QT_QPA_PLATFORM=offscreen`, pytest-qt `qtbot`, wait on signals (`qtbot.waitSignal`) — never sleep.
- Every GUI test that shows a new screen state saves a screenshot to `tests/artifacts/screens/`
  (`widget.grab().save(...)`), kept local and never committed or uploaded. Screens are
  reviewed at gates (§5 of
  REVIEW_CHECKLIST) by the agent if it can view images, otherwise listed for the human at HCs.
  P1-T06 saves the dashboard (light, dark and 150% scale) and About (light/dark), reviewed locally.
  Windows Qt offscreen can report zero system fonts; `MainWindow` loads the installed Segoe UI
  only in that case, with a Linux DejaVu fallback, so test PNGs contain glyphs rather than boxes.
- The dev watchdog is enabled in GUI tests; any UI stall > 100 ms fails the test (allowlist startup).
- GL/preview tests **cannot use `QT_QPA_PLATFORM=offscreen`** — it cannot create a GL context at all
  (`QOpenGLWidget is not supported on this platform`, verified in S6/P0-T09). Run them under
  `xvfb-run` with `QT_QPA_PLATFORM=xcb`, which gives GL 4.5 core on llvmpipe. Non-GL widget tests keep
  using offscreen. A standalone `moderngl.create_context(standalone=True, backend="egl")` also works
  and needs no X server, so use it for pure-render checks with no Qt widget involved. Linux runners
  need `libgl-dev` (the unversioned `libGL.so`) as well as the runtime library. Skip with a clear
  reason if GL is unavailable on a runner, but never on the Linux integration job.

## 6. CI matrix
- `ci.yml` (every push/PR): ubuntu-latest + windows-latest · locked `uv sync`,
  `check.py` (unit, contract, gui) and an uploaded per-OS artifact containing coverage XML
  only. Generated GUI screenshots stay local and are not uploaded. Linux installs Qt runtime
  libraries plus DejaVu fonts.
- `integration.yml` (nightly UTC, manual, and pushes that change the workflow, reporter,
  bootstrap catalogue, skip list or code the real-tool tests import — every module an
  integration test file imports is in the push paths, `tests/unit/test_ci_workflows.py`
  checks it (P6-GATE); P2-T08a): both OSes bootstrap the real tools with
  `scripts/bootstrap_tools.py` (downloads cached by the catalogue's hash; Windows also the
  RiiStudio release), generate fixtures and S2 outputs, install Wine on Linux
  (`CTSTUDIO_RSZST_WINE=1` runs the Wine rszst route), then run
  `scripts/wine_rszst.py` on Linux (P2-T08d): it sets the same pinned rszst.exe up through
  CT Studio's own Wine route in `.tools/riistudio-wine/` with a `bin/rszst` launcher, which
  `scripts/tool_paths.py` uses when no native build exists, so the rszst tests run on Linux
  (only its self-named usage lines differ, `tool_paths.through_wine`). Then run
  `-m "(integration or network) and not slow"`. `scripts/ci_network.py --expected
  tests/integration/expected_skips.toml --os <os>` reads the JUnit XML: a skip is green only
  when the list names it for that OS with its reason (and says why); an unlisted skip, any
  failure, no passes, or a listed skip that stopped happening is red, so the list cannot
  rot. Every skip reason goes to the log, the job summary and annotations. It uploads JUnit
  XML. `slow` tests (the hour-long rszst source build, Dolphin, benchmarks) stay manual.
  Before the tests, `scripts/ci_blender.py check` (P6-T06) stops the job with one
  `::error::` line per problem when the Blender tests would skip or test another Blender:
  the Blender chosen by `CTSTUDIO_BLENDER_TOOL` (unset: `blender`) must be the catalogue's
  `REQUIRED_BLENDER` (5.2 LTS), installed and reporting that version, with the add-on
  checked out and the fixtures generated. A Blender that prints no version is reported with
  its exit code and first error line. Workflows name no Blender version (a unit test checks).
- `blender-compat.yml` (weekly, Mondays 04:41 UTC; manual; and pushes that change it, the
  catalogue, `ci_blender.py`, `tool_paths.py`, its skip list, `blender_bridge/` or
  `core/bridge/`; P6-T06, P6-GATE):
  both OSes run the Blender bridge integration tests (`tests/integration/test_*_blender.py`)
  with the catalogue's `COMPAT_BLENDER` (4.5 LTS, the oldest Blender core accepts:
  `core.bridge.issues.OLDEST_BLENDER`, kept in step by `tests/unit/test_ci_blender.py`).
  `ci_blender.py compat` sets `CTSTUDIO_BLENDER_TOOL` for the later steps, which install only
  Wiimm's tools, ABMatt and that Blender, generate the fixtures with it and check it
  (`check --compat`); `tool_paths.BLENDER` and `BLENDER_SERIES` follow the choice. No skip
  is allowed (`tests/integration/expected_skips_blender_compat.toml` is empty). Not a
  required check: a red run there means "4.5 users are affected", not "main is broken".
- `record-linux.yml` job `bridge` (manual, and pushes that change it; P6-T06): records the
  bridge failure recordings again with Linux Blender 5.2.2
  (`scripts/record_bridge_failures.py`, in place on the runner) and uploads them with
  `bridge-linux.diff` (their difference to the committed, Windows-made files) as the
  `linux-bridge-recordings` artifact (`linux-bridge-recordings-incomplete` when the job
  failed, so a partial set is never taken for the recording). It never pushes; a person
  compares. The recorder refuses to run with any Blender but `REQUIRED_BLENDER`, whose
  version names the recordings folder.
- `release.yml` (tags): packaging + packaged smoke tests (P12).
Windows CI is how Windows is validated continuously — the human only does Windows spot checks at HC2
and HC4.

## 7. What each phase must add
- New adapter operation → recording + parser unit test + integration test.
- New node → unit test with fakes (params → args, caching behaviour) + integration test.
- New GUI page → pytest-qt flow + screenshots (light/dark).
- New parser → corrupt-input tests (P13 adds hypothesis fuzzing).
- New heavy operation → benchmark.

## 8. Flaky tests policy
A flaky test is a bug. Quarantine only with a task ID and a date; fix within the phase.
