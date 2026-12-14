# Architecture Decision Records

Format: **Status** (Accepted / Provisional / Superseded) · Context · Decision · Consequences ·
Revisit when. Append new ADRs at the bottom; never rewrite history — supersede instead.

---

## ADR-001 — Python 3.12 + PySide6 (Qt Widgets) for the application
**Status:** Accepted
**Context:** Desktop app for Windows + Linux that mostly orchestrates external tools, watches files,
shows status, edits settings, and renders a simple 3D preview. Built primarily by LLM agents in a
Linux Docker container; must be testable headlessly. The Blender add-on and ABMatt are Python.
**Alternatives:**
- *Tauri (Rust + TS web UI):* small binaries, fast start; but two languages + IPC boundary increases
  agent error rate, WebKitGTK WebGL quirks on Linux, harder headless GUI testing.
- *C# + Avalonia:* good perf; BrawlLib is WinForms/.NET Framework so no real reuse; less agent fluency.
- *Electron:* heavy, no benefit over Tauri here.
**Decision:** Python 3.12, PySide6 Qt Widgets, numpy/Pillow for data work.
**Consequences:** Heavy lifting stays in native tools (wszst, rszst, Blender) so Python overhead is
irrelevant to build time; we must still guard start-up time (lazy imports) and keep the UI thread
free. Bundles are ~100–150 MB. Headless GUI tests via `QT_QPA_PLATFORM=offscreen` + pytest-qt.
**Revisit when:** packaged cold start misses budget after P13 optimisation, or preview needs exceed
what moderngl in Qt can do.

## ADR-002 — Qt-free core with CLI parity
**Status:** Accepted
**Decision:** All logic in `ctstudio.core` (no Qt). CLI exposes `new`, `status`, `build`, `doctor`,
`open`. GUI is a thin layer. import-linter enforces.
**Consequences:** Agent can test nearly everything without a display; power users can script builds.

## ADR-003 — External tools only via subprocess adapters
**Status:** Accepted
**Context:** ABMatt pins very old dependencies (PyQt5, numpy 1.19, pillow 9) that conflict with our
stack; RiiStudio and Wiimms are native binaries; licences vary.
**Decision:** Never import third-party track tools in-process. Run them as subprocesses through
typed adapters. ABMatt runs from its release binary or an isolated environment.
**Consequences:** Clean dependency tree and licence separation; small per-call overhead (acceptable).

## ADR-004 — Pluggable BRRES backend; rszst imports, ABMatt post-processes
**Status:** Accepted (decided by spike S3; was Provisional)
**Context:** Candidates:
- *RiiStudio CLI (`rszst`)*: `import-brres` from DAE/FBX, `--preset-path` material presets,
  `dump-presets`, `optimize`, `--model-name` (5.11.3+), `brres-to-json`/`json-to-brres` (5.11.2+,
  format may change between releases), fast SZS compression algorithms, best-in-class triangle
  strip/fan optimisation (fewer facepoints → less slowdown risk). Prebuilt for Windows/macOS; Linux
  must be built from source. Alpha software; development pace slowed after 2024. Licence must be
  checked before any redistribution.
- *ABMatt*: DAE/OBJ → BRRES, rich material command language (xlu, cull, blend, layers, TEX0
  formats), materials with matching names inherit previous settings on replace, creates map models.
  Releases for Windows/Linux; last release v1.3.2 (2022); needs `wimgt` on PATH.
