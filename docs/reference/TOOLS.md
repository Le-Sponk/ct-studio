# External tool catalogue

Rules: every flag or output format an adapter relies on must appear here with the **tool version**
it was verified on and **how** (help text, doc URL, or real run). Pre-filled facts below came from
desk research on 2026-09-17 and are marked **[doc]** (from official docs/release notes) or **[unverified]**.
Upgrade them to **[verified vX, run]** during Phase 0/2.

---

## Wiimms SZS Tools (wszst, wkclt, wkmpt, wimgt, …)
- Site: https://szs.wiimm.de/ · Source: https://github.com/Wiimm/wiimms-szs-tools · Licence: GPL **[unverified: confirm]**
- Stable: **v2.42a (2024-03-26)** — builds for Linux x86_64/i386, Cygwin 64/32 (Windows), macOS x86_64 **[doc]**
- Syntax: `wszst [option]... command [option|parameter|@file]...` **[doc]**
- Commands we expect to use **[doc]**:
  - `CREATE` — create SZS/U8/BRRES… from a directory tree (default destination `%P/%N%T`)
  - `CHECK` — validity check for track files (KCL/KMP, unknown/modified/needed/unneeded files, cannons, slot proposals)
  - `SLOTS` — which slots will run a track
  - `MINIMAP` — print/patch minimap data; `--auto` computes translations from vertex min/max
  - `LIST`/`LL` — list archive contents · `EXTRACT`/`X` · `AUTOADD` — manage auto-add library
  - `TRACKS` — list the 32 track + 10 arena internal names only ("use BMG files to print real
    names"); the slot catalogue uses `wstrt TRACKS/ARENAS --long` instead (section below)
  - `ANALYZE` — machine-readable analysis of track files
- Options **[doc]**: `-d/--dest path` (with `%`-escapes), `-D/--DEST` (creates dirs), `-o/--overwrite`,
  `-r/--remove-dest`, `-C/--compr level` (0–9, `FAST`=1, `BEST`=9 default, `ULTRA`=10), `--fast`,
  `--no-compress`, `--auto-add`/`--aadd`, `--autoadd-path dir`, `--minimap` (fix minimap like `minimap --auto`),
  `-n/--norm`, `--json` / `--sections` / `--bash` output modes for info dumps, `-q/-v`, `-t/--test`,
  `--kcl list`, `--kcl-script file`, `--kcl-flag joblist`, `--tri-area`, `--tri-height`, `--max-mipmaps` (default 4),
  `--mipmap-size` (default 8), `-x/--transform` image formats (e.g. `TEX.CMPR`), `--slot keyword`,
  `--speed-mod`, `--ktpt2`.
- `wkclt analyze course.kcl` (triangle count, bounds), `wkclt flags course.kcl` (per-flag breakdown) **[doc: add-on README]**
- `wkmpt` decode/encode KMP text; text format guide: https://szs.wiimm.de/info/kmp-guide.html **[doc]**
- `wimgt` converts TPL/TEX/BTI/BREFT/PNG **[doc]**; ABMatt requires it on PATH **[doc]**
- **Remaining open question:** Cygwin path handling on Windows with spaces/unicode. The create,
  check and auto-add contracts are recorded below.

## RiiStudio CLI (`rszst`)
- Repo: https://github.com/riidefi/RiiStudio (now served from github.com/snailspeed3/RiiStudio).
  Licence: **overall grant unconfirmed; do not redistribute yet**. At the S3a pin,
  no root licence grant was found; `source/gctex/Cargo.toml` declares GPL-2.0-or-later.
  Component MIT declarations do not license the entire CLI.
- Latest release verified in S3a: **Alpha 5.11.5**, commit
  `09e5754d56562219c87390c8d64ef31110725ccd`. GitHub release API lists Windows/macOS
  assets only. Linux CLI builds from source using the recipe in [SPIKES.md S3](../dev/SPIKES.md#s3-brres-backend-bake-off-p0-t06a--p0-t06b).
  Older desk research below describes 5.11.3; only S3a rows are verified on 5.11.5.
- Commands **[doc]**: `import-brres`, `import-bmd`, `decompress`, `compress --algorithm {nintendo,
  worst-case-encoding,mkw-sp,ctgp,haroohie,ct-lib,mk8,lib-yaz0}`, `extract`, `create`, `kmp-to-json`,
  `json-to-kmp`, `kcl-to-json`, `dump-presets <model> <folder>`, `optimize <brres|bmd>`,
  `import-tex0` (png/jpg → tex0), `brres-to-json` (WIP, format may change), `json-to-brres` (5.11.2+).
  `import-command` is deprecated.
- Import options seen in community docs (for `import-bmd`; **verify for `import-brres`**):
  `--mipmaps`, `--scale N`, `--merge-mats`, `--cull-degenerate`, `--cull-invalid`, `--preset-path=DIR`.
  Textures expected next to the DAE/FBX or in a `textures` folder.
- GUI importer default "Combine identical materials" can merge materials sharing a texture — relevant
  to material-name stability **[doc]**.
- **Open questions (S3/S4):** per-texture format control on import; transparency/cull flags; exit codes;
  whether presets survive BrawlCrate-edited files; JSON schema stability across versions.

### RiiStudio CLI discovery (S3a, verified Alpha 5.11.5 Linux build)

| Exact argv after executable | Exit | Observed output |
|---|---|---|
| `--version` | 255 | stdout: parser 0.1.6 **and** application Alpha 5.11.5 |
| `--help` | 255 | stdout: subcommands and application banner |
| `import-brres --help` | 255 | `<FROM> [TO]`; `--model-name`, mipmaps/min/max, `--auto-transparency`, `--preset-path`, `--cull-degenerates` |
| `brres-to-json --help`, `json-to-brres --help` | 255 | `<FROM> [TO]`; descriptions contain copy/paste errors |
| `dump-presets --help`, `import-tex0 --help` | 255 | positional input and optional destination |
| `nonsense`, `import-brres` (no input) | 255 | stdout: `error:` plus usage; stderr empty |

Recordings: [linux-cli.json](../../tests/fakes/recordings/rszst/5.11.5/linux-cli.json).
Discovery must require the application banner and expected help content, not exit 0
or the parser's version alone. All commands above ran without display variables.
This does **not** verify conversion effects, conversion failure codes or Windows.
S3b must characterize those before any backend/default decision.

### RiiStudio CLI discovery — Windows prebuilt (P0-T13, verified Alpha 5.11.5, Windows 11)
- **Install:** the official release asset `RiiStudio_Windows.zip` (flat: `rszst.exe`,
  `RiiStudio.exe`, DLLs), `bootstrap_tools.py --only riistudio`. No source build on Windows.
  GitHub publishes **no digest** for it and the asset name is unversioned, so the pin is our
  recorded sha256 `79f4f761…8a38`. Banner: `RiiStudio CLI Alpha 5.11.5 (Built May 22 2025 at
  15:54:40, Clang 19.1.5)`.
- **Same eight argv cases, same text, two differences** — pinned by
  `test_platforms_differ_only_in_exit_status_and_program_name`:
  1. **Exit status `4294967295` (0xFFFFFFFF), not 255.** The tool calls `exit(-1)`; POSIX keeps the
     low byte, Windows reports all 32 bits. An adapter must compare against the platform's value
     (`tool_paths.EXIT_MINUS_ONE`), never a literal 255.
  2. `Usage: rszst.exe …` instead of `Usage: rszst …`.
- Recording: [windows-cli.json](../../tests/fakes/recordings/rszst/5.11.5/windows-cli.json).
- S3b/S4/S5 re-run natively against the same fixture: **every conversion result matches the
  Linux findings** (byte sizes 25728 rszst / 25568 ABMatt, MDL0 names, mipmap counts, the U16
  wall, preset behaviour including the silent rename miss, minimap bones). Only exit statuses of
  failures differ, as above.

### Operation recordings and stand-in (P2-T04c, verified Alpha 5.11.5 Windows 11)
[49 real CLI runs](../../tests/fakes/recordings/rszst/5.11.5/windows-ops.json) on the
[generated four-material DAE fixture](../../tests/fakes/recordings/rszst/5.11.5/inputs/course.dae)
cover import, JSON round-trip, preset export/reimport, missing/corrupt files, overwrite,
missing parent directories, and clap errors. `scripts/record_tool_outputs.py --only riistudio`
regenerates them through the core runner. Every run records stdout, stderr, exit status,
input sizes/magic and created/changed files. Observed details:
- `import-brres` replaces an existing destination silently; if absent it warns "will be
  overwritten". It can exit 0 even when the output parent is missing, writing nothing.
- The progress bars contain carriage returns within lines and count four instanced meshes,
  rather than output files. `--preset-path` reads the exported folder and adds four "Extra
  TREF data" pairs; a missing preset folder only warns. One- and three-mesh probe DAEs
  changed the progress count; they are not inputs the stand-in accepts.
- `brres-to-json` creates a JSON and a `.bin` sidecar; a missing parent exits 0 without
  either file. `json-to-brres` reports a missing JSON or `.bin` in stdout. `dump-presets`
  writes four `.rspreset` files, replaces existing ones but preserves other files in the
  folder; if the destination is a file, it exits -1 and leaves it intact.
- All clap errors (unexpected/misspelt/repeated/value-less options, extra positional,
  unknown subcommand) print to stdout, exit -1 (0xFFFFFFFF on Windows, 255 on Linux),
  and do not write a file. The help-derived option table and a Jaro suggestion threshold
  >0.7 reproduce the measured `--modl`→`--model-name`, `--x`→`--max-mip`, etc.
- On Windows, an absolute path in a folder with `é` becomes `FileNotExist` with `�` in
  the error path: the prebuilt CLI reads its argv through the ANSI code page. Relative
  ASCII names in the same folder work (the working directory itself may be non-ASCII).
  A *relative* non-ASCII name fails the same way (`cé.dae`, P2-T05e), and a non-ASCII
  `--preset-path` only warns and builds **without presets at exit 0**. Do not infer the
  Linux behaviour from any of this.
- **Silent texture loss (P2-T05e):** a texture the DAE's `<image><init_from>` names but
  which is absent, or whose name is non-ASCII, still exits 0; the BRRES gets a 32x32
  placeholder of that name. rszst looks next to the DAE and in its `textures/` subfolder;
  `../` references are read and named `../fence`.

### Adapter (P2-T05e, verified Alpha 5.11.5 Windows 11)
`ctstudio.core.tools.riistudio` exposes `import_brres`, `brres_to_json`, `json_to_brres`,
`dump_presets` and `optimize` (P7-T05d1, below). Every call copies its inputs into a private `ctstudio-rszst-*` temp
folder under fixed ASCII names (`model.dae`, `in.brres`, `in.json`/`in.bin`, `presets/`),
runs rszst there with bare names, then copies the checked outputs to the destination
(existing files need `overwrite=True` and keep a timestamped `.bak`). It refuses, before
running: non-COLLADA input, a model name outside `[A-Za-z0-9_]{1,64}`, missing,
non-ASCII or out-of-folder textures, a preset folder without `.rspreset` files, and
existing destinations. After running, any nonzero exit (including -1) or an exit 0
without the expected file and magic (`bres`, `{`, `RBUF`) raises `RiiStudioError`
(exit code and stdout/stderr tail in `details`); nothing is delivered. Adapter argv
shapes are recorded by [`scripts/rszst_adapter_cases.py`](../../scripts/rszst_adapter_cases.py).
`--max-mip` (P7-T01b) is not among those recordings: the fake refuses it (exit 121), so
unit tests script that run and `tests/integration/test_brres_backend_rszst.py` pins its
effect with the real tool on both OSes.

`tests/fakes/fake_rszst.py` accepts only the exact recorded DAE and all four texture
bytes (beside the DAE or in `textures/`), and only option combinations observed on the
real converter. Its
`bres`/JSON/sidecar/presets are exact marker-bearing test stand-ins, not real formats;
modified stand-ins are refused.
Unrecorded behaviour exits 121 without writing anything. The
[Linux help recordings](../../tests/fakes/recordings/rszst/5.11.5/linux-cli.json)
show its banner and program name
differ while the text is otherwise equivalent; they do NOT verify Linux operation output.
A native `linux-ops.json` is still needed before claiming the real Linux CLI's progress,
paths and file effects match the Windows operation recording.

### optimize (P7-T05d1, measured Alpha 5.11.5, Windows 11, 2026-12-21)
`rszst optimize [-v] <FROM> [TO]` ("Optimize a BRRES or BMD file"; `-v` is its only option).
Measured on CT Studio's course model of the rszst fixture (4 materials, 4 textures, 320
facepoints; texture override and material rules applied, ABMatt-edited):

- It runs a "facepoint" reduction strategy (single-core) mesh by mesh, 0.1-0.3 s here.
  On the fixture the facepoints stay 320 and the file grows by 64 bytes; `brres-to-json`
  shows the only change: the model's one envelope matrix is dropped and each mesh's
  `current_matrix` goes from 0 to -1.
- On larger models rszst made, it gains nothing either (P7-T05d1 review, generated flat
  grids textured with the fixture's `road.png`, imported with `import-brres`; rszst prints
  "Reduction of 0.00%"): 7,200 triangles in order or shuffled, 7,320 → 7,320 facepoints,
  125,056 bytes unchanged, 0.3-0.5 s; 28,800 shuffled triangles, 29,040 → 29,040, 473,856
  bytes unchanged, 3.4 s. `import-brres` already writes near-optimal strips (60 strips of
  122 points). The time grows about with the square of the size (4x the triangles, 11x
  the time), so a model of some 250,000 triangles would pass the adapter's 300 s timeout.
  A model saved by another tool (BrawlCrate) was not measured.
- Materials (cull, translucency), textures (format, size, mipmaps) and model names stay as
  CT Studio's reader reads them; `dump-presets` after it gives byte-identical presets
  (captured edits are kept); rszst reads the result (`brres-to-json`); optimising again
  writes a different file that reads the same.
- Without `TO` it overwrites `FROM` (exit 0, "will be overwritten" on stderr). A non-ASCII
  `TO` is written under a mangled name (ANSI argv), so the adapter stages `in.brres` →
  `out.brres` like every other call.
- An ABMatt conversion (the ABMatt backend's model) fails: exit -1, "Failed to read MDL0
  course: Invalid quantization for normal data: U16", nothing written. A non-BRRES input:
  exit -1, "Bounds error". So the ABMatt backend cannot optimise (`BackendUnsupported`).
- Pinned by `tests/integration/test_rszst_optimize_real.py` (Windows; Linux CI through the
  Wine copy). Whether the game draws the optimised model the same is not verified (a
  human check in Dolphin, with the release build of P7-T05d2).

### Verified conversion commands (S3b, rszst Alpha 5.11.5 / ABMatt 1.3.2, Linux)

| Tool | Operation | Exact argv template | Exit codes | Verified how |
|---|---|---|---|---|
| rszst | DAE → BRRES | `rszst import-brres IN.dae OUT.brres [--model-name NAME] [--mipmaps --min-mip N] [--max-mip M]` | 0 ok, 255 fail | real run, P0-T06b; `--max-mip` P7-T01b |
| rszst | BRRES → JSON | `rszst brres-to-json IN.brres OUT.json` | 0 ok, 255 fail | real run, P0-T06b |
| rszst | JSON → BRRES | `rszst json-to-brres IN.json OUT.brres` | 0 ok | real run, P0-T06b |
| rszst | dump material presets | `rszst dump-presets IN.brres OUTDIR` | 0 ok | real run, P0-T06b |
| rszst | reapply presets at import | `rszst import-brres IN.dae OUT.brres --model-name NAME --preset-path DIR` | 0 ok | real run, P0-T07 |
| abmatt | copy material between files | `abmatt -b SRC.brres -b DST.brres -f CMDS.txt -o` with `copy material for X in SRC.brres` / `paste material for X in DST.brres` | 0 ok | real run, P0-T07 |
| wkclt | KCL → filtered OBJ | `wkclt decode IN.kcl --dest OUT.obj --kcl-script FILTER.txt` | 0 ok, 64 if dest exists | real run, P0-T08 |
| abmatt | OBJ → minimap BRRES | `abmatt convert IN.obj to map_model.brres -o` (destination **must** contain lowercase `map`) | 0 ok | real run, P0-T08 |
| wszst | patch minimap translations | `wszst minimap --auto FILE` | 0 ok (also 0 when it does nothing) | real run, P0-T08 |
| abmatt | DAE → BRRES | `abmatt convert IN.dae to OUT.brres -o` | 0 ok, 1 fail | real run, P0-T06b |
| abmatt | edit materials | `abmatt -b FILE.brres -o -f COMMANDS.txt` | 0 ok, 1 fail | real run, P0-T06b |
| abmatt | inspect | `abmatt -b FILE.brres -c info` | 0 | real run, P0-T06b |

Unlike the help output above, **conversion exit codes are meaningful**: rszst returns 0
on success and 255 on a genuine failure (verified against garbage input).
**Windows [verified P0-T13]:** every "255" and every ABMatt "1" in this table is
**4294967295** natively — both tools exit with -1 (ABMatt via its PyInstaller bootloader:
`Failed to execute script __main__`). Treat failure as "non-zero", and when a specific value
matters use `EXIT_MINUS_ONE`, never a literal.

#### Pictures rszst cannot read become a stand-in (P7-T05a1, measured 2026-12-20)
Measured on Windows, rszst Alpha 5.11.5, `import-brres` of the fixture DAE with generated
pictures (`--mipmaps` 0 and 1); exit 0 and nothing on stdout/stderr in every case:
- Kept at the picture's size, not resized: 100x60, 20x12 (not powers of two), 64x64,
  1024x1024.
- **Replaced by a 32x32 stand-in** (CMPR, no mipmaps; decoded: a magenta and black
  checkerboard, none of the picture's pixels): any picture with a side over 1024 px
  (2048x2048, 1500x1000, 2048x512, 2048x1024), and JPG and TGA pictures of any size (64x64
  JPG, 64x32 TGA) the DAE names.
- So the course model step prepares the export before importing it: JPG/TGA (anything not
  PNG that Pillow reads) converted to PNG, the DAE's `<init_from>` changed to match, and a
  picture with a side over 1024 px halved until both fit (ABMatt does the same on convert:
  2048 → 1024, P7-T01d), in a copy; the export itself is left alone.

#### Backend behaviour the adapter must encode (S3b)
- **rszst cannot read an ABMatt BRRES**: `Failed to read MDL0 course: Invalid
  quantization for normal data: U16`, exit 255. ABMatt reads rszst output fine. The
  pipeline direction is therefore fixed: rszst imports, ABMatt post-processes.
- **ABMatt has no model-name option.** The MDL0 name is taken from the source file stem
  up to the first `_` (`vrcorn_xyz.dae` → `vrcorn`). Writing to `<slot>_model.brres`
  whose stem disagrees fails with `Model name does not match file` and writes nothing.
  Stage the DAE under the intended name. rszst uses `--model-name` instead.
- **`abmatt -c "<multi-word command>"` is broken** (the argument is mangled and the run
  dies in the parser). Use a command file with `-f`.
- **`set tex0 format:IA8` exits 0 but changes nothing** — a silent no-op. Do not expose
  per-texture format control through ABMatt.
- **`--mipmaps` alone is a no-op** at the default `--min-mip 32` for 64x64 textures; pass
  `--min-mip` too. Default mipmap counts differ between backends (rszst 1, ABMatt 3).
- Material selectors use **material** names (`for water`), not object names; a bad
  selector fails loudly with `No items found in selection!`.
- **rszst still reads an rszst model that ABMatt only edited** (P7-T01a, measured
  2026-12-13 on Windows, rszst 5.11.5 / ABMatt 1.3.2): after `abmatt_edit` sets cull
  modes and `xlu`, `brres-to-json` and `dump-presets` both succeed. Only an ABMatt
  *conversion* is unreadable. rszst's JSON names cull modes `None`/`Front`/`Back`/`All`
  for ABMatt's `none`/`outside`/`inside`/`all` (MDL0 material word 0x18 = 0-3).
- `inspect` does not run either tool: `core/formats/brres.py` reads the archive (layout
  in its docstring), checked against both tools' own views of the fixture model by
  `tests/integration/test_brres_reader_real.py`. Default images per texture on the
  fixture: rszst 1 for the 32x64 fence and 2 for 64x64 (min-mip 32), ABMatt 3 and 4.
- **How rszst counts mipmaps** (P7-T01b, measured 2026-12-14 on Windows, rszst 5.11.5,
  fixture textures 32x64 and 64x64; 19 runs read back with `core/formats/brres.py`):
  - `--max-mip M` counts the full-size image: at most M - 1 smaller images; `0` and `1`
    both give none; `--max-mip 11` is accepted. Default 5 (at most 4 smaller images).
  - `--min-mip S` stops before an image whose **shorter** side would be below S
    (inclusive: 64x64 with S = 8 gives 32, 16, 8; the 32x64 fence gives 16, 8). Default 32.
  - `--mipmaps` changes nothing in 5.11.5: the same output with or without it, and
    `--min-mip`/`--max-mip` act without it. Mipmaps are always made as far as the two
    limits allow, so the S3b "no-op" was the 32 px default, not the missing flag.
  - So `ImportOptions(mipmaps=N, min_mipmap_size=S)` becomes
    `--mipmaps --min-mip S --max-mip N+1` (`riistudio.import_brres(min_mip=, mipmaps=)`);
    pinned on both OSes by `tests/integration/test_brres_backend_rszst.py` (0/8 → none,
    3/8 → 2,3,3,3; 2/32 → 0,1,1,1; 10/1 → 5,6,6,6, fence first).
- **Texture formats after import: wimgt encodes, wszst swaps** (P7-T01c, measured
  2026-12-14 on Windows, Wiimm 2.42a / rszst 5.11.5 / ABMatt 1.3.2, fixture model):
  - `wszst extract in.brres --dest x` writes `x/Textures(NW4R)/<name>` per texture (raw
    TEX0, the name appended), `x/3DModels(NW4R)/<model>`, `.string-pool.*` and
    `wszst-setup.txt`; `wszst create x --dest out.brres` rebuilds the rszst archive **byte
    for byte** when nothing changed. A TEX0 copied over `Textures(NW4R)/<name>` comes back
    as texture `<name>` (the file name wins over the name inside the TEX0); the MDL0 is
    copied byte for byte, so ABMatt material edits stay, and rszst's `brres-to-json` and
    `dump-presets` still read the result (also after an ABMatt edit). `extract` has no
    recorded help yet (`test_help_contract.py` uses it as its unrecorded example), so it
    is verified here by real runs and the integration test, not in the verified table.
  - The setup's `[encode]` section (`TEX,CMPR,3 = ./Textures(NW4R)/<name>`) makes `create`
    re-encode a texture from a `<name>.png` beside it when that is newer; `--no-encode`
    (accepted, in the recorded `create` help) stops it. A texture file missing from the
    folder is **left out silently** (exit 0), and an existing destination is `ERROR #64`
    at exit 0.
  - `wimgt encode --n-mipmaps N` gives exactly N smaller images, also below the default
    8 px, but **stops at 1 px on the shorter side** at exit 0 (32x64 with N = 5, 6 or 9 →
    5; 64x64 with N = 9 → 6), so `img_encode`'s image-count check would fail after the
    work: CT Studio refuses N > log2(shorter side) first.
  - `rszst import-tex0 IN.png OUT.tex0 --format CODE --min-mip S --max-mip N+1` makes the
    same headers (4 bytes shorter files) and could replace wimgt; not used, so the route
    needs only the Wiimm tools that every build needs anyway and no Wine on Linux.
  - rszst imports every material with min filter `lin_mip_lin` and LOD bias -1 even with
    no mipmaps, so mipmaps added afterwards are used without a material change.
  - **`wszst check` does not look inside a BRRES**: a truncated archive or one whose TEX0
    header names the wrong format prints only `CHECK BRRES:<file>` at exit 0, the same as
    a good one, and a track stage holding the damaged `course_model.brres` gets the same
    findings. A clean check therefore proves little; the CT Studio reader and rszst's
    `brres-to-json` are the real witnesses (`tests/integration/test_brres_textures_real.py`).
  - **Animation folders survive the swap** (review measurement, 2026-12-14): an rszst model
    given an SRT0 with ABMatt (`add srt0 for water`) holds `AnmTexSrt(NW4R)/course`; after
    the swap the folder and entry are still there and rszst's JSON still lists one `srts`
    entry. Captured presets bring the SRT0 back on re-import, and a second swap keeps it
    too. CT Studio refuses a rebuild whose root folders list other entries than before.
  - **wimgt reads only PNG**: `wimgt encode road.jpg|.tga|.bmp -x TEX.CMPR --dest OUT`
    exits **0 and writes nothing** (no message). CT Studio checks each picture's PNG
    signature and IHDR size first (`texture_formats.png_size`).
  - Not taken: ABMatt `set tex0 format:` is a silent no-op (S3b) and ABMatt is optional
    for the default backend; rszst's JSON round trip would need the `.bin` sidecar edited.
  - **The name inside each TEX0 matters** (P7-T01d, measured 2026-12-14): wimgt writes the
    destination file's name into the TEX0 (`0.tex0` for `--dest 0.tex0`, `grass` for
    `--dest sub/grass`) and `wszst create` keeps it while naming the entry after the file.
    The reader and rszst go by the entry name, but ABMatt goes by the inside name: an edit
    after a swap with `0.tex0` files printed `No texture matching grass` / `(FIXED): Remove
    reference` / `Unused textures: {'0.tex0', ...}` / `(FIXED): Remove textures` at exit 0,
    leaving those materials as grey solid colours (the CT Studio adapter refuses it as a lost
    texture). It hit both backends; `set_formats` now encodes into `<n>/<texture name>`,
    refuses a texture name that is no plain file name on Windows and Linux before any tool
    runs (`bridge.job.plain_name`: a BrawlCrate archive may hold `../x`, `x:y`, `con`), and
    `replace_textures` refuses a rebuild whose swapped TEX0 holds another name
    (`formats.brres.texture_names`, the name offset at TEX0 0x14).
- **ABMatt fallback backend** (P7-T01d, measured 2026-12-14 on Windows, ABMatt 1.3.2 /
  Wiimm 2.42a; `core/pipelines/abmatt_backend.py`):
  - Mipmaps on `convert` are wimgt's defaults: down to 8 px on the shorter side, at most 4
    (fixture 32x64 → 2, 64x64 → 3; generated 256x256 → 4, 1024x512 → 4, 8x8 → 0).
  - `set tex0 mipmapcount:N for road` changes **every** texture whatever the selector
    (`for road`, `for ^road$`, `for *` alike), stops at 1 px on the shorter side, and
    re-encodes from the compressed image (one base image's bytes changed). Not used: the
    import sets counts through the texture route instead (wimgt from the picture beside the
    DAE, in ABMatt's format), with rszst's rule (`ImportOptions` means the same on both).
  - Texture names are the picture's file name without the last extension (`Road_Tex.png` →
    `Road_Tex`, `grass.tex.png` → `grass.tex`, `water.2.PNG` → `water.2`). A picture name
    with a space (`My Fence.png`) converts, but `-c info` then prints a layer line the
    adapter cannot read (`  My Fence:\t...`), so `convert_model` refuses it.
  - Pictures are resized on convert: 100x60 → 128x64 (up to powers of two), 2048x2048 →
    1024x1024, so such a texture no longer matches its picture and the texture route
    refuses it (P7-T05 note).
  - The texture route on an ABMatt conversion: a plain `extract`/`create` round trip differs
    only in the header's file size (wszst pads 32 bytes); after a swap the MDL0 and the
    untouched TEX0s are byte-identical, the folders are the same, ABMatt's `-c info` reads
    it and later edits keep every texture, and `wszst check` passes.

#### Material capture / reapply behaviour (S4, P0-T07)
- **Presets match on material name, and a miss is silent.** `import-brres --preset-path`
  skips any preset whose material is absent from the regenerated model and still exits 0.
  Renaming a material orphans its captured edits with no warning — the app must diff
  preset names against the model's materials itself.
- **`dump-presets` writes one opaque binary `<material>.rspreset` per material.** No
  published schema; treat as tool-version-coupled and re-verify after an rszst bump.
- **ABMatt's paste autofix deletes orphaned textures.** Pasting a material onto a file
  where the target name no longer exists applies the settings and then removes the
  unused texture (`Unused textures: {...}` / `(FIXED): Remove textures`), exit 0.
- **ABMatt's `-a`/`--auto-fix` cannot disable that in 1.3.2**: `-a 0` parses `0` as a
  command (`Unknown command '0'`, exit non-zero), `-a0` gives `option -0 not recognized`,
  and `--auto-fix=0` gives `option --auto-fix must not have an argument`.
- **`brres-to-json` output is not self-contained.** It writes a `<stem>.bin` sidecar
  (magic `RBUF`) holding geometry; `json-to-brres` reads it from beside the `.json` and
  exits **255** writing nothing if it is missing. Keep the pair together.
- **SRT0 animations live outside the material list.** `dump-presets` and ABMatt
  copy/paste carry them; a material-only JSON merge drops them unless the top-level
  `srts` array is copied too. `add srt0 for <material>` authors one headlessly.

#### Minimap generation (S5, P0-T08)
- **`wszst minimap FILE` prints a header and no data rows when `posLD`/`posRU` are
  missing, exit 0.** Absence of `Translation:` rows is the only failure signal.
- **ABMatt creates the `map`/`posLD`/`posRU` bones from the DESTINATION filename**, not
  the model name: it looks for a lowercase `map` substring in the output path
  (`map_model.brres`, `mymap.brres`, `roadmapping.brres` all match; `MAP.brres` does
  not). A *source* file named `map*` renames the MDL0 to `map` but creates **no bones**
  — a file that passes a name check and is useless in game. Always verify the bones.
- **rszst cannot produce minimap bones.** `import-brres --model-name map` names the MDL0
  and leaves a single `$MergedNode_0` bone; `wszst minimap --auto` then no-ops at exit 0.
  The minimap is the one component that must use ABMatt, not rszst (contra ADR-004's
  general default).
- **`wszst minimap --auto FILE` patches translations in place**, exit 0, rewriting the
  bone flags (observed `0x11c` → `0x31f`) and tightening the bounding box to the
  recommended values. Run it after every minimap conversion.
- **`wkclt decode --kcl-script SCRIPT`** filters triangles during decode; `tri$remove()`
  over wall/boundary types yields a drivable-surface OBJ for the minimap. Script syntax
  is Wiimms' own parser (`@for`, `@function`, `tri$*()`), documented at
  https://szs.wiimm.de/opt/kcl-script; `vendor/blender-mkw-utilities/lower-walls.txt` is
  a working reference.
- **ABMatt crashes on a DAE whose stem disagrees with a `*_model.brres` destination**:
  `AttributeError: 'Brres' object has no attribute 'srt0'`, exit 1. Stage the source
  under the intended stem first.

### Non-ASCII paths on native Windows (P0-T13, verified; Linux in the next section)
Probe: directories named `latin é` and `cjk 日本`, active console code page 850.
`tests/integration/test_windows_paths.py` pins the rows marked *test*.

| Tool | Non-ASCII absolute path in argv | Evidence |
|---|---|---|
| `rszst` 5.11.5 | **fails for Latin-1 and CJK alike**: `Failed to parse args: FileNotExist`, exit 0xFFFFFFFF, nothing written. The path reaches it through the ANSI code page (`é` → `?`) | run + *test* |
| `rszst` workaround | **works**: set `cwd` to the file's directory and pass bare names (`import-brres course.dae out.brres`). An 8.3 short path also works, but 8.3 creation can be disabled per volume, so do not rely on it | run + *test* |
| ABMatt 1.3.2 | Latin-1: works. CJK: **writes the file, then crashes printing its path** (`UnicodeEncodeError: 'charmap'`), exit **0**; `PYTHONIOENCODING=utf-8` does not help (frozen cp1252 stdout). Verify the output file, never the log | run + *test* |
| Wiimms (Cygwin build) | works for both; paths echo as `/cygdrive/c/…` in output | run |
| RiiStudio GUI | `File: <path>` is printed, but the load **silently fails** — no `Opening file:` line, empty editor, process alive. ASCII paths load | run |
| BrawlCrate 0.42h1 | works; the title shows the Unicode path exactly | run |
| Lorenzi 0.7.7 | works; title `[C:/…/é 日本/course.kmp]` (forward slashes) | run |
| KMP Cloud 1.2.0.1 | window opens; whether the file loaded is only visible in pixels (not captured) | run, partial |

Consequence for P2-T05: the `rszst` adapter must use the cwd + bare-name form whenever a path
is not pure ASCII (simplest: always), and CT Studio should warn before "Open in RiiStudio" on
a non-ASCII path, because the failure is invisible.

### Non-ASCII paths on Linux (P2-T08f, verified)
Probe: the same `latin é` and `cjk 日本` folders on GitHub's ubuntu-latest (UTF-8 locale,
Wine from apt, the pinned tools). `tests/integration/test_linux_paths.py` pins every row and
runs in the nightly Integration job.

| Tool | Non-ASCII path | Evidence |
|---|---|---|
| `rszst.exe` 5.11.5 through Wine | **same bug as Windows**: an absolute non-ASCII path fails with `FileNotExist`, exit 255, nothing written | *test* |
| `rszst.exe` through Wine, workaround | **works**: cwd = the file's folder, bare names in argv; the adapter's ASCII staging (`test_riistudio_adapter_native`, folder `piste é`) passes too | *test* |
| ABMatt 1.3.2 (Linux build) | **works for both**: exit 0, the BRRES written, the UTF-8 path printed, no traceback (Windows crashes printing a CJK path) | *test* |
| `wszst` 2.42a (Linux build) | **works for both**: `create --dest` writes a Yaz0 archive and `list` reads it, the folder name printed intact | *test* |

Consequence: on Linux the Wine route needs the same ASCII staging as Windows (already
always on); a native source-built rszst does not have the bug (P2-T06c). ABMatt and the
Wiimm tools need no workaround on Linux.

## ABMatt (ANoob's BRRES Material Tool)
- Repo: https://github.com/Robert-N7/abmatt · Licence: GPL-3.0 **[doc]** · Latest: **v1.3.2 (2022-06-06)** **[doc]**
- Releases for Linux and Windows; or `pip install git+https://github.com/Robert-N7/abmatt.git` **[doc]**
- **Pins old deps** (PyQt5 5.15, numpy 1.19, pillow 9, pycollada 0.7, lxml 4.6…) → run isolated,
  never import into the app (ADR-003) **[doc: requirements.txt]**
- CLI **[doc]**: `abmatt [command_line] [flags]`; `-b/--brres file`, `-d/--destination`, `-f/--file commands.txt`,
  `-o/--overwrite`, `-a/--auto-fix level`, `-l/--loudness 0-5`, `-i` interactive, `--moonview`.
- Command language **[doc]**: `convert file.dae to file.brres [include a,b] [exclude c] [patch] [no-colors]
  [no-normals] [single-bone] [no-uvs]`; `set material xlu:true for <regex>`; `set layer ...`;
  `add tex0:name.png format:ia8`; `copy material for * in a.brres` / `paste material for * in b.brres`;
  presets `[name]` blocks + `preset name for <material>`; material keys include `xlu, ref0, comp0,
  blend, blendsrc, blenddest, cullmode (all|inside|outside|none), constantalpha, lightchannel,
  drawpriority`; TEX0 formats `cmpr c14x2 c8 c4 rgba32 rgb5a3 rgb565 ia8 ia4 i8 i4`.
- Behaviour **[doc]**: when replacing an existing model, materials with matching names take on the
  previous material's properties. Known limits: non-standard files in BRRES unsupported; Windows
  installer may hang.
- **Windows release is an NSIS installer inside a zip** **[verified P0-T13]**: the zip holds only
  `install.exe` (+ `install-win.txt`, `README.md`). Running the installer edits PATH/registry and
  "sometimes hangs" (upstream README), so `bootstrap_tools.py` **expands it with 7-Zip instead of
  running it** and gets `bin/abmatt.exe` plus its PyInstaller payload. The Windows binary's banner
  says **v1.3.2** (the Linux one says 1.3.1 for the same tag).
- Minimap: importing a DAE with ABMatt yields a `map` bone for map models **[doc: mkwiiki Creating a Minimap]**;
  the Blender add-on's minimap export uses ABMatt **[doc: add-on README]**.

- **Windows operation recordings and stand-in (P2-T04d, ABMatt 1.3.2):**
  [31 real invocations](../../tests/fakes/recordings/abmatt/1.3.2/windows-ops.json) use
  the byte-exact four-texture DAE and a [minimal OBJ](../../tests/fakes/recordings/abmatt/1.3.2/inputs/map.obj)
  verified to convert to `map_model.brres`. `scripts/record_tool_outputs.py --only abmatt`
  regenerates them with `wimgt` on PATH except one intentionally missing-wimgt case.
  Before recording, the setup validates the pinned rszst version, successful setup exit
  and a BRRES output; a silent failure cannot become a false ABMatt observation.
  The recorder replaces only variable elapsed seconds (`<duration>`) and PyInstaller's
  process ID (`[<pid>]`) and sanitises the work path, including doubled traceback
  separators. This keeps diagnostics and file effects comparable between runs.
- **Observed:** `convert` DAE and OBJ write BRRES (`bres` magic); no-wimgt prints an error
  yet exits 0 and writes a textureless BRRES. A valid pre-existing output without `-o`
  prints "already exists" and exits 0 without changing it; with `-o` it can print
  "Wrote file" even when bytes are unchanged. A junk pre-existing file instead crashes
  inside frozen Python (exit -1). A missing DAE/OBJ exits 1; a missing command file
  exits 0; bad command syntax, missing BRRES and missing destination parent exit -1.
  `-c` appends ` for *` to its argument and can fail to parse multi-word commands.
  Unknown/missing option arguments exit 2 with usage text. `-b ... -f set.txt -o` and
  two-archive material copy modify BRRES files; `-c info` prints four materials on the
  real rszst fixture archive. Textured and missing-wimgt stand-in BRRES outputs use
  distinct markers, so downstream tests cannot mistake a texture-loss path for a
  normal conversion; the rszst fake refuses both. Other unrecorded argv/input states
  exit 121 without writes. No Linux ABMatt operation recording or Linux-specific help
  capture exists, so Ubuntu fake CI is not real-tool parity.
- **Conversion adapter (P2-T05e2, verified 1.3.2 Windows 11):**
  `ctstudio.core.tools.abmatt.convert_model` stages `<model>.dae` (plus the textures it
  names) → `out.brres` in a private `ctstudio-abmatt-*` folder, so the MDL0 name comes from
  `model_name` (ASCII letters/digits; ABMatt cuts at `_`) and never from the user's file
  name; `convert_minimap` stages `map.obj` → `map_model.brres` so the bones are made
  (verified by `wiimm_kcl.minimap_auto` in the native test). Both put the pinned `wimgt`
  first on PATH, then run `-b out.brres -c info` on the result; `parse_info` must read
  every line and the model name must match. Measured silent losses the adapter turns
  into `AbmattError`: a texture absent beside the DAE (`WARN: Failed to find image`, grey
  solid colour, exit 0) or only in `textures/` (ABMatt does not look there, unlike rszst;
  `No texture matching`, exit 0), and `ERROR:` lines at exit 0. Texture references must be
  plain ASCII names beside the DAE and are checked before running. In a CJK folder the
  run still writes then crashes printing the path (exit 0); the adapter judges the staged
  output and the info report, not the log. Further measured: selectors are unanchored
  regex searches (`for oad` edits `road`; `^oad$` fails "No items found", exit 1) and
  `drawpriority` is accepted but not shown by `-c info` (for P2-T05e3).
  Adapter rows: [`scripts/abmatt_adapter_cases.py`](../../scripts/abmatt_adapter_cases.py).
- **Material edit and paste adapter (P2-T05e3, verified 1.3.2 Windows 11):**
  `ctstudio.core.tools.abmatt_edit.edit_materials` sets `xlu`/`cullmode` (the only keys
  `-c info` shows) on a staged `in.brres` via `edit.txt`; `paste_material` stages
  `src.brres`/`dst.brres` with `paste.txt`. Measured: command-file selectors are
  unanchored regex searches (`.` matches anything, so `^mat.001$` also edits `matX001`;
  `in model cours` matches `course`), so every selector is `for ^<re.escape(name)>$ in
  model ^<model>$`, and with two `-b` archives `in <archive> model ^<model>$` (`in model
  … in <archive>` is a parse error; an escaped `src\.brres` is read as a path). A
  selection matching nothing exits 1 ("No items found"), `PasteError` exits 1 for a
  multi-match copy, unknown keys exit -1 with the key list, bad values exit 1
  (`cullmode` is none/outside/inside/all; `drawpriority` 0-254 with an off-by-one
  message, ints only). An edit that changes nothing prints a blank line, writes nothing
  and exits 0: the adapter skips no-op edits and otherwise requires the archive to
  change, then requires the full `-c info` table to equal the expected one (row order,
  layers included). Paste carries settings and layer references, removes target textures
  left unused ("Unused textures: {'grass'} / (FIXED): Remove textures", reported as
  `removed_textures`), and pastes the source texture into another archive that lacks it
  (minimap paste: TEX0 added plus a "does not have UV channel(s)" WARN, reported in
  `warnings`). The copy source is never rewritten. `-d` with two `-b` files fails
  ("Multiple files for single destination"). `info tex0 for *` lists textures; `info
  texture` is a parse error.
- **Material texture layers and `set layer` (P7-T04b, measured 2026-12-18, rszst 5.11.5 /
  ABMatt 1.3.2, Windows 11):** both importers give every fixture layer wrap repeat/repeat,
  min filter `lin_mip_lin` and mag filter linear; the LOD bias is -1.0 from rszst and 0.0
  from ABMatt. The MDL0 layer layout is in `core/formats/brres.py`; the reader matches rszst
  `brres-to-json` `samplers` (`tests/integration/test_brres_reader_real.py`). On an rszst
  model, `set layer:<material> uwrap:clamp|repeat|mirror for ^<material>$ in model
  ^<model>$` (and `vwrap`, `lodbias:0.5`, `magfilter:nearest`) changed exactly the named
  material, read back the same by rszst and the reader. Min filter (corrected in P7-T04c2,
  measured 2026-12-18 by patching each GX value into an rszst model and saving with an
  unrelated `set material xlu` edit; ABMatt's own config sets `minfilter_auto=True`): **every
  ABMatt save** rewrites min filters to match the texture's mipmaps — on a texture without
  mipmaps the four mipmap filters become `linear` (`near`/`linear` stay), on a texture with
  mipmaps `near`/`linear` become `lin_mip_lin` (the mipmap filters stay). So
  `set layer:road minfilter:linear` on a texture with mipmaps applies and the same save puts
  `lin_mip_lin` back. (P7-T04b had read the first effect as "minfilter edits another
  material": fence's texture had no mipmaps.) Filters stay read-only (P7-T04). Wrap is applied this way
  by `abmatt_edit.edit_materials` (`MaterialEdit.wrap_u`/`wrap_v`, P7-T04c2) on every layer of
  the material, and confirmed with the reader: all layers of all materials must read as
  expected afterwards, the save's min-filter rewrite included
  (`tests/integration/test_material_rules_real.py`, both backends, with and without mipmaps).
  A `layer:` id is matched by exact name first (case ignored); a number is read as a layer
  position, so numeric picture names are refused, and a layer whose picture is not in the
  archive is refused before ABMatt runs (ABMatt would rename or drop it:
  `rename_unknown_refs`/`remove_unknown_refs`; for cull/transparency-only edits this is a
  PHASE_13 item). Without wimgt on PATH
  ABMatt prints "ERROR: wimgt not found" but still edits layers (exit 0). Not measured:
  BrawlCrate-saved and retail layers (palette name at +4, anisotropy and clamp bias after
  +0x28; the reader ignores those fields).
- **BRRES material names after import (P7-T04a, measured 2026-12-18, rszst 5.11.5 / ABMatt
  1.3.2, Windows 11):** the add-on's DAE gives each material a `name` (Blender's name without
  a `.001` suffix) and an `id` (`_safe_id`: spaces and dots made `_`, non-ASCII letters kept,
  `_1` added on a clash). rszst names the MDL0 material after the `name` (`Road Main`,
  `grass.v2`, `Zaun ü`), ABMatt after the `id` (`Road_Main`, `grass_v2`);
  `core/materials/rules.NAMING` records this and `changes` matches by that one name only, so
  "Road Main" (id `Road_Main`) and "Road_Main" (id `Road_Main_1`) never mix.
  - ABMatt edits: a name with a space cannot be written in a command-file selector
    (`abmatt_edit.editable_name` refuses it), so on the rszst route that material gets no
    settings (`Changes.unnamable`); the other materials are edited (`-c info` prints the
    spaced row, which `parse_info` now reads up to the tab). A dotted name (`grass.v2`) is
    addressed exactly (`^grass\.v2$`).
  - Non-ASCII: ABMatt cannot open a BRRES holding a material with a non-ASCII name (exit -1),
    so on the rszst route no material settings can be made for that model
    (`Changes.blocking` names the materials); ABMatt cannot import a DAE with a non-ASCII
    material id either (exit -1), so the ABMatt route fails the build for such a model
    (preflight message: Phase 13). Renaming the material in Blender (letters, digits, `_`)
    fixes both.
  - Not measured: non-ASCII texture names (texture references must already be plain ASCII
    names, see the ABMatt adapter above) and other models in the same BRRES. A material name
    holding a tab or a line-break character makes `-c info` unreadable, so every edit is
    refused with "unexpected line in the info report" (loud, not silent).
  - Tests: `tests/integration/test_material_rules_real.py`; probes kept out of the repo.

## System file-manager folder dispatch (P5-T03h)
- Windows 11 Explorer **[verified locally, 10.0.26100.8875]**: absolute
  `%WINDIR%/explorer.exe` followed by one absolute directory argument, no switches and no shell.
  Launched with the existing detached runner from a scratch directory containing spaces,
  `café` and `日本`; Shell.Application reported the exact folder in its window list and a
  synthetic marker stayed unchanged. Only the newly created, exactly matching probe window
  was closed. Explorer can hand over to an existing shell, so a returned PID is not proof
  that its process owns the window; no early-exit status is used as display confirmation.
- Linux `xdg-open ABS_DIRECTORY` **[verified Ubuntu CI, xdg-open 1.1.3, commit b57ff16]**:
  [manual](https://portland.freedesktop.org/doc/xdg-open.html) documents one path/URL and exit
  codes 0 success, 1 syntax, 2 missing path, 3 missing helper, 4 action failure. Absolute
  directories avoid leading-dash option and URL interpretation. The
  [XFCE source branch](https://cgit.freedesktop.org/xdg/xdg-utils/tree/scripts/xdg-open.in)
  probes `exo-open --help`, then passes the path as one argument to `exo-open`.
  `tests/integration/test_folder_dispatch.py` passed against the real installed Linux dispatcher
  with an isolated synthetic XFCE helper, exact Unicode argv/cwd and success/failure exits
  0/4 (Integration job 127028566065; JUnit records the native version). This
  does not test a real Mint file-manager window or its desktop associations. The native
  failure probe asserts the adapter requests its normal 0.4-second watch, then observes the
  real process for up to five seconds to tolerate CI startup delays. Unit contracts pin the
  production watch; the longer test observation does not extend it in the application.
- `core.tools.folders` requires an existing directory and resolved executable, invokes only
  `process.launch_detached`, and never opens documents through file associations. Linux uses
  a 0.4-second early-error watch; late failures cannot be observed after dispatch. A receipt
  means process dispatch only, never confirmed display. Missing folders/tools and early
  failures are typed actionable errors; no directory or user file is created/changed.

## Blender + Blender-MKW-Utilities
- Add-on: https://github.com/Le-Sponk/Blender-MKW-Utilities (fork of Gabriela-Orzechowska's), GPL-2.0-or-later,
  verified on Blender 4.0.2, 4.1.1, 4.2.9 LTS, 4.5.9 LTS, 5.2.1 LTS with Wiimms v2.42a and ABMatt v1.3.2 **[doc]**
- Headless pattern used by the add-on's own tests **[doc]**:
  `blender -b --factory-startup --python verify.py -- <addon-dir>`
- **5.2.2 Windows operation recordings (P2-T04e):** 16 real invocations through the
  process runner, `tests/fakes/recordings/blender/5.2.2/windows-ops.json`, with exact
  scripts and a retained 109,783-byte known-good `.blend` in `inputs/`. The recorder
  checks that the executable's self-reported version banner matches the catalogue pin
  (not its binary identity) and scrubs only variable report elapsed times (`<elapsed>`),
  not the build timestamp; work-folder paths are sanitized. Each retained input has a
  full SHA-256 in the operation recording, checked before replay.
  `-b [good.blend] --factory-startup [--python-exit-code 7] --python SCRIPT -- ARGS`
  runs Python and passes arguments after `--`. An ordinary script exception prints a
  traceback but exits **0** and prints `Blender quit`; with `--python-exit-code 7`
  it exits **7** and adds `Error: script failed`. `sys.exit(3)` exits **3** without
  a quit line. A missing script defaults to exit **0** (or 7 with that flag).
  **Bridge jobs must supply `--python-exit-code N` with a nonzero N** and check the
  subprocess result; otherwise a Python failure returns 0 and looks successful.
  Missing/unsupported `.blend` and a flag treated as a missing file exit **1**;
  `bpy` imports work in real Blender, not in the fake test interpreter.
  The seventh executable fake runs only byte-matched recorded scripts, checks the
  known-good `.blend` byte-for-byte, and refuses unknown argv/inputs with **121**
  before executing scripts. It is not a Blender renderer/add-on emulator; a live
  script can produce a different output when its environment changes. These are
  Windows measurements; Ubuntu fake replay translates path separators only and
  does not verify real Linux Blender behaviour.
- **Script adapter (P2-T05f, Windows 5.2.2):** `ctstudio.core.tools.blender.run_script(blend,
  script, args, *, timeout, executable, tool_dirs, cancel, log_path, on_line)` runs
  `blender -b [ABS.blend] --factory-startup --python-exit-code 113 --python ABS.py [-- ARGS]`
  in the script's folder. Measured: `--python-exit-code` placed **after** `--python` is
  ignored (a failing script exits 0), and N outside 1..255 is not usable, so the adapter
  always puts 113 first. Arguments after the first `--` reach `sys.argv` verbatim, including
  further `--` and `-b`; absolute paths with spaces, `é` and `日本` work (native test).
  Every nonzero exit raises `BlenderError` (with `exit_code`; `details` = stderr then stdout
  tails): 113 **with** Blender's `Error: script failed` line → the script's last exception
  line; 1 with a `| ERROR …` stdout report → "could not open X.blend: …"; anything else →
  "blender exited N" (so a script's own `sys.exit(113)` is not mistaken for an exception).
  The script, `.py` suffix, `.blend` suffix/existence and NUL-free text arguments are
  checked before Blender starts. `tool_dirs` are prepended to PATH because
  `--factory-startup` ignores add-on tool preferences. A Flatpak-discovered Blender is
  refused with `ToolNotFound` until its sandbox paths are verified. Runner timeouts and
  cancellation propagate; the native test shows a timed-out script is stopped before it
  can write. Adapter rows: [`scripts/blender_adapter_cases.py`](../../scripts/blender_adapter_cases.py);
  the fake repeats the script path exactly as given in `Error: script failed`.
- KCL export: objects must end in `_F` + 4 uppercase hex digits; exporter reports exported/skipped
  objects and extents on stdout (`[MKW Utilities] KCL export: …`) **[doc]**; default un-bean mode
  `LOWER` passes `--kcl-script=<plugin dir>/lower-walls.txt` to `wkclt` **[doc]**.
- Collada export methods: FbxConverter (Windows default when present) or built-in writer (Linux/macOS,
  Blender 5.x); built-in writes `<triangles>` per material and can copy textures next to the DAE;
  strips Blender `.001` suffixes **[doc]**.
- Tool discovery inside the add-on: preference folder → PATH → standard locations; handles Flatpak/Snap **[doc]**.
- **Open questions (S2):** operator `bl_idname`s and parameters; which exports need a UI context; how to
  pass tool paths when `--factory-startup` ignores user preferences.

## BrawlCrate
- **v0.42 Hotfix 1** (`v0.42h1`, commit `86520de`), x86, .NET Framework **4.7.2** **[doc: csproj]**;
  the add-on README's "32-bit only" is confirmed by the release asset.
- Linux via Wine, **verified S7**: `WINEARCH=win32` prefix + `winetricks -q win10 dotnet48`, then
  `wine BrawlCrate.exe <path>`. Wine Mono is not enough (`Wine Mono is not installed`, exit 255).
- argv **[verified S7 + source `BrawlCrate/Program.cs:413-554`]**:
  `BrawlCrate.exe [/audio:directsound|/audio:openal|/audio:none ...] [file] [node path in that file]`.
  First-argument special modes: `/changelog` (writes files and exits), `/gct [file]`, and a first
  argument ending `.gct`/`.txt` opens the GCT editor instead.
- **No single-instance logic**: `Main` always reaches `Application.Run`, so every launch is a new
  window **[verified S7 (Wine) + P0-T13 (native Windows)]**. The window title becomes the opened
  path: `BrawlCrate v0.42-h1 - <path>` natively, Unicode intact.
- Native Windows 11 **[verified P0-T13]**: user install at any folder (here the Desktop), PE32,
  `FileVersion 0.42.0.1`; `BrawlCrate.exe <path> /audio:none` opens the file; registers **no**
  file associations for `.brres/.kmp/.szs` (so a double-click opens nothing until the user
  associates it — CT Studio must launch by argv, not `ShellExecute` on the document).
- Model preview (OpenGL) **renders natively on Windows 11** — human check, 2026-09-27, on a real
  course model (not a fixture). Still unknown on Linux with a real GPU; fails under Wine/llvmpipe.
- VM/no-GPU error "Unable to find an entry point named 'glActiveTexture'" → needs a real GL driver or
  Mesa llvmpipe (system-wide) **[doc: add-on README]**
- Plugin system (BrawlAPI, Python scripts in Loaders/Plugins folders; e.g. EasyReplace automates model
  importing) → basis for optional P14 bridge **[doc]**
- **Not verified:** KMP support (no `KMP`/`RKMD` entry in `FileFilters.cs`/`ResourceType.cs`; an
  unknown file falls back to a raw-data node), and whether the model preview works under Wine.

## RiiStudio (GUI)
- **Alpha 5.11.5** (`09e5754`), Windows build is **PE32+ x86-64, console subsystem** — so on Linux it
  needs a **win64** Wine prefix; a win32 one fails with `Bad EXE format` **[verified S7]**.
- Opens BRRES/BMD/KMP and post-effect formats `.bblm .bdof .bfg .blight .blmap` **[doc]**; the
  positional path is dispatched by suffix (`source/frontend/EditorFactory.cpp`).
- argv **[verified S7 + source `source/frontend/Frontend.cpp:35-57`]**: only `argv[1]` is read;
  `--update` forces an update, anything else is a file path. Extra arguments are ignored.
  No single-instance mechanism.
- **A failed load looks like a success**: opening ABMatt's BRRES printed
  `Failed to read MDL0 course: Invalid quantization for normal data: U16` and the window stayed up,
  empty, with no dialog **[verified S7]**. The `File: <path>` line is printed **only when stdout is a
  tty**, so a pipe sees nothing.
- **That `File:` output also depends on the update check** **[verified S7 + S8, run + source]**:
  RiiStudio contacts `api.github.com/repos/riidefi/RiiStudio/releases/latest` at startup, before it
  loads the file. When that fails (blocked network, dead proxy) the `File: <path>` line **never
  appears** — only `Cannot connect to Github to check for updates: …`. Reproduced deterministically
  twice.
- **The update check cannot be disabled** **[verified S8, source at `Alpha-5.11.5`]**: `UpdaterView`
  is a plain member of `RootWindow` (`source/frontend/root.hpp:63`) and its constructor calls
  `Updater::Init()` → `InitRepoJSON()` unconditionally (`source/updater/updater.cpp:166-178`). The
  only switch, `setCheckUpdate()` (`root.hpp:83`), is **never called anywhere in the tree** and
  gates only whether the update *dialog* draws (`root.cpp:182`), not the network call. There is no
  CLI flag, environment variable, config file or build define for it; RiiStudio writes no settings
  file either (only `imgui.ini` for layout).
- **Consequence for the `editors` adapter (P2-T05/P5-T07):** never infer "file opened" from
  RiiStudio's `File:` output. It is absent on any offline machine, and absence means nothing about
  whether the load succeeded. See TD-001.
- **Native Windows [verified P0-T13]**: the release zip's `RiiStudio.exe` (console subsystem).
  Two launches → **two processes, two windows**: no single-instance forwarding (first measurement
  on any platform; previously source-read only). Title is the fixed version banner. The
  `File: <path>` line appears on a real console (probe: `CREATE_NEW_CONSOLE` + reading the
  console buffer); with a pipe, stdout carries only the JSON update-check dump and log lines.
  The ABMatt BRRES fails with the same U16 error, window stays up. **Non-ASCII paths fail
  silently** (see the table above).
- Material presets import/export in the GUI **[doc]**.

## Lorenzi's KMP Editor
- https://github.com/hlorenzi/kmp-editor · Electron/Node · **v0.7.7** (`34b7016`) **[doc]**
- **No Linux release, ever** (checked back to v0.7.0: Windows `.exe` + macOS arm64 only) **[doc]**.
  Two working routes **[verified S7]**: the Windows installer, which unpacks an **x86-64** Electron
  app (so: win64 prefix, not win32), or `npm install && npx electron-builder --linux dir`, which
  additionally needs `libnss3`.
- argv **[verified S7 + source `src/mainWindow.js:180-184`]**: `process.argv[1]` is opened
  unconditionally, with **no flag parsing**. `editor --no-sandbox track.kmp` therefore opens
  `--no-sandbox`, fails, and silently shows `[New File]`. Pass the path first, or set
  `ELECTRON_DISABLE_SANDBOX=1`. Window title is `[<path>] -- Lorenzi's KMP Editor v0.7.7`.
- **`course.kcl` auto-load confirmed** **[verified S7]**: it loads `<KMP directory>/course.kcl` —
  a hard-coded, all-lowercase name, which matters on Linux — and silently falls back to a default
  box when it is absent (58 % of the screen differs between the two).
- No `requestSingleInstanceLock`: each launch is its own window **[verified S7 + P0-T13 native]**.
- **Native Windows [verified P0-T13]**: the release `Lorenzi.s.KMP.Editor.0.7.7.exe` is an NSIS
  installer wrapping `$PLUGINSDIR/app-64.7z`; 7-Zip expands it to a portable x86-64 Electron app
  without installing. `<exe> <path>` opens the file, title `[<path with forward slashes>] --
  Lorenzi's KMP Editor v0.7.7`; ~4 processes per window (Electron). Two launches → two windows.
  Harmless stderr noise when two instances share a profile: `Unable to move the cache: Access is
  denied`. GitHub publishes no digest; ours: `b6028b1a…40ef`.
- **Linux [verified HC1, owner's Mint host, 2026-12-01]**: the Windows build under Wine draws
  its window with **no text** (Electron 32; `winetricks` fonts did not help). The native build
  works: in a clone, `npm install && npx electron-builder --linux dir` gives
  `dist/linux-unpacked/hlorenzi-kmp-editor`; chosen in Settings → Tools it opened the project's
  KMP from Open in… with no permission or sandbox change. This is the Linux route
  (docs/user/OPEN_IN.md).
- **Open question:** save behaviour (in place? atomic? backup?) — P5-T06 needs it.

## KMP Cloud
- **v1.2.0.1** (2012-11-25), Windows C# WinForms, **.NET Framework 4.0** (`KMP Cloud.exe.config`);
  unmaintained, distributed as a ZIP from the wiki's Google Drive link **[doc: mkwiiki]**
- Runs on the same **win32 + dotnet48** prefix as BrawlCrate **[verified S7]**.
- argv **[verified S7 + IL of `KmpCloud.Form1`]**: `args[0]` is opened via `LoadX.Open`; later
  arguments are ignored. No single-instance logic.
- **The window title is always `VulcSoft KMP Cloud`** — the opened file appears only as a node in
  the tree pane, so a title check cannot tell "opened" from "failed" **[verified S7]**.
- A first-run "Welcome" dialog appears on a fresh profile (seen natively too: the first native
  launch showed `Welcome`, later ones did not).
- **Native Windows [verified P0-T13]**: runs directly on .NET Framework 4.x (no install step);
  wiki download (Google Drive `1jHiBnnv…`) sha256 `85e11938…928f`. Two launches → two
  processes, two `VulcSoft KMP Cloud` windows. Registers no file associations.

## Dolphin / DolphinTool
- Verified on **`Dolphin [master] 2503`** (Debian `dolphin-emu 2503+dfsg-1+deb13u1`); source read
  at tag `2603a`. Debian installs the binaries in **`/usr/games`**, not `/usr/bin`.
- `dolphin-tool extract -i game.iso -o out [-p DATA|-g] [-s /sys/main.dol] [-l] [-q]` **[doc]**;
  it also reads an **extracted** game, so `dolphin-tool extract -i <game>/sys/main.dol -l` lists the
  disc tree without booting anything **[verified S8, run]**.
- Launch **[source `2603a`: `UICommon/CommandLineParse.cpp`, `DolphinQt/Main.cpp`]**:
  `-e/--exec` is repeatable and wins over positionals; a bare positional is used only when `--exec`
  is absent, and only the first one. `-u/--user` overrides the user directory for that run;
  `-b/--batch` hides the UI and needs a game. No single-instance path — each launch builds its own
  `QApplication`. Prefer `--exec=<absolute path>`.
- **Two binaries, and the difference matters** **[verified S8, run]**:
  - `dolphin-emu-nogui -p headless -v Null --exec=<missing>` exits **1** and prints
    `The specified file "..." does not exist` / `Could not boot the specified file`.
  - `dolphin-emu --batch --exec=<missing>` **hangs**: `--batch` hides the UI but not the panic
    dialog, so it waits on a modal `Warning` box forever. Use the nogui binary when CT Studio needs
    to know the outcome, or pass `-C Main.Interface.UsePanicHandlers=False`.
  - A successful boot never exits on its own; emulation runs until the process is killed.
- **Booting an extracted game** **[verified S8, run]**: `--exec=<game>/sys/main.dol` boots as a disc
  when `sys/boot.bin` (≥ 0x20 bytes) sits beside the DOL (`DiscIO/DirectoryBlob.cpp`
  `IsValidDirectoryBlob`). `--exec=<game folder>` is **rejected** (`Could not recognize file`,
  exit 1) — the app must append `sys/main.dol`. Paths with spaces are fine.
- **Riivolution from the CLI** **[verified S8, run]**: there is no Riivolution flag, but Dolphin
  accepts its own **game-mod descriptor** JSON via `--exec` (`DiscIO/GameModDescriptor.cpp`):
  ```json
  {"type": "dolphin-game-mod-descriptor", "version": 1, "base-file": "<game>/sys/main.dol",
   "display-name": "...",
   "riivolution": {"patches": [{"xml": "<abs>.xml", "root": "<abs dir>",
     "options": [{"section-name": "...", "option-id": "...", "choice": 1}]}]}}
  ```
  `type` and `version` are both enforced — either wrong rejects the whole file with
  `Could not recognize file`, exit 1. A relative `base-file` resolves against the JSON's own folder.
- **A broken Riivolution patch is silent** **[verified S8, run]**: a descriptor whose XML is missing,
  malformed, or scoped to another game id still boots, **exit 0**, with no log line at max verbosity
  (`RiivolutionParser.cpp:352-354` skips invalid patches with `continue`; the only Riivolution log
  calls in the tree are memory-patch/HLE overlap warnings). CT Studio must validate its own XML and
  must never report "launched" as "patched".
- `-u <dir>` creates the user directory on demand, including `Load/Riivolution`, but
  `dolphin-emu-nogui` does **not** create `Config` at startup (observed: `Dump GBA Load Wii` only).
  So never probe for `Config` to decide whether a user directory is usable **[verified S8, run]**.
  *(How the GUI binary populates the same directory was not measured — it creates nothing on a
  `--version` run — so no nogui-versus-GUI comparison is claimed here.)*
- Riivolution content folder for GUI use: `<Dolphin user dir>/Load/Riivolution`
  (Windows `%APPDATA%\Dolphin Emulator\Load\Riivolution`;
  Linux `~/.local/share/dolphin-emu/Load/Riivolution`) **[doc]**.
- **Not verified:** that a patched slot file actually loads in-game (needs the real game, HC3);
  MKW-SP "My Stuff"; native Windows/macOS builds; `--save_state` / `--movie`.

## Wine / winetricks (Linux only)
- Pass Windows program arguments after the program; set `WINEPREFIX`; convert paths with `winepath -w` **[doc]**
- **Prefix architecture is not a preference** **[verified S7]**: a PE32 (x86) app needs `WINEARCH=win32`,
  a PE32+ (x86-64) app needs win64, and the mismatch fails with `Bad EXE format`. Check with `file`.
- `winepath -w` works and is what the adapter should use, **but** Wine also accepts a raw POSIX path
  through its `Z:` mapping (BrawlCrate opened one). Convert anyway; do not rely on the accident.

**P2-T05g2 probe (Linux Mint 22.3 Cinnamon X11, kernel 7.0, Wine `9.0~repack-4build3` Ubuntu,
winetricks 20240105; `spikes/p2t05g2_wine_probe.py`, run by the human 2026-10-29).** Measured:
- `/usr/bin/wine` is the only launcher on PATH (no `wine64`); `wineserver` is `/usr/bin/wineserver`.
- PE headers: RiiStudio 5.11.5 `PE32+ x86-64` (console subsystem), Lorenzi 0.7.7 `PE32+ x86-64`,
  BrawlCrate v0.42h1 `PE32 i386` .NET. `system.reg` starts with `#arch=win32|win64`; a win64
  prefix has `syswow64`. `wineboot -u` took 6–8 s per new prefix, also for `préfixe 64 é`.
- `winepath -w` and `winepath.exe -w` agree: `/home/…/dossier é 日本/pièce course.kmp` →
  `Z:\home\…\dossier é 日本\pièce course.kmp`, the same for a missing file, round-trips with
  `-u`, and a non-ASCII prefix folder changes nothing. rc 0 every time.
- Good launches (RiiStudio and Lorenzi in win64, BrawlCrate in win32 + dotnet48 + win10):
  first window at 2.8–3.8 s and **`wine` itself was still running at 25 s** (for RiiStudio and
  Lorenzi the window belongs to a child, with `start.exe` in the same session). RiiStudio
  started on a `dossier é 日本` path (unlike native Windows) and on a raw POSIX path; its
  title never names the file. Lorenzi's title is `[Z:/…/pièce course.kmp] -- …`; BrawlCrate's
  `BrawlCrate v0.42-h1 - Z:\…\pièce map_model.brres`.
- Failures are immediate and textual: a PE32+ editor in a win32 prefix → rc 1 at 0.5 s,
  `ShellExecuteEx failed: Bad EXE format for Z:\…\RiiStudio.exe.`; BrawlCrate without .NET →
  rc 255 at 0.5 s, `err:mscoree:CLRRuntimeInfo_GetRuntimeHost Wine Mono is not installed`.
- `SIGTERM` to the `wine` launcher closed Lorenzi's window; `wineserver -k` closed every window.
- `winetricks -q dotnet48` rc 0 in 121 s, `winetricks -q win10` rc 0 in 3 s, on a win32 prefix.

**`wine.py` + `editors.open_in` (P2-T05g2).** `exe_arch` reads the PE header (PE32/i386 →
win32, PE32+/x86-64 → win64, anything else refused); `prefix_arch` reads `#arch=` from the
`system.reg` header only. A 64-bit editor in a win32 prefix is refused **before** anything
starts. The document goes through `winepath.exe -w` (`run()`, 60 s timeout, last stdout line
must look like `X:\…`), then `[wine, exe, <windows path>, *options]` starts with
`WINEPREFIX` via `launch_detached(watch=3.0)`: a non-zero exit within 3 s raises, translated
to `WineError` for `Wine Mono is not installed` (hint: `winetricks -q dotnet48 win10`) and
`Bad EXE format`, otherwise `ToolFailed` with the last 50 output lines. On Linux,
`open_in(..., wine_prefix=)` runs a discovered `launcher="wine"` editor or a configured `.exe`
that way; without a prefix it raises with the measured recipe for that editor (`win32` +
dotnet48 for BrawlCrate/KMP Cloud, `win64` for RiiStudio/Lorenzi). Blender is never run in
Wine; Flatpak stays refused. The RiiStudio non-ASCII warning is native-only. Not measured:
KMP Cloud under this Wine, failures after 3 s, Wayland sessions.

**P5-T07c3b1 checked runtime/complete argv boundary (synthetic process proof only).**
`validate_runtime` returns canonical executable/Wine/prefix paths after fresh regular-file,
PE and prefix-header inspection. Prefix inspection now also runs for 32-bit programs;
missing/damaged prefixes fail before winepath or editor startup. `launch_argv` accepts
already-complete tokens and an explicit checked cwd; it performs no conversion, substitution,
shell parsing or built-in option insertion. Unicode, spaces, empty and metacharacter tokens
remain distinct, with WINEPREFIX and the existing three-second watch. Both launch entrypoints
share early .NET/architecture explanations; other startup errors retain their identity/cause.
Unsafe text and ordinary inspection errors become actionable typed errors; interrupts escape.
Two actual synthetic Wine executable launches write independent atomic argv/cwd/environment
receipts and leave synthetic inputs unchanged. This proves the real process boundary, not
Wine/editor loading or saving. Custom Wine placeholders/dispatch remain P5-T07c3b2.

**P5-T07c3b2 custom Wine substitution/dispatch (synthetic only).** Explicit Linux `.exe`
custom choices require both a supplied Wine executable and prefix. Existing native choices
ignore unused Wine metadata; no discovery or built-in defaults are added. CustomTool keeps
safe grammar, escaped braces and empty format specs. Only referenced canonical file/dir/
project values are converted with the verified `winepath.exe -w` contract above, once per
unique value per request; literal tokens, empty arguments and their order are unchanged.
Checks precede helpers and run again after conversion before the existing complete-argv
Wine owner starts the editor. Two actual synthetic public requests exercise helper argv,
parent cwd, WINEPREFIX and detached launch receipts without patching the three-second watch.
This is process/conversion evidence, not actual Wine/editor loading or saving. Saved-choice
loading and mounted UI are later leaves.

**P5-T07c3c1 saved-choice routing (unit/owner boundary).** `open_saved` loads settings on every
request for an explicit `EditorChoice("builtin"|"custom", id)`. Equal ids retain separate tool
namespaces; the existing per-id prefix metadata stays shared. Existing owners keep discovery,
flags, warnings and launch-only receipts. Recognized corruption or a removed custom choice
refuses without writes or fallback; native launches ignore unused Wine executable text.
This leaf uses process-boundary spies, not real Wine/editor loading. Real-process saved-choice
acceptance and the combined original dispatch criteria remain P5-T07c3c2.

**P5-T07c3c2 synthetic saved-choice process acceptance.** New normal-Check tests run the actual
settings/facade/native/Wine/process owners with generated receipt-writing executables. Only
OS selection is controlled; helper and editor launch calls are real. Two requests change saved
configuration for each namespace/route, with separate document/project folders and exact
argv/cwd/WINEPREFIX, distinct launch/writer PIDs and unchanged input-byte checks. Post-success
refusals observe real runner entry and retained receipt bytes; a no-receipt process control
exposed the previous fixed-delay observation gap. This is synthetic dispatch/conversion only,
not new external-tool flag verification, actual Wine/editor loading/save or desktop evidence.
Original criteria are mapped in `EDITOR_DISPATCH_ACCEPTANCE.json`; execution proof is separate.

---

## Launch contracts (S7, P0-T10 — verified by real GUI launches unless marked)
Evidence: [SPIKES.md §S7](../dev/SPIKES.md#s7--external-editor-launch-contracts-p0-t10),
`spikes/out/s7/s7_findings.json`, `tests/integration/test_editor_launch.py`.

| Tool | OS | Launcher | File arg opens file? | Single instance? | Notes / evidence |
|---|---|---|---|---|---|
| BrawlCrate v0.42h1 | **Win 11 native [P0-T13]** | direct | **yes** | **no** | title `BrawlCrate v0.42-h1 - <path>`; Unicode path fine; no file association registered |
| BrawlCrate v0.42h1 | Linux | wine, **win32 + dotnet48 + win10** | **yes** | **no** | `winepath -w`; a POSIX path also worked (Wine's `Z:` mapping); title becomes the path |
| RiiStudio 5.11.5 | Linux (wine **win64**) | wine, x86-64 exe | **yes** | **no** *[source only]* | title never names the file; `File: <path>` on stdout, tty only — **and only when its GitHub update check completes** (see below) |
| RiiStudio 5.11.5 | **Win 11 native [P0-T13]** | direct | **yes** (ASCII paths only) | **no** *[measured]* | `File:` on a console, not a pipe; **non-ASCII path: silent failed load** |
| Lorenzi KMP Editor 0.7.7 | Linux | wine win64, or source build | **yes** | **no** | title `[<path>] -- …`; `course.kcl` auto-load confirmed |
| Lorenzi KMP Editor 0.7.7 | **Win 11 native [P0-T13]** | direct (7-Zip-expanded, not installed) | **yes** | **no** | title `[<path, / separators>] -- …`; Unicode fine; `course.kcl` auto-load not re-checked |
| KMP Cloud 1.2.0.1 | Linux (wine **win32 + dotnet48**) | wine | **yes** | **no** | title is fixed; the file name appears only in the tree pane |
| KMP Cloud 1.2.0.1 | **Win 11 native [P0-T13]** | direct | yes *[Wine pixels + IL; native pixels not captured]* | **no** | fixed title; first launch shows `Welcome` |
| Blender 5.2.2 | Linux | direct/flatpak | **yes** (`blender file.blend`) | **no** | a second positional replaces the first |
| Dolphin `2503`/`2603a` | Linux | direct | `--exec=<file>` **[run S8]** | **no** **[source]** | bare positional works only without `--exec`; see ADR-018 |

**Native Windows rows are measured (P0-T13)** by `spikes/s7_native_windows.py`: direct argv
launches from a path containing spaces, `é` and `日本`, windows read with `EnumWindows`, processes
counted per launch. Still **not** measured natively: file-association / double-click launches
(none of the editors registers an association on this machine, so there is nothing to compare
against without editing the user's registry), save behaviour, BrawlCrate's model preview, KMP
Cloud's tree pane (pixels), Lorenzi's `course.kcl` auto-load. Those stay HC1 step 9. The Wine
rows remain the **Linux** contracts (ADR-019).

**One path per launch.** No tool accepts two documents:
- BrawlCrate's `argv[1]` is a **node path inside** `argv[0]`'s file, not a second file.
- RiiStudio reads `argv[1]` only (`--update` is the one reserved value).
- Lorenzi reads `process.argv[1]` only, with **no flag parsing** — a flag before the path
  is opened as if it were the file, and the editor silently shows `[New File]`.
  Put options after the path, or use `ELECTRON_DISABLE_SANDBOX=1`.
- Blender loads the last positional.
- Dolphin's `--exec` is repeatable (multi-disc), which is not "two documents".

**A running process is not a loaded file.** RiiStudio opened ABMatt's BRRES, printed
`Failed to read MDL0 course: Invalid quantization for normal data: U16` (the S3b wall) and
stayed up with an empty editor and no dialog. `open_in()` must not report success from a
healthy process, and must not check window titles (two of five never name the file).

**`editors.open_in` (P2-T05g, native Windows only).** `open_in(tool_id, document, *,
executable=None) -> Launched(tool_id, pid, document, warnings)` resolves the document,
accepts only the measured types (BrawlCrate/RiiStudio `.brres`/`.szs`, Lorenzi/KMP Cloud `.kmp`,
Blender `.blend`; case-insensitive), and runs `[editor, document, *options]` through
`launch_detached` with cwd = the document's folder (BrawlCrate gets `/audio:none` after the
path). P2-T05g probe, Windows 11, document in `dossier é 日本`: every editor started one
window per launch with cwd = the document folder **or** the editor folder (RiiStudio still
loads its relative `./fonts`); titles named the file for BrawlCrate, Lorenzi and Blender only.
A detached editor survived its launcher exiting **and** a plain `taskkill /F` of it; only
`taskkill /T` of the launcher's tree took it down. RiiStudio on a non-ASCII path launches
with a warning (silent empty load). Wine launches: see "Wine / winetricks" (P2-T05g2);
Flatpak launchers still raise `ToolNotFound`.

**Lorenzi prerequisite (P5-T07b1).** The adapter now requires an actual sibling file whose
entry name is exactly lowercase `course.kcl` before editor discovery, Wine or launch. A directory,
a case-only variant on Windows, or a collision in the working directory does not qualify.
Inspection failures raise an actionable `EditorError`; no KMP/KCL bytes are rewritten. This
checks presence/type, not KCL format or content readability. Worker/menu eligibility remains
P5-T07d/e; this guard alone does not add an Edit KMP menu.

**SZS native capability (P5-T07b audit, 2026-11-14; adapter P5-T07b2).** Windows 11:
BrawlCrate v0.42-h1 (`[exe, document, /audio:none]`) named the synthetic `.szs` in its owned
window title; RiiStudio 5.11.5 (`[exe, document]`) showed a populated Level Editor, archive
entries and parsed KMP tree counts in locally inspected native-window pixels. Both used
cwd=document.parent. The archive was built by installed Wiimm 2.42a `wszst create DIR --dest
OUT.szs` from the committed synthetic `wszst/2.42a/inputs/` course.kmp, course.kcl and
map_model.brres (renamed course_model.brres); provenance hashes matched. Exact RiiStudio tag
source `09e5754d56562219c87390c8d64ef31110725ccd` corroborates `.szs` → Level Editor → Yaz0/U8.
RiiStudio logged model-matrix warnings; no warning-free validation, preview correctness, save
or round-trip claim. Native capture/logs remain local scratch, never uploaded. This one
capability observation is not a runtime loaded-document receipt: `Launched` remains launch-only,
no window-title or `File:` parsing. Linux/Wine SZS loading is unmeasured, not declared unsupported.
The b2 adapter accepts `.szs`/`.SZS` for BrawlCrate and RiiStudio only, using those existing
positional arguments; there is no extraction, guessed flag or new loaded-document receipt.
`ctstudio open track.szs` chooses the first installed editor, BrawlCrate before RiiStudio;
`--with riistudio` selects RiiStudio. It still reports `Started`, not `Loaded`, and preserves
the existing native RiiStudio non-ASCII path warning.

A b2 native adapter probe launched the rebuilt synthetic archive through `open_in` with the
exact previously measured executable hashes: BrawlCrate 0.42-h1 named the file in its owned
title and RiiStudio 5.11.5 exposed its owned window. Archive bytes were unchanged, and only
owned PIDs were terminated and verified gone. This confirms adapter dispatch, not additional
loading/save/round-trip correctness or human HC1 completion. An integration test rebuilds
the three-input synthetic SZS with real Wiimm and dispatches two documents through the real
runner to fake editors, checking separate launch/child receipts, exact argv/cwd, warnings and
unchanged source/archive bytes without claiming native Wine loading.

**Custom native dispatch (P5-T07c3a).** `custom_editors.open_custom(id, CustomTool, document,
project=...)` uses the user's existing argv-token contract, not a new third-party CLI contract.
Canonical document, its parent and the project directory replace `{file}`, `{dir}` and
`{project}`; safe empty specs and escaped braces retain existing behavior. It freshly validates
regular executable/document files and project-directory existence and rejects unsafe text
before spawning via the existing detached runner. Each supplied token stays one token,
including empty strings, spaces, Unicode and shell-looking literals; no shell parser or
built-in editor flags/defaults/discovery are used. Two synthetic fake-editor launches with
receipts exercise real native processes, not editor loading; even a custom id equal to a built-in id
remains custom. Typed inspection causes and process failures are preserved. This leaf neither
loads saved choices nor starts Wine or adds UI; Linux `.exe` is explicitly refused with native/
Wine guidance. Saved-choice wiring is c3c, Wine is c3b. No new editor flag/loading claim follows.

## Verified command table (fill in; adapters must only use rows marked verified)
Every flag in this table and the S3b conversion table is checked against the pinned tool's
recorded help by `tests/unit/test_help_contract.py` (P2-T04a; recordings in
`tests/fakes/recordings/<tool>/<version>/`, Windows only so far). A new row with a flag
that tool's help for that subcommand does not list fails the gate.
| Tool | Version | Operation | Exact argv template | Exit codes | Output parsed? | Verified how |
|---|---|---|---|---|---|---|
| wszst | 2.42a r8989 | version banner | `wszst version` | 0 | not yet | real run, P0-T02 |
| wkclt | 2.42a r8989 | version banner | `wkclt version` | 0 | not yet | real run, P0-T02 |
| wkmpt | 2.42a r8989 | version banner | `wkmpt version` | 0 | not yet | real run, P0-T02 |
| wimgt | 2.42a r8989 | version banner | `wimgt version` | 0 | not yet | real run, P0-T02 |
| blender | 5.2.2 LTS | version | `blender --version` | 0 | not yet | real run, P0-T02 |
| abmatt | 1.3.2 (release) | usage banner | `abmatt --help` | 0 | not yet | real run, P0-T02 |
| wkclt | 2.42a r8989 | analyze KCL | `wkclt analyze FILE.kcl` | 0; 36 not KCL/OBJ; 78 missing; 108 on `--long` | adapter, P2-T05c2 | real run, P0-T03/P2-T05c2 |
| wkclt | 2.42a r8989 | per-flag triangle table | `wkclt flags FILE.kcl` | 0; 36; 78 | adapter, P2-T05c2 | real run, P0-T03/P2-T05c2 |
| wkmpt | 2.42a r8989 | compile KMP text | `wkmpt encode SRC.txt --dest OUT.kmp [--overwrite]` | 0, **also on script errors** (`! wkmpt:` on stderr) | adapter, P2-T05c | real run, P0-T03/P2-T05c |
| wkmpt | 2.42a r8989 | decode KMP to text | `wkmpt decode FILE.kmp --dest OUT.txt --overwrite [--brief]` | 0; 36 not a KMP; 64/82/78 | adapter, P2-T05c | real run, P0-T03/P2-T05c |
| wimgt | 2.42a r8989 | PNG → TEX0 | `wimgt encode IN.png -x TEX.<FMT> [--n-mipmaps N] --dest OUT.tex0 [--overwrite]` | 0; 110 bad format; 108 N>20; 64/82/78 | adapter (TEX0 header), P2-T05c | real run, P2-T05c |
| wszst | 2.42a r8989 | build SZS from a stage dir | `wszst create DIR --dest OUT.szs --overwrite [--compr=LEVEL]` | 0 = ok | no | real run, P0-T04 |
| wszst | 2.42a r8989 | rebuild a BRRES from its extracted folder | `wszst create DIR --dest OUT.brres --no-encode` | 0 = ok, also on `ERROR #64` | no (result read back) | real run, P7-T01c |
| wszst | 2.42a r8989 | validate a track or stage dir | `wszst check FILE.szs\|DIR [--brief]` | **see warning below** | yes, text | real run, P0-T04/P2-T05a |
| wszst | 2.42a r8989 | structured analysis | `wszst analyze --json FILE.szs\|DIR` | 0, **also on unsupported input** | yes, JSON | real run, P0-T04/P2-T05b |
| wszst | 2.42a r8989 | list archive contents | `wszst list [--long] FILE.szs` | 0 | yes, text | real run, P0-T04 |
| wszst | 2.42a r8989 | slot proposals | `wszst slots FILE.szs` | 0 | yes, text | real run, P0-T04 |

### wszst check: the exit code is NOT pass/fail (P0-T04)
Verified by real runs; see [SPIKES.md §S1](../dev/SPIKES.md#s1--wiimms-assemble--check-p0-t04).

| Input | Exit | Prints `ERROR #`? |
|---|---|---|
| Valid track, and track with 5 warnings, and empty archive | **2** (`DIFFER`) | no |
| **Corrupt / unrecognised file** | **0** | **yes** (`ERROR #39`) |
| File not on disk | 78 (`CAN'T OPEN FILE`) | yes |

The adapter must parse output and treat `ERROR #` as failure regardless of exit code.
`wszst create` is normal (0 = success); only `check` behaves this way. A successful
check of a completely empty directory or SZS prints **only** `CHECK U8:<dir>` or
`CHECK YAZ0.U8:<file>`, **no summary**, and exits 2. By contrast the conservative fake
prints only that same prefix but exits 0; the adapter rejects such incomplete fake
output rather than reporting the track clean. Empty input with zero Issues is not
proof of track completeness: `analyze --json` is the status source (P2-T05b).

Output severities are prefixed `+ WARNING:`, `- HINT:`, `* INFO:`, and the run ends with
`=> N warnings, M hints and K info for <type>:<path>`. `-B/--brief` drops hints.
**The summary lists only the kinds present** (measured on every track of a retail disc,
P4-T08): `=> 1 warning and 10 hints`, `=> no warnings, 4 hints and 1 info`, `=> 16
warnings`, `=> 7 warnings and 1 hint`, joined by `, ` with ` and ` before the last. Real
tracks also print `+ WARNING/LE-CODE:` (counted as a warning), `- HINT/LE-CODE:` (a hint),
`* SLOT:` (counted as info), `* SUGGESTION:` (**not counted** in the summary) and
`* CHECK BRRES:<file>` sections, plus `! wszst: …` notes that are not findings. With
`--brief` and no warnings the summary line is left out entirely (exit 0), so the build never
uses `--brief`. `tests/realdata/test_build_original_tracks.py` re-checks all of this on the
user's own disc copy.
Missing components are only reported when a KMP is present:
`+ WARNING: Missing file:    ./course_model.brres (or '_d' variant)`.
P2-T05a's `core.tools.wiimm.check(Path, executable=...)` runs the CLI via the core
runner with exit checking disabled, gathers the complete report rather than its bounded
tail, raises `WiimmCheckError` on `ERROR #` (including exit 0) or an unexpected exit,
and maps findings to `Issue(severity, component, code, message, hint, source, file,
wiki)`. It checks the printed summary against parsed finding counts. It accepts
summary-free, no-finding output **only** for the measured prefix at exit 2. The
adapter is not a complete-track validator; it is a typed presentation of Wiimm's
check results. Real fixtures exercise SZS and directory paths on Windows; Linux CI
exercises the conservative fake and recorded parser contract, not native diagnostics.

### KCL reports and minimap patching (P2-T05c2, real Windows runs)
- `wkclt analyze FILE` prints `N / N  vertex normal` then `min:`/`max negative:`/
  `min positive:`/`max:` rows (vertex, normal columns, `%e` floats). Junk exits 36
  (`No KCL or OBJ file`), a missing file 78.
- `wkclt flags FILE` prints a `* CHECK KCL` block on **stderr**, then on stdout one row
  per flag (`0x212c = 0x0c | 0x109 << 5 : W X Y Z Ty : count = pct%`; flag = type |
  variant << 5) and a type table (`T 0x0c : 96 = 32.88% : Wall`). `--brief` drops the
  flag rows. Re-encoding the fixture OBJ with group suffixes `_F0120`/`_F212c` produced
  the retained `variant.kcl`.
- `wszst minimap --auto FILE.brres` prints a left-down/right-up table (`Idx+Id+Flags`,
  `Scale`, `Rotation`, `Translation`, ` Recommend.`); when it patches it prints a second
  table with the new translations and `PATCH MINIMAP BRRES:FILE`, rewriting the file in
  place deterministically (two runs give identical bytes). Already-recommended values:
  one table, no PATCH line, file untouched. **No bones or junk: header only, exit 0,
  file untouched.** Missing file: 78.
- `core.tools.wiimm_kcl`: `kcl_analyze` → `KclAnalysis`, `kcl_flags` → `KclFlags`
  (flag and type tables must agree or `ParseError`), `minimap_auto` → `MinimapPatch(
  patched, before, after, recommended)`; no minimap rows raise `WiimmError` (exit 0), and
  a PATCH line with unchanged file bytes is an error.
- `fake_wiimm_replay` replays these reports only for inputs whose SHA-256 matches a
  retained recorded input (`map_model.brres`, `map_model_patched.brres`,
  `no_bones_model.brres` under `wszst/2.42a/inputs`, `variant.kcl` under `wkclt`) and
  writes the real patched bytes; any other KCL/BRRES is `Unmodelled`.

### wkmpt/wimgt conversions (P2-T05c, real Windows runs)
- `wkmpt encode` **exits 0 on KMP text errors**: an unknown name prints
  `! wkmpt: Variable 'BOGUS' not found [file @line]: …` on stderr (one `!` line, not
  `!! … ERROR #`) and still writes a KMP; an unknown `[SECTION]` is silently ignored.
  It also replaces an existing KMP without `--overwrite`. Non-`#KMP` input exits 36.
- `wimgt encode -x TEX.<FMT>` writes TEX0 whose header (big-endian at 0x1C) is width,
  height (u16), format (u32) and image count (u32). Measured codes: I4 0, I8 1, IA4 2,
  IA8 3, RGB565 4, RGB5A3 5, RGBA32 6, CMPR 14. Without `-x`, an 8-bit RGBA PNG becomes
  RGB5A3. Default mipmaps: 64x64 → 4 images, 48x40 → 3. `--n-mipmaps N` gives N+1
  images (N 0–20; 21 exits 108). `-x TEX.BOGUS` exits 110. The 48x40 PNG stays 48x40.
- TEX0 image data size (P7-T02, measured 2026-12-14 on Windows 2.42a; generated 64x64,
  32x64, 128x32, 100x60 and 20x12 PNGs, the eight formats above, 0 and 2 mipmaps, 80 cases,
  all matched): every image is stored in whole blocks, 8x8 pixels for I4 and CMPR (4 bits per
  pixel), 8x4 for I8 and IA4 (8), 4x4 for IA8, RGB565 and RGB5A3 (16) and RGBA32 (32); each
  mipmap halves both sides, down to 1 px. The data follows the 0x40-byte header (header size
  field = 0x40 + data). Pictures whose sides are not powers of two (100x60, 20x12) are encoded
  at their own size, padded to whole blocks. `core/textures/recommend.encoded_size` is this
  rule; `tests/unit/test_texture_recommend.py` holds the measured sizes.
- `core.tools.wiimm_convert`: `kmp_to_text`, `kmp_from_text`, `img_encode(png, dest,
  format, mipmaps=None)`. Each refuses an existing `dest` itself unless `overwrite=True`,
  raises `WiimmError` on `ERROR #` or a `! tool:` stderr line at any exit, requires that
  `dest` was (re)written, and checks magic (`#KMP`, `RKMD`, `TEX0`); `img_encode` also
  checks the header format and forced image count and returns `Tex0(width, height,
  format, images)`. Palette formats (C4/C8/C14X2) are not exposed: unmeasured.
- The fakes write marked files: `wimgt` a TEX0 header matching the recorded format,
  size and image count; `wkmpt encode` accepts only text its own `decode` wrote, because
  it cannot parse KMP text (real script-error rows are replay-refused).

### wszst machine-readable output (P0-T04)
`check --sections` and `slots --sections` are **rejected** (`ERROR #108`, exit 108).
Only `analyze` is structured: `--json` (one JSON object) or `--sections` (`key = value`).
Useful keys: `valid_track`, `valid`, `lap_count`, `n_ckpt0`, `slot_info`, `used_x_pos`/
`used_y_pos`/`used_z_pos` (range check), `missed_subfiles`, `warn`, and per-component
hashes `sha1_kcl`/`sha1_kmp`/`sha1_course`/`sha1_vrcorn`/`sha1_minimap` (empty string when
that component is absent — the reliable way to detect missing files).
Prefer `analyze --json` over `slots`: `slot_info` carries the same data.

P2-T05b measurements (`windows-ops.json`, `analyze json*` cases): stdout is a blank line
then one JSON object; `duration_usec` varies per run (recorded as `"<usec>"`).
- `valid` is **1 for anything Wiimm could analyse** — including an empty archive or empty
  directory — so it is not a track verdict. The fixture KCL+KMP stage reports
  `valid_track: 0`, `sha1_course: ""`, `missed_subfiles: "2b"`, `warn: "4=no-minimap"`.
- An unsupported file (junk bytes) exits **0** with
  `{"file":…,"file_type":"?","analyze":"","valid":0,"warning":"File format not supported."}`;
  a missing file exits 78 with `ERROR #78` on stderr and a blank stdout line.
- A stage directory analyses like the archive built from it (same `sha1`, type `U8`).

P4-T06 (measured 2026-11-03, synthetic SZS): each required part's `sha1_*` is empty when it
is absent **with or without a KMP** (a KCL-only archive: `sha1_kmp`, `sha1_course`,
`sha1_vrcorn`, `sha1_minimap` all `""`), while `check` then names nothing missing; with
stand-in BRRES for course, skybox and minimap, `valid_track` is 1, `warn` `0=`, and `check`
warns `Missing bones 'posLD' and 'posRU' in minimap MDL.` A KMP alone with
`course_model_d.brres`: `sha1_course` is still `""`, and `check` lists `course.kcl` too.

`core.tools.wiimm.analyze(path)` returns the JSON object and raises `WiimmError` on
`ERROR #`, a nonzero exit, `valid != 1`, or non-object/non-JSON output. Callers judge track
status from `valid_track`, `warn` and empty `sha1_*` hashes, not `valid`.
`core.tools.wiimm.create_szs(stage, dest, compression="best"|"fast"|"none", overwrite=)`
maps compression to *no flag* / `--fast` / `--no-compress` and always passes `--dest`.
Because `create` exits 0 on `ERROR #64` (existing file) and `#82` (missing folder), it
raises on any `ERROR #`, and then also requires that `dest` was (re)written with the
expected `Yaz0`/U8 magic. `auto_add=` takes an `AutoAddLibrary` from
`wiimm_autoadd.autoadd_verify()` (P2-T05d, below) and adds `--auto-add --autoadd-path LIB`;
a library with no found or any invalid file raises `AutoAddUnavailable` before wszst runs. The conservative fake replays analysis only for
the byte-identical recorded stage, the empty directory and unsupported files; it refuses
(exit 121) to analyse any archive, since it cannot compute real archive contents.

### wszst list (P4-T05a, measured 2026-11-03 on Windows 2.42a, synthetic stages)
`wszst list FILE.szs` exits 0 and prints a blank line, a header, a blank line, then one entry
per line in archive order, and a trailing blank line:

```text
> 1 directory + 4 files of YAZ0.U8:n.szs
course.kcl
my file é.bin
posteffect/
posteffect/posteffect.bfg
```

- Singular forms: `1 directory`, `1 file`; folders end in `/` and are counted separately;
  an empty archive is `> 0 directories + 0 files of …` with no entries; `U8:` for
  `--no-compress`. Non-ASCII names survive intact.
- `wszst create` **leaves out every name starting with a dot**, at any depth (`.h`,
  `.dotdir/x`), with no message.
- `core.tools.wiimm.list_files(szs)` runs it in the archive's folder and `parse_list` returns
  the file paths, refusing a report whose counts disagree with its lines (`ParseError`).

### wszst create (P0-T04)
- Builds from a plain directory and **does not validate**: it produced an SZS from a
  KCL+KMP only, and from a completely empty directory. Always follow with `check`.
- Compression on the fixture (payload 16928 B): `--no-compress` 16928 B/0.001 s,
  `--fast` = `--compr=FAST` 10118 B/0.002 s, default = `--compr=BEST` 8486 B/0.007 s,
  `--compr=ULTRA` 8247 B/0.009 s. Re-measure on a real track before setting defaults.
- `-d/--dest` supports `%N` (source name) and `%T` (default extension); `-D/--DEST` also
  creates directories (`--DEST 'out/%N%T'` produced `out/minimal.szs`).
- `--auto-add` is a **silent no-op** without an auto-add library: no warning even with
  `-v`. The app must check for a configured library itself.

### Extra import arguments (P7-T06b2, measured 2026-12-21 on Windows, rszst 5.11.5, ABMatt 1.3.2)
The fixture DAE imported plain and with each argument (`spike.py` in the P7-T06b2 notes):
- rszst `import-brres`: `--scale=2`, `--scale 2` and `-s 2` give the same scaled model;
  `--sca=2` (a prefix), an unknown name, a stray word, `--model-name` or `--max-mip` again
  (CT Studio gives them) and `--scale` twice all stop it (exit -1, clap). `--tint=red` is
  taken without a word and changes the model; `--ai-json` dumps ASSIMP JSON and changes it;
  `--no-tristrip` changes it; the other switches change nothing on this fixture.
- ABMatt `convert <dae> to <brres> [words] -o`: `no-normals` and `no-uvs` change the model,
  `no-colors` and `single-bone` do not here; words are any case (`NO-NORMALS`); `include
  <names>` matching nothing stops it ("No geometries found to encode"), `exclude` of an
  unknown name changes nothing; `patch` changes nothing; an unknown word stops it ("Unknown
  parameter"); `--moonview` before or after renames materials (and sets solid colours).
- Review probe: the accepted arguments all build through the whole pipeline (texture formats,
  material settings, the model check). `include`/`exclude` take part names (`course_water`),
  not material names: `exclude water` changes nothing, `include road` stops ABMatt. rszst's
  number parser refuses `2_0` or a space that Python's `float` takes; `--scale` is refused
  anyway (collision and positions keep Blender's size).
- `core/tools/import_args.py` checks the arguments for the build's tool before any step.

### Capturing outside edits (P7-T07a, measured 2026-12-23 on Windows, rszst 5.11.5, ABMatt 1.3.2)
The fixture DAE imported, then edited and compared (`p7/t07/probe1-4.py` in the notes):
- `brres-to-json`: top level `models`, `textures`, `srts`, `pats`, `clrs`, `chrs`, `viss`;
  each model has `materials`, each material `name`, `id`, `cullMode`, `xlu`, `flag`,
  `samplers`, `chanData`, `tevColors`, `mStages`, `texGens`… An SRT0 is an `srts` entry
  whose `matrices[].target.materialName` names the material it moves.
- `dump-presets` writes `<material name>.rspreset` per material; two dumps of one model are
  byte-identical. `import-brres --preset-path DIR` builds normally with other files in the
  folder (`summary.json`, `.txt`) and reapplies only the presets given; a reapplied cull
  and xlu edit matches the edit field for field, and so does an SRT0 (presets carry it).
- **ABMatt can rewrite every material on save:** on a plain `import-brres` model (no
  texture steps), after `set material cullmode:none` on one material and `xlu:true` on
  another, every material's `chanData` (light channel colours) differs, so every preset
  differs too, and `xlu:true` also set the first sampler's `mMinFilter` lin_mip_lin →
  Linear. On the model CT Studio's build makes, the same edits changed only `cullMode`, and
  `xlu` with `flag` 0 → 2147483648 (`tests/integration/test_capture_real.py` pins this).
  CT Studio's capture leaves a material whose only change is `chanData` out unless it is
  named. BrawlCrate's save is not measured yet (HC1 step 8).

### ABMatt command files (P7-T06b1, measured 2026-12-21 on Windows, ABMatt 1.3.2)
An rszst import of the fixture DAE, then `abmatt -b t.brres -f c.txt -o`:
- All or nothing: `set ... for road` then a line matching nothing exits 1 ("No items found
  in selection! (<line>)") and writes nothing; an unknown command exits -1 (`Failed to
  parse: '<line>' Unknown command '<word>'`) before anything runs, wherever the line is.
- A UTF-8 byte-order mark (Notepad) makes the first line unknown; `#` comment lines, blank
  lines and CRLF line ends work. A file that changes nothing (or is empty) writes nothing,
  exit 0; `info material for road` prints and writes nothing.
- `save` fails ("File already Exists!", exit 1) since `-o` already saves; `for course:road`
  matches nothing (exit 1).
- Lines naming other files (review probe): `save as X` after a `set` writes X anywhere and
  leaves the model unchanged (exit 0); `convert`, `-b other.brres` and `... in file other`
  exit 0 and do nothing; a relative `load` looks in the work folder. CT Studio refuses
  these lines before running ABMatt.
- `run_command_file` (`core/tools/abmatt_commands.py`) drops the byte-order mark and reports
  ABMatt's sentence; `test_abmatt_commands_real.py` covers these on the real tool.

### Extra wszst create arguments (P7-T06a, measured 2026-12-21 on Windows 2.42a)
Synthetic one-file stages; how `wszst create` treats options a project adds:
- A unique start of a long name is taken as the option: `--des x` wrote to `x` like
  `--dest x`; `--ov` acted as `--overwrite`. So only whole names are let through.
- The last `--dest` wins (`--dest a --dest b` wrote only `b`); `--test` writes nothing
  (`WOULD CREATE …`, exit 0); a word that is not an option is one more source folder (exit
  78 `CAN'T OPEN FILE` when it is not one); an unknown option exits 110 (`unknown option --
  frobnicate`), before or after `create`.
- `--name=value` and `--name value` both work; `--quiet`/`-q` drops the `CREATE` line.
- `--align-u8=256` on an uncompressed archive makes it bigger with the same files
  (`test_build_assemble_real.py` uses that to prove the option arrives).

### wszst auto-add (human recording, Wiimms SZS Tools 2.42a)
The library was built from the user's own extracted `Race/Course/` directory. That directory
contained the SZS files plus an `Object/` subdirectory; `wszst autoadd <Race/Course dir>` accepted
that layout and exited 0. Its stdout has no summary:

```text
CURRENT AUTO-ADD PATH: /usr/local/share/szs/auto-add/
ANALYZE YAZ0.U8:<path>
...one ANALYZE line per processed SZS...
```

The measured run emitted 47 `ANALYZE` lines: 32 race tracks, 10 arenas and 5 demo/cutscene files.
The adapter must count/parse those lines rather than look for a nonexistent summary.

`wszst autoadd` with no source is only a path-discovery command:

```text
CURRENT AUTO-ADD PATH: /usr/local/share/szs/auto-add/
SEARCH PATH[0]: <path>
SEARCH PATH[1]: <path>
```

Whitespace before `SEARCH PATH` is not significant. There is no count or `library OK` line, and it
exits 0. Local verification found the same success status and line shape when the current path was
absent, empty, or populated; merely creating the directory can add a duplicate spelling of the same
location to the search-path list. Therefore:

- parse `CURRENT AUTO-ADD PATH` and zero or more indexed search paths, but do not deduce readiness
  from exit 0, path count, duplicate paths or directory existence alone;
- treat auto-add as an optional capability and enable `wszst create --auto-add` only after a separate
  library-content check;
- fixtures never depend on the library; the real create/use test is `realdata` and runs at HC1;
- when a KMP references objects unavailable from both the stage and a configured library, emit a
  warning that names the missing objects. Never allow `wszst`'s silent no-op to become a silent build.

Parser/fake recordings may use synthetic SZS paths but must preserve the real grammar above. The
user's game data and complete filenames remain local and must not be committed.

### wszst auto-add adapter (P2-T05d, measured 2026-10-29 on Windows 2.42a)
Recorded with synthetic inputs only (fixture KCL, a KMP holding one itembox object `0x65`,
a synthetic BRRES named `itembox.brres`); a library built locally from the user's own disc
(`local_fixtures/`, git-ignored) confirmed the real-library counts. Measured:

- `autoadd --dest LIB -vv` is the **only content check**: it compares every library file
  with Wiimm's own list of the originals (496 entries in 2.42a) and prints
  `LIST OF FILES IN LIB` (found, each with a hex-dump checksum line), `LIST OF MISSED FILES`
  and `LIST OF INVALID FILES`, each closed by `  => N of 496 files found|missed|invalid.`;
  an empty section has no count line. Exit 0 whatever the result. A wrong-content file named
  like an original is listed as **found and invalid**. The user's own library: 459 found,
  18 missed (files absent from the PAL disc's `Race/Course`), 0 invalid.
- A missing `--dest` folder: `ERROR #84 [CAN'T CREATE DIRECTORY]`, exit 84.
- `autoadd SRC --DEST LIB` prints `ANALYZE YAZ0.U8:<archive>` per **standard-named**
  track/arena archive and `  ADD <size>, <TYPE>:<file>` per new library file. Other names
  (e.g. `my_track.szs`) are silently skipped: exit 0 with only the `CURRENT` line; the
  `--DEST` folder is not even created. A rerun prints the `ANALYZE` lines and no `ADD`.
  A missing source: `ANALYZE ?:` then `ERROR #78`, exit 78. `--dest` with a missing folder:
  `ERROR #84`, exit 84.
- `create --auto-add --autoadd-path LIB` (`--autoadd-path` is global but accepted after
  `create`) prints `  >> auto-add [<size>] LIB/<file>` per object taken from the library and
  uses even an **invalid** file; with an empty library it builds silently without the
  objects. Hence the guard refuses before running.

`core.tools.wiimm_autoadd`: `autoadd_status(library=None)` parses the current and indexed
search paths (never a readiness signal); `autoadd_create(race_course_dir, dest)` returns the
analysed archives and added files and fails when none was analysed; `autoadd_verify(lib)`
returns `AutoAddLibrary(found, missed, invalid)`, refusing reports whose counts, totals or
sections disagree. The fake (`tests/fakes/fake_wiimm_autoadd.py`) replays only the recorded
synthetic world: an empty library, the synthetic `itembox.brres` library, the synthetic
`Course/beginner_course.szs` and creation of the recorded objects stage; anything else exits
121. `tests/realdata/test_wiimm_autoadd_library.py` (`realdata`) verifies the user's own
library and builds the objects stage with it; it skips when `local_fixtures/auto-add/` is
absent. Naming the KMP objects missing from both stage and library belongs to the build
engine (`PHASE_04_build_engine.md`), which needs the KMP object → file table.

### wkmpt objects and the KMP object table (P4-T05b, measured 2026-11-03 on Windows 2.42a)
Synthetic KMPs only (the committed `objects.kmp` with its itembox row repeated as other ids).

- `wkmpt cat KMP` (exit 0; a missing file is `ERROR #78`) prints the decoded text. Its
  `[GOBJ]` section ends with an object table, one row per object **type**, then the total:

  ```text
  # Object statistics:
  ##count id/hex  name               characteristics
  ##   1    0x7   pocha              no route, found in tracks + arenas
  ##   2   0x65   itembox            no route, solid, found in tracks + arenas + other files
  ##   1  0x3ff
  ## GOBJ total: 4 objects, 3 types
  ```

  An id Wiimm does not know has no name (and `cat`'s check adds `Unknown object with ID
  0x3ff`); no objects gives just `## GOBJ total: 0 objects, 0 types`; one is `1 object, 1 type`.
- `wkmpt objects --long ID...` prints Wiimm's object database: per id a `  <hex id> <name>`
  line, `Info:`, `Files:` with **one file per line** (continuations indented 10 spaces, paths
  as in the auto-add library, e.g. `effect/pocha/rk_pocha.breff`), and `Set#N:` lines. Some
  objects list no files (`dummy`). Keys match loosely: `0xd2` also prints `0xd5`, and an
  unknown id prints nothing (exit 0). `--width 4000` keeps long info on one line.
- `wszst check` also names missing object files (`Missing file: ./itembox.brres`) but
  ignores `--autoadd-path`, so it cannot tell what the library supplies.
- `core.tools.wiimm_objects`: `kmp_objects(kmp)` → `KmpObject(id, name, count)` (refuses a
  table whose rows disagree with the total); `object_files(ids)` → id → files, only the asked
  ids, unknown ids left out.

## KMP text format (P0-T03, verified against wkmpt 2.42a)
Hand-writing KMP text is easy to get wrong; these cost real debugging time:
- Sections are `[KTPT]`, `[ENPT]`, … in **square brackets**. `#SECT# NAME` is not the
  syntax and silently yields empty sections.
- The first line must be exactly `#KMP` (the magic). Directives inside a section start
  with `@`, e.g. `@AUTO-CONNECT`, `@AUTO-NEXT`.
- `[ENPH]`, `[ITPH]`, `[CKPH]` are **informational only** when reading: they are
  regenerated from the point sections. Writing a group table there has no effect.
- Group links come from `@AUTO-CONNECT = AC$PREV | ACF$FIX` (ENPT/ITPT) or an explicit
  `$GROUP G1,  next: G1` line inside the point section (CKPT, which rejects AUTO-CONNECT).
  `M` is **not** a valid link token in source files, despite appearing in decoded output.
- `CKPT` rows take **8** values: `left.x left.y right.x right.y respawn mode prev next`.
  Positions are 2D (game x,z). Mode `0` marks the lap counter; `-1` is a normal point.
  The first checkpoint of a group needs `prev = -1` and the last needs `next = -1`.
- `[CAME]` uses a **four-lines-per-camera** block. Getting it wrong makes wkmpt read each
  line as a separate camera. The fixture ships without a camera on purpose (see below).
- Useful when stuck: compile, then `wkmpt decode … --brief` and copy the syntax the tool
  itself emits. `wkmpt symbols` lists predefined constants. There is no `analyze` command.

## Blender-MKW-Utilities headless export (P0-T03, verified on Blender 5.2.2)
- Registering the add-on from a plain directory works: put its parent on `sys.path`,
  `import addon`, call `register()`. Operator `bpy.ops.kcl.export(filepath=…,
  kclExportScale=100.0)` then runs with no UI context and returns `{'FINISHED'}`.
- It finds `wkclt` through `PATH`, so exporting headlessly only needs
  `.tools/wiimms-szs-tools/bin` prepended to `PATH`.
- Stdout markers are stable and worth parsing in P6:
  `[MKW Utilities] KCL export: N object(s), M triangle(s)`,
  `[MKW Utilities] KCL extent (game units): X=… Y=… Z=…  (scale=100)`,
  `[MKW Utilities] SKIPPED (no valid KCL flag in name): …`.
- It invokes: `wkclt encode <tmp> --dest <out> -o --kcl=MEDIUM
  --kcl-script=<plugin>/lower-walls.txt --const lower=30,degree=45,`.
- `kclExportScale` default is **100** (confirmed in the add-on source), matching the
  project convention.

### Export operators (P0-T05 / S2, add-on v1.12.0, Blender 5.2.2)
All verified headless under `blender -b --factory-startup`; no GUI context needed.
Since add-on `ffa905f` the operators are wrappers around callable functions — prefer
those from automation (see "Callable export API" below).

| Export | Operator | Key arguments |
|---|---|---|
| Collision | `bpy.ops.kcl.export` | `filepath`, `kclExportScale=100.0`, `kclExportUnBeanCorner` (`NONE`/`WEAK`/`LOWER`) |
| Course model | `bpy.ops.export.autodesk_dae` | `filepath`, `daeExportScale=100.0`, `daeExportSelection`, `daeExportCollection`, `daeExportMethod` (`AUTO`/`BUILTIN`), `daeExportCopyTextures` |
| Collision as OBJ | `bpy.ops.export_scene.objkcl` | `filepath`, `use_selection`, `use_materials`, `use_normals`, `use_triangles`, `global_scale` |
| Minimap BRRES | `bpy.ops.export.minimap` | `filepath`, `exportScale=100.0`, `exportSelection`, `exportCollection` |

Preconditions that are easy to misdiagnose:
- `export.minimap` has `poll(): _detect_abmatt()`, so without `abmatt` on `PATH` it
  raises **`poll() failed, context is incorrect`** — a misleading message: the real cause
  is the missing tool, not the context. **Fixed in `ffa905f`:** `poll()` now sets a
  `poll_message_set()` naming ABMatt, and `export_minimap_brres` returns the same reason.
- The minimap export rejects meshes with no material:
  `ABMatt requires every exported mesh to have a material. Missing on: …`.
- `--factory-startup` discards add-on preferences, so tool discovery falls back to
  `PATH`: prepend both `.tools/wiimms-szs-tools/bin` and `.tools/abmatt/bin`.
  `_detect_abmatt()` runs `abmatt` and requires output starting `USAGE: abmatt`.
- `daeExportMethod=AUTO` prefers a bundled **`bin/FbxConverter.exe`** (Windows only) and
  otherwise falls back to the built-in writer, so on Linux AUTO and BUILTIN are
  byte-identical. Do not assume DAE bytes match across operating systems.
- The add-on package directory is `blender-mkw-utilities`, which is not a valid Python
  module name; stage or vendor it under an importable name before `import`.

### Callable export API (add-on `ffa905f`, verified on Blender 4.2.23 + 5.2.2)
Preferred entry points for the bridge. Options are plain dataclasses, not Blender
properties, so no operator instance is needed; `report` takes Blender's
`report(level, message)` signature.

| Function | Options dataclass | Format-specific result keys |
|---|---|---|
| `export_kcl(context, options, report)` | `KclExportOptions` | `extent` (game units, 3-tuple) |
| `export_collada(context, options, report)` | `ColladaExportOptions` | `method` (`builtin`/`fbx_converter`), `textures`, `texture_conflicts` |
| `export_minimap_brres(context, options, report)` | `MinimapExportOptions` | `method` |

Every result — success or failure — carries `ok`, `filepath`, `objects`, `triangles`,
`skipped_objects` and `error`. The functions never raise: exceptions are caught and
returned as `ok: False` with `error` set. `export_scene.objkcl` has **no** extracted
form; call it via `bpy.ops`.

Behaviour worth knowing:
- Counts come from the return value. Do **not** parse the `[MKW Utilities]` stdout lines;
  they remain for humans only.
- KCL encoding now runs `wkclt` as an argv list via `subprocess.run` with a 120 s timeout
  and a checked exit code (it previously used `os.popen` on a quoted string, which broke
  on paths containing quotes or shell metacharacters).
- A failed ABMatt conversion no longer republishes an existing BRRES: the destination is
  restored and the result reports the tool's own error text.
- `exportCollection=True` includes meshes in **child** collections.
- `kclExportSelection=True` counts only mesh objects.

## Bootstrap pins (P0-T02, verified 2026-09-17 by real download + run)
Machine-readable source of truth: `scripts/tool_catalogue.py`. Installed into `.tools/`
by `uv run python scripts/bootstrap_tools.py` (idempotent; second run ≈0.35 s, no network).

| Tool | Version | Linux asset | SHA-256 | Publishes checksums? |
|---|---|---|---|---|
| Wiimms SZS Tools | 2.42a (r8989) | `szs-v2.42a-r8989-x86_64.tar.gz` | `45c07b8e…393ccc` | **No** — ours, pinned 2026-11-30 with an Internet Archive copy as fallback |
| Blender | 5.2.2 LTS | `blender-5.2.2-linux-x64.tar.xz` | `84098912…06a168` | Yes, `blender-5.2.2.sha256` (verified match) |
| Blender (compat) | 4.5.14 LTS | `blender-4.5.14-linux-x64.tar.xz` | `9ba871ff…06da3` | Yes; optional, `--only blender-4.5` |
| ABMatt | 1.3.2 | `abmatt_linux-5.13.0-44-generic_x64-1.3.2.tar.gz` | `7a2b03dd…15fe3` | **No** — ours recorded on first download |

**Windows (P0-T13, verified 2026-09-27 on Windows 11 by a from-scratch bootstrap):**

| Tool | Version | Windows asset | SHA-256 | Notes |
|---|---|---|---|---|
| Wiimms SZS Tools | 2.42a (r8989) | `szs-v2.42a-r8989-cygwin64.zip` | `ac54b828…c9e892` | banner `… v2.42a r8989 cygwin64 …`; `.exe` in `bin/`, bundled Cygwin DLLs; pinned 2026-11-30 with an Internet Archive copy as fallback |
| Blender | 5.2.2 LTS | `blender-5.2.2-windows-x64.zip` | `3849d17a…79b535` | publisher checksum matched |
| Blender (compat) | 4.5.14 LTS | `blender-4.5.14-windows-x64.zip` | `b9533d23…c8b9` | publisher checksum (`blender-4.5.14.sha256`) matched on download 2026-12-08; optional, `--only blender-4.5` (P6-T06) |
| ABMatt | 1.3.2 | `abmatt_windows-10_x64-1.3.2.zip` | `7b4f74dc…54e2` | NSIS `install.exe` inside; expanded with 7-Zip, never run |
| 7-Zip (dev-only helper) | 26.03 | `7zr.exe` + `7z2603-x64.exe` (github.com/ip7z/7zip) | GitHub asset digests | fetched only when a download names an NSIS installer |
| RiiStudio (`rszst` + GUI) | Alpha 5.11.5 | `RiiStudio_Windows.zip` | `79f4f761…8a38` | optional, `--only riistudio` |

From-scratch run of the default set (empty `.tools/`): Wiimms, Blender, ABMatt (+ 7-Zip) in
220 s, exit 0; second run 0 s, exit 0. RiiStudio is a separate `--only riistudio` run (exit 0).
`--only` takes **one** tool per flag (`--only a --only b`).
The machine's own Blender (`C:\Program Files\Blender Foundation\Blender 5.2`) is **5.2.1 LTS**,
not the pinned 5.2.2 — the spikes and tests use `.tools/blender/blender.exe`, never that one.
Python 3.12 via `uv python install 3.12`; `uv` itself via `winget install astral-sh.uv`.

Facts worth knowing (all from real runs, not docs):
- **Both Wiimms and ABMatt put their executables in `bin/`**, not at the archive root.
  Wiimms ships 10 tools (`wszst wkclt wkmpt wimgt wbmgt wstrt wctct wlect wmdlt wpatt`).
- **ABMatt v1.3.2's binary reports `Version 1.3.1`** in its own banner. Trust the release
  tag, not the banner. `abmatt --help` exits **0** (an earlier assumption of non-zero was wrong).
- Wiimms tools use `wszst version`, not `--version`; the banner line is
  `wszst: Wiimms SZS Tool v2.42a r8989 x86_64 - Dirk Clemens - 2024-03-26`.
- szs.wiimm.de publishes **no checksums or signatures** anywhere on the download page, so
  integrity rests on HTTPS plus our recorded hash; a changed upstream file fails the next run.
- The ABMatt Linux build is a PyInstaller bundle named for the **5.13 kernel** it was built
  on (2022). It runs fine on this container's 7.0 kernel.
- Python 3.12 is not in the image; `uv python install 3.12` fetches 3.12.13 in ~4 s.

### Lorenzi's KMP Editor — no Linux build (plan change)
v0.7.7 (2025-01-14) ships only `Lorenzi.s.KMP.Editor.0.7.7.exe` and a macOS arm64 zip.
Checked every release back to v0.7.0: no Linux asset has ever been published. The phase
file assumed a Linux release, so the editor is **not** auto-installed; P0-T10 must test it
under Wine, and the Linux launch contract depends on that. Evidence: GitHub releases API.

## Development gate: import-linter 2.15 (P1-T03)
Not a track adapter. **[verified 2.15, Windows 11 real run]** `lint-imports --version`
reports `import-linter 2.15`. `--help` documents `--no-logo` and `--no-cache`; the latter
makes copied-tree contract tests build a fresh graph rather than reusing one from another
fixture. `lint-imports --no-logo --no-cache` on the P1-T03 skeleton exits 0 with three
contracts kept, zero broken; [recording](../../tests/fakes/recordings/import-linter/2.15/windows-skeleton.txt).
`include_external_packages = True` is **required** for the `PySide6` and `spikes` bans:
real scratch imports break the corresponding forbidden contracts at exit 1. Import-linter
rejects a contract whose named source package does not exist (`Module 'ctstudio.core' does
not exist`), so `core`, `cli` and `gui` need package markers before implementation. The
contract tests generate these forbidden imports on each run and verify the exact violated
module, not merely the exit code. Linux still needs CI (P1-T07) or a Mint run.

## GitHub Actions and local CI tooling (P1-T07)
**[docs verified]** `actions/checkout@v4` checks out submodules with `submodules: true`;
`astral-sh/setup-uv@v7` accepts `version`, `enable-cache`, `cache-dependency-glob`
(https://github.com/astral-sh/setup-uv/blob/v7/README.md); `actions/upload-artifact@v4`
accepts `path` and `if-no-files-found` (https://github.com/actions/upload-artifact/tree/v4).
`GITHUB_STEP_SUMMARY` is a runner-provided per-job summary file; schedule cron runs in UTC
(https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows).
**[verified on Windows 11, pytest 9.1.1]** The quality gate's `-vv -o
faulthandler_timeout=60` preserves case progress and requests per-test thread dumps without
changing its selection or 1200-second step limit. Real blocked-child/pytest probes prove
partial stdout/stderr and actual tracebacks survive `TimeoutExpired`; nested gate contracts
remain green. These diagnostics do not establish the cause or repair of prior suite hangs.
See the [synthetic timeout recording](../../tests/fakes/recordings/pytest/p5-t06-timeout-diagnostics-windows.txt).

**[verified on Windows 11]** uv 0.12.19 exposes `sync --locked`; pytest 9.1.1 writes
`--junitxml` output and exits **0 even when all selected tests skip**. coverage.py 7.16.1
writes XML via `coverage xml -o <path>`. `actionlint` 1.7.12 (official archive checksum
verified) validates both workflows with exit 0. A real `pytest -m network` run selected
RiiStudio's network test but skipped it because Wine was absent; a separate unrelated
collection skip was also in JUnit. The `ci_network.py` reporter makes the selected skip
visible in both log and job summary and exits 1. See the [Windows recording](../../tests/fakes/recordings/github-actions/p1-t07-windows.txt).
Remote execution on ubuntu-latest/windows-latest is tracked in STATUS, not inferred from
local actionlint or the Windows gate.
**[remote verified]** GitHub Actions run
[`36340507201`](https://github.com/Le-Sponk/ct-studio/actions/runs/36340507201)
completed success on both ubuntu-latest and windows-latest at `3438504` (public jobs API).
A throwaway-branch integration probe
[`36341029431`](https://github.com/Le-Sponk/ct-studio/actions/runs/36341029431)
ran both OSes: Windows produced JUnit and the reporter failed on selected skips as designed;
Ubuntu's pytest exited 3 before JUnit creation. The public jobs API exposes step
outcomes but GitHub returned 403 for anonymous log downloads; the exact initial
traceback is unknown. GitHub documents `::warning title=...::{message}` and
`::error title=...::{message}` as
[workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands)
that create job annotations; the network reporter emits escaped exact skip reasons there
as well as in logs and `GITHUB_STEP_SUMMARY` so they can be verified without private logs.
**[remote verified after Qt setup]** Main CI
[`36341555661`](https://github.com/Le-Sponk/ct-studio/actions/runs/36341555661)
completed success on both OSes and uploaded `ci-ubuntu-latest` / `ci-windows-latest`.
The throwaway-branch integration run
[`36341608296`](https://github.com/Le-Sponk/ct-studio/actions/runs/36341608296)
collected network tests and uploaded JUnit on both OSes. Public annotations include
`test_riistudio_reports_the_file_it_opened_only_on_a_tty: wine not installed`, plus
the unrelated `moderngl not installed` collection skip. Both reporter steps correctly
failed rather than turning selected skips green. See the [remote recording](../../tests/fakes/recordings/github-actions/p1-t07-remote.txt).
The temporary trigger branch was removed; the default branch retains only manual and
nightly triggers for integration. Scheduled nightly runs began 2026-10-12 and fail on both
OSes with the same `wine not installed` selected skip, as intended until P2-T08 bootstraps
the prerequisites (e.g. [run 40295066637](https://github.com/Le-Sponk/ct-studio/actions/runs/40295066637)).

## P2-T01 registry metadata and verified version probes
`src/ctstudio/core/tools/registry.py` lists 15 distinct executable identities, not
bootstrap download archives: RiiStudio GUI and `rszst` CLI are separate; Dolphin and
DolphinTool are separate; Wine/winetricks are Linux-only. Windows-only editors are
listed with their `.exe` names under Linux because Wine can launch them, **not**
because a Linux-native build exists. Paths to the executable are not inferred here;
P2-T02 discovery resolves them. `download_page` is guidance to upstream, never an
automatic installer; KMP Cloud points to its [wiki page](https://mkwiiki.org/wiki/KMP_Cloud).
The BrawlCrate [official releases](https://github.com/soopercool101/BrawlCrate/releases)
and Dolphin [official download page](https://dolphin-emu.org/download/) supply their
respective download links. Unknown redistribution licences are explicitly labelled.

**[verified P2-T01, Windows 11, real run]** From `.tools/` with 20 s timeouts:
`wszst/wkclt/wkmpt/wimgt version` each exited 0 and printed its own
`<name>: Wiimms <tool> Tool v2.42a r8989 cygwin64` banner; `blender --version`
exited 0 with `Blender 5.2.2 LTS`; `abmatt --help` exited 0 with
`ANOOB'S BRRES MATERIAL TOOL` and `Version v1.3.2`; `rszst --version`
exited **4294967295** with a parser `0.1.6` line followed by
`RiiStudio CLI Alpha 5.11.5`. The regex selects the RiiStudio application banner,
not its parser version; ABMatt has no version regex because its Linux release tag
1.3.2 prints `Version 1.3.1` (documented above). Version commands not established
for GUI editors, Dolphin, Wine or winetricks are deliberately empty; discovery must
not invoke guessed flags or launch GUIs. `min_version=None` means no established
compatibility floor, **not** that every release is supported. P2-T02b validates more
platform versions before using them in doctor.

## P2-T02a location discovery (no version probing)
`core/tools/discovery.py` checks a configured executable first (invalid settings
raise actionable `ToolNotFound`), then the process's PATH, standard visible OS
locations, Flatpak's exported Blender desktop entry, and `.tools/` **only** when
`include_dev=True`. Windows Program Files Wiimm/SZS and Blender Foundation/*,
Linux `/usr/local/bin`, `/usr/bin`, `~/bin`, `/opt/blender*` and `~/Applications`
are searched without requiring a shell PATH. Only Linux executable files are
accepted (POSIX execute bit); Windows `.exe` suffixes come from ToolSpec. Linux
Windows-only `.exe` editor locations carry `launcher=wine`; no Wine process is
spawned. Flatpak returns `path=<flatpak executable>`, `app_id=org.blender.Blender`,
`launcher=flatpak` rather than inventing a Blender binary. The exported desktop
entry and launcher must both be visible; the entry is not a guarantee that
`flatpak run` can access a track file under sandbox permissions.

**[doc]** [Flatpak conventions](https://docs.flatpak.org/en/latest/conventions.html)
place exported desktop entries in `$HOME/.local/share/flatpak/exports/share/applications`
or `/var/lib/flatpak/exports/share/applications` (with `$XDG_DATA_HOME` override).
[Flatpak usage](https://docs.flatpak.org/en/latest/using-flatpak.html) documents
`flatpak run org.gimp.GIMP`; the
[Flathub Blender listing](https://flathub.org/en/apps/org.blender.Blender)
confirms the `org.blender.Blender` app ID. No Flatpak execution was performed.
The app's own Flatpak/Snap sandbox
may not see host `/usr/local`, `/usr/bin` or `/opt`; discovery skips those roots
when sandboxed, but still checks visible PATH, an explicit setting and `~/bin`.

**[verified P2-T02a, Windows 11, real filesystem check]** With the local `.tools/`
opt-in, `wszst`, `wkclt`, `rszst`, `abmatt` and Lorenzi were found; Blender was
found at a standard location, BrawlCrate was not installed here. No version
commands or editor launches occurred. Fake Windows/Linux trees test both OS
branches; actual Linux filesystem and Flatpak installs remain unverified until
Linux CI and a real-tool checkpoint. Version probes and cache wait for P2-T02b
and P2-T03 (ADR-023).

**[verified P2-T02b, fakes + recorded output; no real tool was run]** The registry
regexes parse the recorded `rszst --version` output on Windows and Linux (`5.11.5`,
`tests/fakes/recordings/rszst/5.11.5/`) and the Wiimm and Blender banners above.
The prober ignores the exit status because `rszst` prints its banner and exits -1.
`wkclt`'s pattern rejects a `wszst` banner, so one tool cannot claim another's
version. Probes run real child processes (fake executables with their own path,
size and mtime) through the P2-T03 runner. A real-tool version check on this
machine is deferred to the P2-T06 doctor checkpoint.

## Getting `rszst` (P2-T06b)
RiiStudio is never bundled (ADR-004). Routes, in the order `doctor` and the Tools page offer
them:
1. **Existing** — an `rszst` on PATH, in a standard folder or set in settings. Doctor JSON
   `"route": "existing"`. Instant.
2. **Windows download** — `ctstudio setup rszst` fetches the pinned official
   `RiiStudio_Windows.zip` (Alpha 5.11.5, 43,609,164 bytes, SHA-256 `79f4f761…8a38`) into
   `<user data>/tools/riistudio-5.11.5/`. Size and checksum are checked while streaming; a
   member name that is absolute, has a drive or contains `..` rejects the archive; then
   `rszst --version` must print `RiiStudio CLI Alpha 5.11.5`. `"route": "download"`.
3. **Linux source build** — the same command runs the S3a recipe (RiiStudio `09e5754`,
   Corrosion v0.4.10 `9943de7`, clang, `-include memory`, `-lstdc++exp`) into the same
   folder as six logged, cancellable steps (`build.log`), after a preflight of programs,
   development headers and 4 GB of disk that prints the `apt` command. About 1 hour.
   `"route": "build"`.
4. **Wine + `rszst.exe`** (Linux; `ctstudio setup rszst --wine`, P2-T06d/e; about 1 min) —
   measured equivalent (P2-T06c, 48/49). `rszst_wine.install_wine` makes CT Studio's own
   win64 prefix in `<user data>/tools/riistudio-5.11.5-wine/prefix` (`WINEARCH=win64 wine
   wineboot -u`, then `wineserver -w`; a 32-bit prefix is refused), downloads the same
   checked zip into `rszst/` with the banner read as `wine rszst.exe --version`, and writes
   `setup.json` route `wine` last. Every Wine run uses `WINEPREFIX=<that prefix>`,
   `WINEDEBUG=-all` and `WINEDLLOVERRIDES=mscoree,mshtml=` (no Mono/Gecko prompts).
   Discovery returns it with launcher `wine` after the native managed folder (a native build
   wins); doctor shows `"route": "wine"`, version 5.11.5 without a probe, or needs Wine with
   an install-or-build fix when `wine` is gone. The rszst adapter runs such a copy as
   `wine rszst.exe …` in that prefix; staging under ASCII names covers the shared Windows
   path bugs.
   `--wine --dry-run` prints the plan and the Wine commands; without Wine it exits 1 with
   `sudo apt install -y wine`; on Windows `--wine` is refused. The plain Linux build text
   and doctor's Linux "missing" fix name both routes. Opt-in real check:
   `CTSTUDIO_RSZST_WINE=1 uv run pytest -m network tests/integration/test_rszst_setup_real.py`
   (installs into a `données é` folder, checks doctor `route: "wine"`, and runs import,
   BRRES↔JSON and presets through Wine).
5. **Degrade** — without rszst, doctor says models import through ABMatt (slower; no
   material preset capture or BRRES JSON round-trip).

A managed copy counts only once `setup.json` (written last) names an executable inside the
folder, so an interrupted download or build is never discovered. Discovery order: setting,
PATH, standard folders, Flatpak (Blender), **managed**, `.tools/` (developer opt-in; only
in a source checkout with `pyproject.toml` beside `src/`, never in an installed CT Studio).
`--dry-run` prints the plan and the exact commands without changing anything.

**[verified P2-T06b, Windows 11]** the real download route
(`tests/integration/test_rszst_setup_real.py`, network-marked) passed into a `données é`
folder in 6.7 s and doctor reported `found 5.11.5 route=download`.

**[verified P2-T06c, Mint 22.3, 24 CPUs]** the Linux build route: `ctstudio setup rszst`
built 5.11.5 natively (banner `RiiStudio CLI Alpha 5.11.5 (Built … Ubuntu Clang 19.1.1
(1ubuntu1~24.04.2))` — note the nested brackets), doctor reported `found 5.11.5 (built from
source by CT Studio)` and `test_linux_source_build_route` passed. Replaying the 49 recorded
Windows cases (`spikes/p2t06c_rszst_probe.py`; the program name `rszst.exe`→`rszst` and the
build stamp normalised): **native 46/49 equal**, all in 0.5 s; the 3 others are the
`native_only` cases — the Linux build imports from an absolute path and from non-ASCII
relative source/preset paths, where Windows `rszst.exe` fails with `FileNotExist`.
**Wine + `rszst.exe` (wine-9.0, fresh win64 prefix, `WINEDEBUG=-all`, Mono/Gecko off):
48/49 equal**; the only difference is `Error: File <work>/course.dae` vs `<work>\course.dae`
in the absolute-path case, i.e. Wine reproduces the Windows path bugs. Download 8.9 s, prefix
8.6 s, first banner 0.2 s, all cases 12 s. The unpacked `rszst.exe` cannot run directly on
Linux, so its banner check must go through Wine.

Linux toolchain (P2-T06c, checked against the Ubuntu 24.04 archive, 2026-10-30): noble's
default `cargo` is 1.75, which cannot read the pinned `Cargo.lock` (lock format 4 needs Cargo
1.78+); the versioned `rustc-1.91`/`cargo-1.91` packages install into `/usr/lib/rust-1.91/bin`
without touching `/usr/bin`. Preflight therefore picks the newest `/usr/lib/rust-X.Y/bin` with
both `rustc` and `cargo` at 1.78 or newer, else `rustc`+`cargo` on PATH (version not checked,
said so), and passes it to CMake as `-DRust_COMPILER`/`-DRust_CARGO` with that folder first
on the build's PATH. `clang-19`/`clang++-19` (S3a's compiler) are preferred over plain
`clang`. noble's GCC is 13; `libstdc++-14-dev` supplies GCC 14's `libstdc++exp`, which the
link needs. The `apt` line installs exactly these.
**[measured P2-T06c, Mint 22.3]** Ubuntu's `cargo-1.83`…`1.89` cannot open git dependencies
("invalid version 0 on git_proxy_options"; Launchpad bug 2139436, Won't Fix; fixed in
`cargo-1.91`). `CARGO_NET_GIT_FETCH_WITH_CLI=true` does not help: the fetch succeeds but the
checkout still goes through libgit2. RiiStudio has two git dependencies (`wbz-to-szs-rs`,
`zip-extract`), so the preflight skips versioned Rust 1.83–1.90 (and says so) and the `apt`
line installs `rustc-1.91`/`cargo-1.91` (noble-updates universe, `/usr/lib/rust-1.91/bin`).

## `ctstudio doctor` (P2-T06)
`core/tools/doctor.diagnose()` discovers every registry tool the way the adapters do
(`include_dev=True`, so `.tools/` copies count and are labelled "developer copy"), probes
versions only for directly launched tools through `versions.probe_versions` (cache;
`--recheck` forces), and never starts a GUI, Wine or Flatpak process. Statuses: found,
missing (fix = official download page), too old (probed version below `min_version`; no
registry floor is set yet, so this cannot happen with the shipped table), not working
(probe failed or timed out), needs Wine (Linux Windows-editor without `wine`), sandboxed
(Flatpak-only Blender, refused by the adapters), not needed (no executable for this OS).
Linux Wine editors carry the measured prefix recipe as a note. Only `wszst` is required:
`ctstudio doctor` exits 1 when it is not "found", otherwise 0; `--json` prints the same data
(format 1). Unrecognised version output is "found" with a note, not a failure.

**Paths set in CT Studio (P2-T07a).** `core/project/settings.py` keeps the user's machine
settings in `settings.json` under `platformdirs.user_config_dir("ctstudio")` (format 1;
`tools` maps a registry id to a path). No file = nothing set; loading never writes; a
damaged, unreadable or newer-format file raises `SettingsError` (a `ProjectError` naming the
file, "Next: fix or delete it") and is left untouched; keys this version does not know (and
tool ids from a newer version) survive a save; every save goes through
`fsutil.replace_with_backup`. `diagnose(configured=…)` passes each set path to discovery, so
it wins over PATH and the usual folders (`source: "setting"`, probed like any direct tool;
a set `.exe` editor on Linux runs through Wine); a set path that is not a program is
`missing` with the path and "Choose another, or clear it…" — no silent fallback, because
the chosen program is what the adapters would run. `ctstudio doctor` reads the file; a
damaged one prints a warning on stderr and the check runs without the set paths. A build
(GUI or `ctstudio build`) with a damaged file warns that tool paths and the number of build
steps at once (`build_jobs`, P5-T08c) are ignored, and runs with neither.

**Custom-tool records (P5-T07c1, pure settings only).** The same machine file accepts
`custom_tools: {id: {name, exe, args_template, ...}}`; ids are exact lowercase slugs.
`UserSettings.custom_tools()` returns copied `CustomTool` values and `with_custom_tool(id,
tool)` copies an update/removal (`None`). Token lists keep spaces, Unicode and empty argv
elements; only literal `{file}`, `{dir}`, `{project}` substitutions and escaped braces are
allowed by the existing CustomTool model. Its empty-spec spellings (`{file:}`, `{dir:}`,
`{project:}`) are identical plain substitutions, retained unchanged; nonempty specs,
conversions and indexed/attribute fields are refused. Damaged recognized records, NUL or
invalid Unicode refuse load/save before replacement or backup; unknown record fields/settings survive.
Executable text may be relative or nonexistent metadata: saving it does not discover or run
it. Custom choices, fresh executable/Wine checks and dispatch remain c3; configuration UI
remains T07f. This adds no verified third-party flag or editor-loading claim.

**Wine-prefix records (P5-T07c2, pure settings only).** The machine file accepts
`wine_prefixes: {editor_id: {prefix: text, ...future fields}}`; exact lowercase slug IDs can
name built-in/custom/future editors without looking them up. `UserSettings.wine_prefixes()`
returns copied Path metadata, and `with_wine_prefix(id, path_or_none)` copies an update/reset.
Independent choices, unknown record fields, other settings and byte-exact backups survive.
Recognized malformed tables/records/IDs or blank/NUL/unencodable prefix text refuse load,
projection/update and save before replacement/backups. Relative/missing prefixes are allowed
metadata: no filesystem work, prefix inspection or Wine invocation occurs in these APIs.
Saving a prefix does not select Wine, change native defaults, prove prefix compatibility,
launch an editor or add GUI controls. Dispatch still owns fresh prefix/executable/architecture
checks via the existing adapters; no new third-party flag or platform capability is claimed.

**Tools page (P2-T07b).** Settings → Tools… in the main window shows the same report as
`ctstudio doctor`, in the same words, with a coloured status per tool (green ready or not
needed; amber optional and not ready; red required and not ready). Browse… sets a tool's
path in `settings.json` and checks again; Clear removes it; Re-check runs the version probes
again; Download page ("Open download page" before P5-T08d) opens the official page
from the registry. Checks run in a
background thread, so the window never freezes. A damaged `settings.json` is shown in a
banner and the page will not change it until it is fixed or deleted.

**[verified P2-T06, Windows 11, real `.tools/`]** `uv run ctstudio doctor --recheck` exit 0:
Wiimm `wszst`/`wkclt`/`wkmpt`/`wimgt` 2.42a, `rszst` 5.11.5, Blender 5.2.2 (real probes);
ABMatt, RiiStudio, Lorenzi and KMP Cloud found without a version (no verified version
command); BrawlCrate (installed on the Desktop, not a searched location), Dolphin and
DolphinTool missing; Wine and winetricks "not needed". The RiiStudio GUI is now also
discovered in the bootstrapped `.tools/riistudio/` folder next to `rszst`. On Linux the
Integration workflow (P2-T08a) bootstraps the real tools and runs `test_doctor_real.py`;
since P2-GATE doctor also finds CI's Wine copy of the official `rszst.exe`
(`.tools/riistudio-wine/bin/rszst`, `scripts/wine_rszst.py`) and checks its 5.11.5 version.

## Slot catalogue source: `wstrt tracks/arenas --long` (P3-T06, verified 2026-11-02 on 2.42a)

`wszst tracks` prints only internal file names. `wstrt` (same Wiimm bundle, "StaticR Tool")
prints the standard order with Wiimm's built-in English names, so CT Studio never reads the
game's own message files:

```text
$ wstrt tracks --long
      new  std  file name            sound standard      fast sound  track track
 idx slot slot  of track             slot  sound file name   f.name  abbr. name
  8.  1.1  1.1  beginner_course      0x7d  n_Circuit32_n         _f  LC    Luigi Circuit
 ...
 29.  7.3  7.3  old_donkey_64        0xa1  r_64_Jungle32_n       _f  nDKJP N64 DK's Jungle Parkway
$ wstrt arenas --long
  1.  1.1  1.1  block_battle       0xb7  n_block_n       _F  aBP   Block Plaza
```

- `std slot` is `cup.position` (8 cups x 4 tracks; 2 arena groups x 5). With no input file,
  `new slot` equals `std slot`.
- Long abbreviations fill their column, leaving one space before the name (`nDKJP N64 ...`).
- `--de` switches to German names; the default is English.
- Neither table names the cups. The cup names in `scripts/make_slot_catalogue.py` were checked
  against https://wiki.tockdom.com/wiki/MKW (Track Listing / Arena Listing).
- Recording: `tests/fakes/recordings/wstrt/2.42a/windows-catalogue.json`. Regenerate with
  `uv run python scripts/make_slot_catalogue.py --record`; `--check` fails when
  `src/ctstudio/core/project/slots.json` is out of date.