- *BrawlCrate*: GUI only, no headless automation → escape hatch, not a backend.
**Hypothesis to test:** rszst for import (quality) + JSON or preset-based material edits; ABMatt as
fallback where rszst is unavailable and for minimap creation.
**Decision:** Define `BrresBackend` interface (import, inspect, apply material settings,
capture/reapply material state). Pick default per platform from S3 evidence.
**S3a evidence:** Alpha 5.11.5 (`09e5754`) builds on Linux with pinned Corrosion 0.4.10,
explicit `<memory>` inclusion and `libstdc++exp` linkage; no source patches.
Help/version and invalid arguments all exit 255 on Linux. See [SPIKES.md S3](dev/SPIKES.md#s3-brres-backend-bake-off-p0-t06a--p0-t06b).
**S3b decision (evidence: [SPIKES.md S3b](dev/SPIKES.md#s3b-fixture-bake-off-and-backend-decision-p0-t06b),
`tests/integration/test_brres_backends.py`):** `rszst` **imports**, ABMatt
**post-processes materials and builds minimaps**, on every platform. Decided by a
one-way interop wall, not preference: ABMatt reads an rszst BRRES, but rszst fails to
read an ABMatt BRRES (`Invalid quantization for normal data: U16`, exit 255). rszst is
also ~22x faster (0.013 s vs 0.293 s) and is the only one with a model-name flag and a
JSON round-trip. Both produce SZS files that pass `wszst check`.
**Consequences:** the pipeline direction is fixed — never feed ABMatt output to rszst.
Because Linux rszst needs a source build (S3a) and its licence is unresolved, ABMatt
must remain usable standalone; it converts, packs and validates on its own. The
interface is `import_model`, `inspect`, `apply_materials`, `capture_presets`
(as built in P7-T01a: `core/pipelines/brres_backend.py`, with captured edits reapplied by
`import_model` per ADR-012 and `inspect` reading the archive itself, `core/formats/brres.py`.
Consequence: steps after the import would overwrite reapplied edits, so material rules and
texture formats skip materials with captured presets (PHASE_07 P7-T05/P7-T07));
`set_texture_formats` is deliberately **not** in the ABMatt implementation because
`set tex0 format:` is a silent no-op there. *Amended P7-T01d (agent decision, owner may
overrule):* the ABMatt backend changes texture formats and mipmap counts through the Wiimm
route of P7-T01c (wimgt encodes, wszst swaps the TEX0 in), which never uses ABMatt's
`set tex0`; measured to keep an ABMatt conversion intact. Only capturing edits, and
reapplying captured ones, stay rszst-only.
**Distribution (human decision, 2026-09-18):** **never bundle RiiStudio.** CT Studio
ships *detection* plus a link to the official releases page, and an optional
**user-initiated** download from the upstream URL. It stays out of the installer, so
the unresolved licence (S3a) does not block anything. Asking the maintainer for an
explicit LICENSE is a **Phase 12 question**, not a prerequisite. This is why ABMatt
must stay usable standalone: a user who never downloads rszst still gets a working app.
**Revisit when:** a backend breaks on real tracks at HC2, rszst gains ABMatt-BRRES read
support, or the maintainer grants an explicit licence (P12).
**S5 exception (P0-T08):** the **minimap must use ABMatt, not rszst**. rszst's
`import-brres --model-name map` names the MDL0 but creates no `posLD`/`posRU` bones,
which the game requires; ABMatt creates them, keyed on the destination filename
containing a lowercase `map`. This is a component-level exception to "rszst imports",
recorded here so the P8-T03 implementation is not read as a violation.
See [SPIKES.md §S5](dev/SPIKES.md).

## ADR-005 — Project = plain folder + `ctstudio.toml`; app data in `.ctstudio/`
**Status:** Accepted
**Decision:** See ARCHITECTURE §5–6. Stage folder is directly consumable by `wszst create`.
**Consequences:** Projects are git-friendly and usable without the app; `.ctstudio/` can be deleted.

## ADR-006 — Incremental build graph with content-hash cache
**Status:** Accepted
**Decision:** Nodes with declared inputs/params/tool versions; blake2b cache keys; stat fast-path.
**Consequences:** Minimal redundant work, which is the main performance lever of this app.

## ADR-007 — Blender integration via headless bridge reusing Blender-MKW-Utilities
**Status:** Accepted (entry points confirmed by spike S2)
**Decision:** Add-on as pinned git submodule; `blender -b --factory-startup --python run_job.py`;
JSON job in, JSON export manifest out; one Blender launch per build. Live link (add-on panel that
exports to the project on demand/on save) is a later, optional task coordinated with the human,
because the add-on repo is theirs.

## ADR-008 — Preview with moderngl inside QOpenGLWidget; no BRRES rendering in v1
**Status:** Accepted (confirmed by spike S6, P0-T09)
**Decision:** Render collision, source geometry (`preview_mesh.npz`), minimap and KMP overlay.
**S6 evidence** ([SPIKES.md §S6](dev/SPIKES.md)): headless GL is **4.5 core** (Mesa/llvmpipe),
well past the 3.3 core target; a 200k-triangle interleaved VBO is 13.7 MB and uploads in
under 0.04 s; `QOpenGLWidget` hands moderngl a working context.
**Constraint this imposes on testing:** `QT_QPA_PLATFORM=offscreen` **cannot create a GL
context** (`QOpenGLWidget is not supported on this platform`). Viewport tests must run under
`xvfb-run` with `QT_QPA_PLATFORM=xcb`; the offscreen convention still applies to ordinary
widget tests. `libgl-dev` (for the `libGL.so` symlink) is required alongside the runtime
library or moderngl fails after Qt has already succeeded.
**Not settled by S6:** the ARCHITECTURE §15 preview budget (≥60 fps at 200k triangles on an
integrated GPU). llvmpipe managed ~10 fps, which is a software-rasteriser floor and neither
confirms nor refutes the budget — re-measure on real hardware at HC3.
**Revisit when:** users need to see final BRRES materials in-app (consider `rszst brres-to-json`),
or HC3 shows the §15 budget is missed on real hardware.

## ADR-009 — Licence GPL-3.0-or-later
**Status:** Accepted (confirmed by the human at HC0, 2026-09-22)
**Context:** Reusing code from Blender-MKW-Utilities (GPL-2.0-or-later) e.g. `kcl_parse.py` is
compatible with GPL-3.0-or-later. Tools are invoked as separate programs.
**Decision:** GPL-3.0-or-later; third-party notices maintained in `THIRD_PARTY_NOTICES.md`.
**P1-T08 provenance:** `LICENSE` is the verbatim GPLv3 text fetched from
https://www.gnu.org/licenses/gpl-3.0.txt and independently matched against the
GNU FTP mirror (SHA-256 `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986`).
The project-level "or later" choice is declared in the README and package metadata.
The 674-line canonical legal document cannot be shortened to meet a source-code file
budget without removing licence terms; do not edit or reflow it.

## ADR-010 — Dev tooling
**Status:** Accepted
uv, ruff (format+lint), pyright (strict for `core`, basic for `gui`), pytest (+qt, timeout, cov,
benchmark), import-linter, vulture, radon/xenon, pylint duplicate-code, pyinstrument/py-spy.
Single entry point `scripts/check.py` (cross-platform, no Makefile).

## ADR-011 — File watching with watchfiles
**Status:** Accepted
**Context:** QFileSystemWatcher loses track of files replaced by atomic saves and is Qt-bound.
**Decision:** watchfiles (Rust-backed, cross-platform) in core, bridged to Qt in gui.

## ADR-012 — Preserve external material edits by capture-and-reapply
**Status:** Accepted for the mechanism (spike S4, P0-T07); the *coverage* of that
mechanism stays provisional until HC2 confirms it against a real BrawlCrate edit.
**Decision:** Capture with `rszst dump-presets` into `overrides/captured/<component>/`;
reapply with `import-brres --preset-path` on the next regenerate. See ARCHITECTURE §8.
Always back up before overwrite.
**Why not the alternatives** (evidence: [SPIKES.md §S4](dev/SPIKES.md)): all three
candidate routes restore the edit, so the decision is made by failure modes, not
capability. ABMatt `copy`/`paste material` is **rejected as the primary mechanism**:
pasting onto a renamed material leaves the edit applied but deletes the orphaned
texture, exit code 0, and ABMatt 1.3.2's `-a`/`--auto-fix` flag cannot be used to
disable that (`-a 0` parses the value as a command). The JSON merge route is kept as
the **inspection/diff format**, not the capture format: its `.json` is not
self-contained (a `<stem>.bin` geometry sidecar must travel with it) and a
material-only merge silently drops SRT0 animations.
**Consequence the app must implement:** presets match on material name, and an
unmatched preset is skipped **silently**. Renaming a material in Blender therefore
orphans its captured edits with no warning from any tool. The regenerate step must
diff captured preset names against the regenerated material list and surface orphans
to the user.

### What preset capture preserves (HC0 follow-up, 2026-09-22)
`.rspreset` is **not** a property list: it is a small binary BRRES fragment — the file starts
`bres`/`root` and contains `MDL0` and `TEX0` sections. So capture copies the material subtree
wholesale rather than enumerating fields, which is why the four properties S4 exercised all
survived and why broad coverage is *plausible*. Plausible is not verified, and the format is
opaque and undocumented, so the table below separates the two honestly.

| BrawlCrate edit | Preserved? | Evidence |
|---|---|---|
| `xlu` (translucency flag) | **yes** | S4, measured — `xlu:0` → `xlu:1` survives regenerate |
| Blend mode | **yes** | S4, measured |
| Cull mode | **yes** | S4, measured (`cullmode:inside` → `none`) |
| A single SRT0 texture animation | **yes** | S4, measured — survives route A, *dropped* by the JSON-merge route |
| TEV stages / shader edits | **unverified** | not exercised; the MDL0 fragment suggests yes |
| Indirect textures | **unverified** | as above |
| Multi-layer materials | **unverified** | S4's fixture has single-layer materials |
| PAT0 / CLR0 animations | **unverified** | only SRT0 was tested, and animations live *outside* the material list |
| LightSet / FogSet indices | **unverified** | not exercised |
| **A renamed material** | **NO — silently lost** | S4, measured: the preset no longer matches and is skipped at exit 0 |
| **Anything outside the material** (geometry, bones, scene data) | **NO, by design** | presets are per-material |

Two are certain and actionable today: a **rename destroys the capture silently** (hence the
orphan-diff requirement above), and **animations are not part of a material**, so anything relying
on PAT0/CLR0 surviving must be treated as unverified until HC2.
**HC2 settles the unverified rows** on a real BrawlCrate edit — see HUMAN_CHECKPOINTS.md.
Until then P7-T07 must not promise users that arbitrary BrawlCrate work is preserved; it should
name what it captured and let the user verify.

## ADR-013 — Packaging with PyInstaller one-folder
**Status:** Provisional
**Decision:** Start with PyInstaller (predictable, well known); exclude unused Qt modules; evaluate
Nuitka for start-up/size in P13.

## ADR-014 — TOML for human-edited files, JSON for machine state
**Status:** Accepted

## ADR-015 — Name "CT Studio", package `ctstudio`
**Status:** Accepted (superseded the provisional working name "MKW Track Studio")
**Context:** The planning kit used the working name "MKW Track Studio" with package
`trackstudio` and project data in `.ts/`, pending the human's decision at HC0.
**Decision:** The project is **CT Studio**. Python package and CLI `ctstudio`, project
manifest `ctstudio.toml`, app-managed folder `.ctstudio/`, dev flag `CTSTUDIO_DEV`, base
error `CTStudioError`. Done before P1-T01 writes `pyproject.toml`, so no code changed.
**Consequences:** Docs use the new names throughout; nothing else is pending at HC0 for
the name. `.ts/` never shipped, so no migration path is needed for user projects.

## ADR-016: Evidence gate before P1-T02
**Status:** Accepted
**Context:** P0-T01 confirmed that the planning-only repository has no `scripts/check.py`,
`pyproject.toml` or `uv.lock`. Running the mandatory command exits 2 (missing script).
P1-T02 creates the gate, so requiring it for earlier commits creates a dependency cycle.
Evidence: [environment audit](dev/ENVIRONMENT.md#quality-gate-and-remaining-boundaries).
**Decision:** Supplement ADR-010: until P1-T02, each task records real commands, versions,
exit codes and acceptance evidence, runs any task-specific tests, reviews its diff, and
passes `git diff --check`. Documentation-only tasks also validate local file links.
Do not create a no-op check script or report the absent gate as green. From P1-T02 onward,
the full `check.py` requirement applies, including to P1-T02 itself.
**Consequences:** Phase 0 remains evidence-driven without pulling application scaffolding
forward. No exemption for skipped/weak tests, runtime dependencies or application layering.
**Revisit when:** P1-T02 is implemented; use the full gate thereafter.

## ADR-017 — External editors are launch-only; the app never claims a file opened
**Status:** Accepted (decided by spikes S7 and S8, P0-T10/P0-T11)
**Context:** "Open in…" (P5-T07) and the `editors` adapter (P2-T05) need to know what an
editor launch can be observed to have done. S7 launched all five editors for real; S8 added
the RiiStudio finding that closed the question.
**Decision:** `open_in(tool_id, file)` reports **launched**, never **opened**. One filesystem
path per launch and one process per launch. No success inference from process liveness, window
titles, or editor stdout.
**Why** (evidence: [SPIKES.md §S7](dev/SPIKES.md), [§S8](dev/SPIKES.md), TOOLS.md launch table):
- **Liveness proves nothing.** RiiStudio kept an empty window up after failing to load ABMatt's
  BRRES (`Invalid quantization for normal data: U16`), with no dialog and no exit.
- **Titles prove nothing** for two of five: RiiStudio's is version-only, KMP Cloud's is a fixed
  product name. BrawlCrate and Lorenzi do put the path in the title, but a rule that holds for
  three of five tools is not a contract.
- **RiiStudio's `File:` line is not a receipt either** (TD-001): it is printed only when stdout is
  a tty *and* only after its mandatory GitHub update check completes. With the endpoint
  unreachable the line never appears at all, and upstream Alpha-5.11.5 exposes no flag,
  environment variable, config file or build define to disable that check.
- **No editor is single-instance** — all four Windows editors measured under Wine (Linux) and
  **natively on Windows 11 (P0-T13)**, RiiStudio included for the first time — so a second launch
  is a second process, never a hand-off.
- **P0-T13 adds a fifth reason:** RiiStudio silently loads nothing from a **non-ASCII path**
  while its window stays up and its `File:` line still prints the (mangled) path — the load
  failure is indistinguishable from success by every signal the adapter could read.
**Evidence grades, so a later reader does not over-trust this:** bullets 1-2 are pinned by
integration tests; bullet 3 rests on a `network`-marked test that is excluded from the default
suite and skips when GitHub is unreachable (TD-001); bullet 4 is measured on both platforms
(native via `spikes/s7_native_windows.py`, a spike, not yet a test); bullet 5 is pinned for the
`rszst` CLI by `test_windows_paths.py` and measured for the GUI by the spike (Windows only).
**Consequences:** the adapter surface has no "did it open" query; the UI says "Opened in
BrawlCrate…" only as a past-tense launch statement and offers a Re-check/refresh path instead of
a completion signal; P5-T06 change detection watches the *file*, not the editor. BrawlCrate must
never receive two paths (its `argv[1]` is a node path inside `argv[0]`'s file) and Lorenzi's
editor must receive the path first (it parses no flags).
**Revisit when:** HC1 answers whether a load is observable at all without a tty on the user's own
machines, or an upstream release adds a machine-readable status.

## ADR-018 — Test launches use an extracted game folder, not a patched image
**Status:** Accepted (decided by spike S8, P0-T11)
**Context:** P11's "Build & launch" needs one route from a built `<slot>.szs` to racing it that
CT Studio can start without the user clicking through Dolphin's GUI.
**Decision:** The primary route is the **extracted game folder**: the user's own disc image is
extracted once with `dolphin-tool extract`, installing a build is a plain file copy over
`files/Race/Course/<slot>.szs`, and the launch target is `<game>/sys/main.dol`. Dolphin's
**game-mod descriptor** JSON (Riivolution without the GUI) is kept as an optional second route
(P11-T02b). MKW-SP "My Stuff" stays a documented manual path, not automation.
**Why** (evidence: [SPIKES.md §S8](dev/SPIKES.md), Dolphin section of
[TOOLS.md](reference/TOOLS.md)): route 1 needs no packing step and no XML generation, and
`dolphin-tool extract -i <game>/sys/main.dol -l` verifies the slot path without booting anything.
Route 2 leaves the user's game untouched, which is why it survives as an option, but it carries a
failure mode route 1 does not: a descriptor whose XML is missing, malformed, or scoped to another
game id **still boots, exit 0, silently** (`RiivolutionParser.cpp:352-354` skips invalid patches
with `continue`; no Riivolution log line exists at any verbosity).
**Consequences the app must implement:** never pass the game *folder* to `--exec` (rejected,
exit 1 — append `sys/main.dol`); confirm the `Booting from disc:` log line rather than an exit
code, because a game folder whose `sys/boot.bin` is missing or shorter than 0x20 bytes (a
half-extracted or wrong folder) is **not** rejected — Dolphin silently boots the DOL as a bare
*executable* with no file system, so the track is absent while everything looks fine; create
`Logs/` before trusting file logging, since Dolphin never creates it; drive
`dolphin-emu-nogui` when the app must know an outcome, because `dolphin-emu --batch` sits on a
modal panic dialog instead of failing; treat a successful boot as never-exiting; and if route 2
ships, validate the generated XML in-app, because Dolphin will not.
*(Measured precisely: the DOL header is not what selects the path — a DOL with a zeroed entry
point still boots as a disc. `IsValidDirectoryBlob` keys on `sys/boot.bin`.)*
**Revisit when:** HC3 confirms a patched slot actually loads on the real game, or the user
reports MKW-SP is their real test setup.

## ADR-019 — Windows and Linux are equal targets; each platform is its own reference
**Status:** Accepted (human decision at HC0, 2026-09-22)
**Context:** Phase 0 ran entirely in a Linux container, so the four Windows-only editors were
characterized under Wine and every Windows row in TOOLS.md was inference. Development is moving to
a Windows machine with native Hermes, while the human keeps testing on Linux Mint.
**Decision:** Neither platform is secondary.
- **Native Windows is the reference** for the Windows editors (BrawlCrate, RiiStudio GUI, Lorenzi's
  KMP Editor, KMP Cloud). Wine behaviour is the reference **on Linux**, not a stand-in for Windows.
- A fact verified on only one platform is **marked with that platform** in TOOLS.md and listed under
  STATUS "Platform verification gaps" until the other side is measured.
- Linux is never deferred: CI covers both (P1-T07) and the human's Mint checkpoints stay in the
  plan. "Works on the dev machine" is not evidence for the other platform.
**Consequences:** S7's Wine-derived editor contracts become the *Linux* contracts; the Windows ones
were re-measured natively in P0-T13 (TOOLS.md launch table, SPIKES §S7 "Native Windows"): the
argv/single-instance contracts held, and one Windows-only failure class appeared (non-ASCII
paths), which is exactly why neither platform may stand in for the other. Adapters must not assume a single launch style:
`editors.py` needs a native path and a Wine path with the same surface. Every new tool fact carries
its platform from now on.
**Revisit when:** a third platform (macOS) is seriously considered, which is currently out of scope.

## ADR-020 — Small runtime helpers: `tomli-w` and `platformdirs`; build backend `uv_build`
**Status:** Accepted (P1-T01, 2026-09-27)
**Context:** AGENTS.md rule 5 requires an ADR per runtime dependency. PySide6, numpy and Pillow are
covered by ADR-001 and watchfiles by ADR-011, but `tomli-w` (ARCHITECTURE §1, ADR-014) and
`platformdirs` (ARCHITECTURE §6, P1-T04 log dir) were only named in the plan.
**Decision:**
- **`tomli-w`** writes `ctstudio.toml`. The stdlib has `tomllib` for reading but no writer; a
  hand-rolled TOML serializer is a correctness risk for a user-edited file. Pure Python, MIT, no
  transitive dependencies.
- **`platformdirs`** gives the per-OS user config/log/cache directories (XDG on Linux, `%APPDATA%`/
  `%LOCALAPPDATA%` on Windows). Reimplementing it means re-learning the edge cases it already covers
  (XDG env overrides, roaming vs local). Pure Python, MIT, no transitive dependencies.
- **Build backend `uv_build`** (the `uv init --build-backend uv` default, pinned `>=0.12,<0.13`).
  It is build-time only, not a runtime dependency, and keeps one tool (uv) for the whole workflow.
- Lower bounds are the versions `uv add` resolved on 2026-09-27; exact versions live in `uv.lock`.
**Consequences:** Resolved runtime closure is 12 packages (watchfiles pulls `anyio`, `idna`,
`typing-extensions`; PySide6 pulls `shiboken6` and the essentials/addons wheels). PyInstaller (P12)
must exclude unused Qt modules, as ADR-013 already says.
**Revisit when:** a Python floor of 3.14+ (stdlib TOML writer, if one lands) or packaging size
work in P13.

## ADR-021 — Offscreen GUI smoke uses system fonts, never bundled fonts
**Status:** Accepted (P1-T06, 2026-09-28)
**Context:** On native Windows 11, Qt 6.11's offscreen plugin reports an empty
`QFontDatabase.families()` even though Segoe UI is installed. The first headless screenshot
rendered every letter as a box: a green `QPixmap.save()` alone is not a usable GUI smoke.
**Decision:** When and only when running offscreen with zero enumerated fonts, load an installed
system font through `QFontDatabase.addApplicationFont` (Windows `%WINDIR%/Fonts/segoeui.ttf`,
Linux's standard DejaVu Sans path if available). Do not bundle font files. Test that a family is
available, then inspect the rendered light/dark and 150%-scale PNGs; preserve the native Qt
palette so it follows OS theme changes. CI P1-T07 must install a suitable font if its Linux
image lacks one. `--offscreen-smoke` refuses an existing PNG rather than overwriting it.
**Consequences:** Offscreen screenshot fidelity is a testable prerequisite, not inferred from
successful image encoding. Windows verified; Linux remains a P1-T07 CI gap.

## ADR-022 — Nightly network tests must signal skipped preconditions
**Status:** Accepted (P1-T07, 2026-09-28)
**Context:** `pytest -m network` returns 0 even when its only selected test skips
(`wine not installed` on Windows), and the JUnit report also contains a separate
unmarked module-level collection skip (`moderngl not installed`). A placeholder
nightly workflow with a plain pytest exit-code check would report green while
running no network assertion. The full tool/bootstrap integration workflow is not
specified until P2-T08.
**Decision:** Run the selected network tests on both runner OSes now and use their
JUnit XML to publish selected skips and collection skips with exact reasons in
`GITHUB_STEP_SUMMARY` and logs. Treat zero selected cases or any selected skip/failure
as non-green. Do not pretend missing RiiStudio/Wine inputs can be provisioned by
P1-T07's CI scaffold; P2-T08 adds the real bootstrap and integration/e2e jobs.
**Consequences:** The scheduled network job may remain red with a precise missing
precondition until P2-T08. The main `ci.yml` quality matrix is independent and must
be green on Ubuntu and Windows. Revisit when P2-T08 installs real prerequisites.
**Update (P2-T08a, 2026-11-01):** the nightly run now installs the real tools, so the
rule becomes "no *unexplained* skip": `tests/integration/expected_skips.toml` lists each
allowed skip per OS with its reason and why; anything else that skips, or a listed skip
that no longer happens, fails the run. Without `--expected` the reporter keeps the
original strict rule.

## ADR-023 — Split discovery around the process runner
**Status:** Accepted (P2-T02a)
**Context:** Phase 2 originally placed concurrent version probing in P2-T02 before
P2-T03 creates the only permitted process-spawning module. AGENTS.md rule 3 and
ARCHITECTURE §9 prohibit spawning from discovery, and the whole discovery task
(location scanning + cross-platform launches + concurrent probes + persistent cache)
is larger than the workflow's ~400-changed-line task budget.
**Decision:** P2-T02a implements pure filesystem location discovery with fake
Windows/Linux trees and launch metadata. Next P2-T03 implements `core/tools/process.py`;
P2-T02b then uses it for bounded concurrent version checks and a persistent cache
keyed by path + mtime. All three are distinct task IDs/sessions. A Flatpak location
holds the visible `flatpak` executable path and app ID separately, never an invented
path to an application executable. Unknown version remains `None` until probed.
**Consequences:** `ctstudio doctor` (P2-T06) waits for P2-T02b, not just P2-T02a.
P2-T02a never launches GUI editors or imports `subprocess`; no change to user-visible
scope or new dependency. Revisit at P2-T02b if process runner proves unsuitable.

## ADR-024 — Process trees: POSIX sessions and Windows kill-on-close jobs
**Status:** Accepted (P2-T03)
**Context:** Timeout, cancellation and a failed output callback must stop a tool and every
helper it started, and a helper that inherits the pipes must not hang the run after the
tool exits. `subprocess` alone kills only the direct child. On Windows a process group
is a Ctrl+Break target, not a killable tree, and `taskkill /T` follows parent ids, which
misses orphans and may hit reused ids. A child assigned to a job after it has started
may already have spawned helpers outside the job.
**Decision:** Use the stdlib only (no `psutil`). POSIX tools start with
`start_new_session=True` and the runner kills the group with `os.killpg(SIGKILL)` on
stop and on exit. Windows tools start with `CREATE_SUSPENDED | CREATE_NEW_PROCESS_GROUP
| CREATE_NO_WINDOW` and are assigned (via `ctypes`) to a job with
`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` before `NtResumeProcess` lets them run.
`TerminateJobObject` stops the tree, and closing the job handle stops any remaining
descendants after a clean exit. Once the tool has exited, the runner waits 0.5 s for
the pipes to close and then stops whoever still holds them. GUI editors use
`launch_detached`, outside any job or session, so they outlive CT Studio.
**Consequences:** A tool cannot leave background helpers behind; that is intended for
the CLI tools CT Studio runs. `NtResumeProcess` is undocumented, but it has been
stable since NT and is how a process created suspended by `subprocess` (which does
not expose its thread handle) can be resumed. Nested jobs need Windows 8+, which
both supported Windows targets (10/11) provide. Revisit if a tool must keep a
background daemon after it exits.
