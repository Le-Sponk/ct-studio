# STATUS

> The agent updates this file at the end of every session. The human reads it to see progress
> and to answer "Needs human" items. Keep entries short; link to files/commits for detail.

**Current phase:** 7 — Course model (P7 gate passed, tag `phase-07-done`; HC1 steps 7-10 and
HC2 pending, owner); Phase 6's P6-T07 is the agent's next task
**Next task:** P7-HC2 and P5-HC1 steps 7-10 (owner); agent: P6-T07 (live link, design B,
approved 2026-12-23)
**Name:** CT Studio · package/CLI `ctstudio` · project data `.ctstudio/` (ADR-015)
**Last green commit:** `f97cac8` (Check, Windows + Ubuntu; Integration at `790c664`)

## In progress
- P5-HC1 — Human checkpoint 1 (owner, on the Mint host): see "Needs human — BLOCKING".
  Done so far: steps 1-6 (launch, tools, project, files, test build, the track loads in
  Dolphin after the object repair) and Lorenzi's KMP Editor on Linux (native build). Open:
  steps 7 (auto-add real-data check), 8 (Open in… edit and save, Settings → Editors), 9
  (editor behaviour questions) and 10 (end-to-end pictures).
- HC1 step 6 follow-up (owner): copy the original track's `brasd/`, `effect/` and object
  `.brres` files into `files/objects/` (or set up auto-add), rebuild, and retry the cannon.
  Later (agent): `--pt-dir` so the archive keeps the original's `./` folder (cosmetic;
  `wszst diff` lists every file as different without it).
- P7-HC2 — Human checkpoint 2 (owner): see "Needs human — BLOCKING".
- P6-T07 — Blender live link, design B (agent, next).

## Done (newest first)
- 2026-12-24 P7-GATE Phase 7 review (fixes `2fca379`, `790c664`, `f97cac8`; tag
  `phase-07-done`; docs/reviews/PHASE_07_REVIEW.md). Fresh reviewer: PASS, no Must fix,
  seven Should fix, all resolved: Allow and build no longer crashes when the trust file's
  folder cannot be made; the build records which model tool made the course model, so Keep
  & capture, the Materials window, the banner and the Open in… note refuse an ABMatt-made
  model with the real reason (a "default" setting can fall back to ABMatt); the user guide
  covers Course materials… (guard test per Project menu item); ARCHITECTURE §3 lists every
  module (guard test by package path); pictures of the hook question, kept materials and the
  Keep banner; cut-out is no longer recommended while it is built solid (new task P8-T09,
  HC2 step 2); closing Course textures… / Course materials… or the main window with unsaved
  choices, also one still open in a cell, asks first. Three verification reviews (the
  first two found gaps, fixed; the third passed). Consider items logged to P13-T04. 29 planted faults,
  all caught; local gate 7,641 passed / 12 skipped; Check and Integration CI green.
- 2026-12-23 P7-T05e2 Build-run decisions (`0d8e95d`; closes P7-T05, and P7-T04 whose rules
  P7-T05 applies). Owner answers (both as recommended): saving the `.blend` with "Export
  when the .blend is saved" runs the Blender export only (unchanged, now in the guide); an
  export alone (Export now or a save) keeps the last build's log and the cards' build
  results, so a save after a failed build no longer hides the failure. The first export
  after a build adds a line saying so (none when no build is shown: review 1); a build or
  showing the project again clears both. Not changed: the bar shows the export's result;
  the build logs kept on disk count exports. Deferred to P13-T04: the bar could say the
  cards still show the last build; the kept line's `[blender_export]` label. Review APPROVE
  (real window and save timer). 11 mutants caught. Gate 7,615 / 12. CI: Check Windows
  7,610/17 (job 158675883881), Ubuntu 7,605/22 (job 158675884459); Integration not run
  (window code only; last at `e2d37b4`, Windows + Ubuntu).
- 2026-12-23 P7-T09 Skybox from its Blender collection (`e2d37b4`). A skybox in auto mode is
  built like the course model: its collection's export becomes `vrcorn_model.brres` with a
  model named `vrcorn`, by the course model's tool, with the skybox's own texture and
  material choices (`[components.skybox.textures]` / `.materials`, set in ctstudio.toml;
  the Textures and Materials windows stay course-model-only, agent, owner may overrule).
  With no skybox collection chosen the card says so and the build stops with a plain
  message. P7-HC2 gains a Dolphin look at a Blender skybox (seen from inside; lighting and
  fog). Deferred to P13-T04: an error card's visible line shows "not made yet" before the
  cause (all parts), and the reason could name Project → Blender collections…. Reviews 1
  and 2 APPROVE (real tools: `wszst analyze` sees the vrcorn, `wszst check` says nothing
  about it). 21 mutants caught. Gate 7,607 / 12; integration 220 / 25 locally. CI: Check
  Windows 7,602/17 (job 158538695518), Ubuntu 7,597/22 (job 158538694562); Integration
  Windows 218/21 (job 158538693727), Ubuntu 222/17 (job 158538694262).
- 2026-12-23 P7-T08 Open in… for the course model, incl. Wine (`8f891f3`). The course model
  already opened in BrawlCrate or RiiStudio (through Wine on Linux); now the Open in… window
  and the "started" message say what happens next, and after a saved edit the Course model
  card offers "Keep material edits…" beside Lock as manual and Discard…, which opens Project
  → Course materials… with Keep & capture. Not offered when the project file names ABMatt
  (it cannot put material edits back); the note then says Lock as manual or Discard (agent,
  owner may overrule). HC2 step 5 tries it by hand. Deferred to P13-T04: the Materials
  window's reason when the Blender export is missing, two outside-edit visual tests that
  time out in an isolated setup, a code-level guard against Keep under ABMatt, and a hand
  edit of ctstudio.toml needing a reopen. Reviews 1 and 2 APPROVE (real window, real
  tool-built model). 33 mutants caught. Gate 7,595 / 12; integration 219 / 25 locally. CI:
  Check Windows 7,590/17 (job 158465764453), Ubuntu 7,585/22 (job 158465763980);
  Integration Windows 217/21 (job 158481922462), Ubuntu 221/17 (job 158481921990).
- 2026-12-23 P7-T07c2 Keep & capture in the Materials window (`b1aeaa7`); with it P7-T07c
  and P7-T07 (capture & reapply) are complete. After an Open in… edit of the built course
  model, "Keep & capture" keeps the edit's material changes, says in a few lines what it
  kept, left out and could not use (CAPTURED.txt has the full list) and reloads, so the
  kept materials show as kept. Off without an edit, with unsaved choices, while busy and
  for ABMatt-only projects; an unreadable settings file is said. Lighting-only materials
  are kept with `ctstudio capture --material NAME` only (agent, owner may overrule).
  Deferred to P13-T04: an edit saved while the window is open needs a reopen. Review 1 and
  2 NEEDS_REVISION (a long summary cut off), review 3 APPROVE (real tools, screenshots). 50
  mutants caught. Gate 7,581 / 12; integration 219 / 25 locally. CI: Check Windows
  7,576/17 (job 158351213889), Ubuntu 7,571/22 (job 158351213528); Integration Windows
  217/21 (job 158351214317), Ubuntu 221/17 (job 158351213829).
- 2026-12-23 P7-T07c1 The Materials window shows kept edits and forgets them (`12c0767`).
  Kept BrawlCrate edits show as kept, read-only rows (matched by name, or by id under
  ABMatt); "Forget kept edits" drops them for the selected materials on the window's worker,
  says what it did and reloads with the selection kept; kept edits no material has now are
  listed with "Forget those". Off with unsaved choices (agent, owner may overrule), no
  confirmation (the kept file is a backup; agent). Build notes name the window. Review 1
  NEEDS_REVISION (stray "Forget those" without a table), fixed; review 2 APPROVE. 35
  mutants caught. Gate 7,567 / 12; integration 219 / 25 locally. Alt+F / Alt+T not
  pressable offscreen: check at HC1. CI: Check Windows 7,562/17 (job 158279549000), Ubuntu
  7,557/22 (job 158279549645); Integration Windows 217/21 (job 158279549193), Ubuntu 221/17
  (job 158279549580).
- 2026-12-23 P7-T07b Forgetting captured edits per material, core and CLI (`ae52ff8`).
  `ctstudio forget --material NAME` moves a material's kept edit aside as a backup and takes
  it off the list, so the material rules apply to it again from the next build. Names are
  checked first (nothing changes on a refusal); a held file says what was forgotten and
  forgetting again repairs the list; a stale record never moves another file. The build's
  "kept your BrawlCrate edits" note now names the user's settings it skipped and the
  command (agent: the command until P7-T07c's button, owner may overrule). Review 1
  NEEDS_REVISION (held CAPTURED.txt retry), fixed; review 2 APPROVE. 40 mutants caught.
  Gate 7,549 / 12; integration 219 / 25 locally, incl. captured edits winning over opposite
  rules until forgotten. CI: Check Windows 7,544/17 (job 158218408626), Ubuntu 7,539/22
  (job 158218409227); Integration Windows 217/21 (job 158218409088), Ubuntu 221/17 (job
  158218408495).
- 2026-12-23 P7-T07a Capturing edits, core and CLI (`c8b760e`). `ctstudio capture` compares
  the course model edited in BrawlCrate/RiiStudio with the copy each build now keeps in
  `.ctstudio/built/`, keeps the changed materials' presets in
  `overrides/captured/course_model/` with `CAPTURED.txt` (each change in words), and every
  later build reapplies them. A material changed only in its lighting colours is left out
  unless named (agent, owner may overrule); a name in two models or names differing only in
  capital letters are refused plainly; a failure partway says what was kept and the record
  stays true; an unchanged re-capture rewrites nothing. Reviews 1-2 NEEDS_REVISION, all
  fixed; review 3 APPROVE (optional point: TD-027). 52 mutants caught. Gate 7,514 / 12;
  integration 218 / 25 locally. CI: Check Windows 7,509/17 (job 158156360715), Ubuntu
  7,504/22 (job 158156360314); Integration Windows 216/21 (job 158156360044), Ubuntu
  220/17 (job 158156359707).
- 2026-12-23 P7-T06c2 Allowing hooks on the Build page (`01732ce`); P7-T06 complete. A build
  stopped by scripts not yet allowed shows each script (what for, where, its text) and asks
  once: "Allow and build" remembers exactly the text shown; "Don't build" is the default
  (Enter and Escape too) and says so without "Build failed". A long script says it is cut;
  hidden and direction characters in texts and file names are written out (a name cannot
  pose as another); a script that keeps changing stops after one retry; a save failure is
  shown; a page switched meanwhile does not start the old build; the question scrolls at
  large fonts. Reviews 1-2 NEEDS_REVISION, all fixed; review 3 APPROVE (optional point:
  TD-026). 30 mutants caught. Gate 7,470 / 12; integration 217 / 25 locally. CI: Check
  Windows 7,465/17 (job 157831809083), Ubuntu 7,460/22 (job 157831809781); Integration
  Windows 215/21 (job 157831811921), Ubuntu 219/17 (job 157831811338); runs 51111229072,
  51111229376.
- 2026-12-22 P7-T06c1 Build hooks (`a10db49`, Linux test fix `1664f18`): `[hooks]
  post_stage` runs once every part is staged, before packing; `post_build` once the track is
  made and checked; full builds only, every build, in the project folder with TS_PROJECT,
  TS_STAGE, TS_PROFILE (and TS_OUTPUT). Owner 2026-12-21: they run only once allowed (kind,
  path and contents, kept in the user's `hook_trust.json`), asked again when a script
  changes; a failing script stops the build with its output. `ctstudio build --allow-hooks`
  allows them; the Build page's question is P7-T06c2. The script is read again just before
  it starts; scripts in `.ctstudio`/`build` and `.bat` paths cmd would split are refused;
  Python, sh and PowerShell come only from PATH folders outside the project; files a hook
  changes are made again next build without a backup. Reviews 1-3 NEEDS_REVISION (a script
  swapped after the check, cmd path splitting, backups, a project `py.bat`, `@` in paths),
  all fixed; review 4 APPROVE. 44 mutants caught. Gate 7,454 / 12; integration 217 / 25
  locally. CI: `a10db49` Integration run 51063679199 Windows + Ubuntu green, Check Ubuntu
  failed two PATH-search tests (fake files not executable on Linux; test-only), fixed in
  `1664f18`: Check Ubuntu 7,444/22 (job 157673967130), Windows 7,449/17 (job 157673967769).
- 2026-12-21 P7-T06b2 Extra import arguments (`8df646e`): `extra_import_args` go to the
  import of the model tool the build uses (RiiStudio CLI after CT Studio's own options;
  ABMatt convert words before `-o`), checked against that tool when the build is planned,
  so a problem stops it before any step; with `backend = "default"` the message says why
  that tool was chosen. Measured on rszst 5.11.5 / ABMatt 1.3.2 (TOOLS.md). Refused with
  the reason: model name, mipmaps, captured edits, `--scale`/`--brawlbox-scale` (collision
  keeps Blender's size), `--merge-mats`/`--moonview`, `patch`, `--ai-json`, `--help`, twice,
  control characters; a wrong `--tint` is caught. ABMatt include/exclude take part names;
  a failed convert with them says so. In the step's cache key (absent when none). Tool
  exits show -1. Review 1 NEEDS_REVISION (scale, part names), fixed; review 2 APPROVE,
  optional hint applied. 32 mutants caught. Gate 7,396 / 11. CI run 50744641282: Check
  Windows 7,391/16 (job 156587535863), Ubuntu 7,392/15 (job 156587535338); Integration run
  50744641380 Windows + Ubuntu green.
- 2026-12-21 P7-T06b1 The ABMatt command file (`4f86b61`): the file `post_import_commands`
  names, else `overrides/course_model.abmatt` when present, runs with ABMatt after CT
  Studio's material settings on both backends (its lines win); measured on ABMatt 1.3.2:
  all or nothing, ABMatt's own sentence about the failing line is reported and the model
  left unchanged, a UTF-8 byte-order mark is dropped, a no-op file writes nothing. Lines
  working with another file (`save`, `convert`, `load`, `-b`, `... in file ...`) are refused
  before ABMatt runs; without ABMatt the build stops; a named file missing, a folder or not
  UTF-8 stops the step; the file is a step input (editing it rebuilds). Review 1
  NEEDS_REVISION (`save as` lost the user's lines), fixed; review 2 APPROVE, optional
  points applied. Dashboard awareness deferred as TD-025. 28 mutants caught. Gate 7,356 /
  11. CI run 50730653668: Check Windows 7,351/16 (job 156543521195), Ubuntu 7,352/15 (job
  156543521637); Integration run 50730653673 Windows + Ubuntu green.
- 2026-12-21 P7-T06a Extra wszst arguments (`0413490`, CI fixes `e0e75fa`, `41f45d9`):
  `[build] extra_wszst_args` go to `wszst create` before CT Studio's own options, checked
  first (whole long names of the 2.42a options from Wiimm's recorded index, values after
  `=`; where-the-file-goes, compression, archive type, auto-add, `--test`, `--zero`, the
  wszst cache and information-only options refused naming the setting; control characters
  refused); a problem stops the build before any step runs; in the assemble cache key
  (absent when none); listed in the build log; Settings → Advanced shows the first problem;
  PROJECT_FILE.md explains them (full paths for files). Measured: prefixes are accepted,
  the last `--dest` wins, `--test` writes nothing. Review NEEDS_REVISION (missing `--esc`,
  `--number`, `--zero`, cache options; file-path docs), fixed with the optional points.
  Ubuntu failed twice on the 800x600 large-font Advanced picture (DejaVu Sans needs more
  room: 611 px of 600), reproduced locally with DejaVu and fixed (536 px). 20 mutants
  caught. Gate 7,333 / 11. CI run 50720107253: Check Windows 7,328/16 (job 156510121542),
  Ubuntu 7,329/15 (job 156510121284); Integration run 50720107224 Windows + Ubuntu green.
- 2026-12-21 P7-T05e1 The Materials window reads the built model (`6502a08`): read-only
  Filter ("Smooth, blended mipmaps", "Smooth; blocky up close") and LOD bias columns from the
  course model CT Studio last built ("Varies" with each picture in the tooltip; "After a
  build" before one or when changed outside CT Studio; "Not in the build"); a setting saved
  since keeps them (no setting changes a filter); only the "course" model is read; Blender
  name or DAE id, whichever names more. Textures tiling stays from export and overrides
  (Plan changes). brres_build moved to tests/fakes; the dark test palette greys disabled
  text. Review NEEDS_REVISION (a saved setting hid the values), fixed with the optional
  points. 16 mutants caught. Gate 7,293 / 11. CI run 50694079428: Check Windows 7,288/16
  (job 156427732230), Ubuntu 7,289/15 (job 156427731922); Integration run 50694079424
  Windows + Ubuntu green.
- 2026-12-21 P7-T05d1 Measure `rszst optimize`; the backends' optimise operation
  (`89784f7`): measured and recorded in TOOLS.md (keeps materials, textures and captured
  edits, rszst reads the result; no facepoints gained on models rszst made, the fixture or
  grids of 7,200 and 28,800 triangles; time about the square of the size; overwrites its
  input without an output name; mangles a non-ASCII one; cannot read an ABMatt conversion).
  `riistudio.optimize` (staged ASCII names), `RszstBackend.optimize` in place,
  `AbmattBackend.optimize` unsupported. d2 (release builds run it) moved to Phase 13 (Plan
  changes). Review NEEDS_REVISION (the "larger models shrink" claim was false), fixed. 9
  mutants caught. Gate 7,282 / 11. CI run 50685757662: Check Windows 7,277/16 (job
  156401345865), Ubuntu 7,278/15 (job 156401345685); Integration run 50685757690 Windows +
  Ubuntu green.
- 2026-12-21 P7-T05c Course model card shows the last build (`9521d8b`): under its summary,
  "4 materials, 6 textures, 3,456 points, 1.2 MiB" read by CT Studio's own reader on the
  status thread (never the window's), only for a model CT Studio made with the current
  settings and not changed since; up to four notes from when the step last ran (all in
  the tooltip). Also: a skipped step whose part was recorded with other settings is
  recorded again (no false "changed since made"); "Forget" keeps the notes until the step
  runs. Reading during a build's replace deferred to Phase 13. Reviews: NEEDS_REVISION
  (manual file shown in auto) then APPROVE. 32 mutants caught. Gate 7,273 / 11. CI run
  50678031273: Check Windows 7,268/16 (job 156377021103), Ubuntu 7,269/15 (job
  156377020824); Integration run 50678031357 Windows + Ubuntu green.
- 2026-12-21 P7-T05b3 Real-tool course model builds (`65dcc3b`, tests only): the fixture
  project's course model built by CT Studio with the real tools (RiiStudio CLI chosen when
  there, also through its Linux Wine launcher), packed and `wszst check`ed with no errors;
  the next build skips the course model (the export learns its pictures once more, P6-T03),
  the one after skips every step; a texture override in `ctstudio.toml` rebuilds only the
  course model and reaches it. a3's moved tests on both backends: overrides reach the model,
  a JPG arrives as its pixels; RiiStudio CLI: an edit captured twice, the second wins.
  Review APPROVE. 6 real-tool mutants caught. Gate 7,257 / 11. CI run 50664006866: Check
  Windows 7,252/16 (job 156332925113), Ubuntu 7,253/15 (job 156332924655); Integration run
  50664006898 Windows + Ubuntu green (the new tests ran: no unlisted skips).
- 2026-12-21 P7-T05b2 Course model status names the chosen backend's tools (`c1385c7`): the
  course model card and `ctstudio status` list Blender plus the tools of the backend the build
  would choose (`pipelines/backends.py`, shared with the build plan): RiiStudio CLI or ABMatt,
  with wimgt and wszst on both routes; ABMatt optional on the RiiStudio route ("without ABMatt,
  material settings … are not applied"). A part's status counts only tools a build can start
  (not through Wine). Plan change: `ctstudio doctor` unchanged (no project). Review: three
  rounds, APPROVE (all 96 tool sets checked against the plan). 18 mutants caught. Gate
  7,257 / 11. CI run 50656208191: Check Windows 7,252/16 (job 156308576254), Ubuntu 7,253/15
  (job 156308576543); Integration Windows + Ubuntu green.
- 2026-12-21 P7-T05b1 The course model step and its planning (`b2ffa57`):
  `core/build/course_model_step.py` builds a course model in auto mode as `stage:course_model`
  right after the Blender export. The backend is chosen when the build is planned (the
  project file's, else RiiStudio CLI when found, else ABMatt with wimgt); its optional tools
  are used when found (Wine-only counts as not found), each tool looked for once. The cache
  key follows the exported model, captured edits, the pictures the export wrote (read after
  the export ran: `Node.late_inputs`), the overrides (without unknown keys), the backend and
  the model name. Review: round 1 found a rebuild after the first export and a TOML date that
  broke planning; both fixed; round 2 APPROVE (whole builds through `run_build`, jobs 1 and
  2). 30 mutants caught. Gate 7,245 / 11. CI run 50643867555: Check Windows 7,240/16 (job
  156269954003), Ubuntu 7,241/15 (job 156269953770); Integration Windows + Ubuntu green.
- 2026-12-21 P7-T05a3 Course model pipeline run (`631e0b5`): `core/pipelines/course_model.py`
  builds the course model from the export in a work folder: prepared pictures, only the
  captured `*.rspreset` edits, import as `course`, texture formats, material rules (captured
  materials untouched), CT Studio's own reader check, then only `course_model.brres` moved
  into the stage folder. Without ABMatt it builds without material settings, with a note;
  notes for kept edits, edits for materials no longer there, names to rename. Plan change:
  the real-tool test moves to P7-T05b. Review: two rounds, APPROVE (real rszst and ABMatt
  end to end). 34 mutants caught. Gate 7,224 / 11. CI at `631e0b5`: Check run 50633851453
  (Windows + Ubuntu green; totals verified at the docs-only `aa12fb6` on top: 7,219/16 and
  7,220/15, jobs 156238642597 / 156238642221); Integration run 50633851484, Windows + Ubuntu.
- 2026-12-21 P7-T05a2 Texture specs for the course model (`661c662`):
  `core/pipelines/course_textures.py` works out which course textures the build re-encodes
  to the chosen format and mipmaps, and a plain note for each one left as imported (kept for
  BrawlCrate edits, the import's checkerboard, another size, a name that cannot be a file
  name, a palette format); every plan passes the re-encoder's own checks. Deferred to
  PHASE_13: a `.png`-named picture that could not be converted. Review: two rounds, APPROVE.
  33 mutants caught. Gate 7,208 / 11. CI at `661c662`: Check Windows 156230720516 (attempt
  2: attempt 1 hit TD-018 in `test_end_to_end_open_in`) / Ubuntu 156230721792 (7,203/16 and
  7,204/15), run 50629631222; Integration run 50629631684, Windows + Ubuntu.
- 2026-12-20 P7-T05a1 Preparing the export for import (`13fc6d5`, Linux test fix `cb1d880`):
  `core/pipelines/course_pictures.py` copies the Blender export into one flat work folder
  for the import: pictures that are not PNG become PNG, pictures over 1024 px are halved
  until they fit (measured: rszst otherwise puts a 32x32 checkerboard in their place and
  says nothing), every picture reference in the model file names its copy; a plain note for
  each picture changed or left. The export itself is never changed. Review: three rounds,
  APPROVE. 36 mutants caught. Gate 7,189 / 11. CI at `cb1d880`: Check Windows 156183435875
  / Ubuntu 156183436073 (7,184/16 and 7,185/15), run 50616189086; Integration run
  50614907508 at `13fc6d5` (real rszst picture test), Windows + Ubuntu.
- 2026-12-20 P7-T04d3 Materials window (`54f2f12`): Project → Course materials… over the
  materials service and table: a choice list per setting that counts when picked, Reset to
  auto, the selected material's notes in full, settings kept for materials the export no
  longer has, Enter never saves; light and dark screenshots. The Textures window keeps Save
  on while a cell editor is open (a first change made there could not be saved with a
  click). P7-T04d (d1–d3) is done; P7-T04 stays open until P7-T05 applies the rules in a
  build. Plan changes: Project menu entry, "Open in BrawlCrate/RiiStudio" to P7-T07. Review:
  four rounds, APPROVE. 28 mutants caught. Gate 7,163 / 11. CI at `54f2f12`: Check Windows
  156146588820 / Ubuntu 156146588599 (7,158/16 and 7,159/15), run 50604474284; Integration not run at this commit (window code only; last nightly run 50468841771 at aa06bdd, Windows + Ubuntu).
- 2026-12-18 P7-T04d2 Materials table model (`aa06bdd`): `gui/materials_model.py`, a Qt
  table over the material rules with the unsaved override table: name, pictures,
  see-through, sides, wrap across and down in plain words (your choices bold, the source in
  each tooltip); edits and resets for one or several rows; notes for hints, cut-out, unread
  pictures, Blender materials sharing a name and an older choice the shared one hides (both
  rows); BrawlCrate-edited rows read-only; editor choices with "Auto (what it gives)"; an
  `edited` signal for the Save button. Review: three rounds, APPROVE. 39 mutants caught.
  Gate 7,140 / 11. CI at `aa06bdd`: Check Windows 155115710454 / Ubuntu 155115710066
  (7,135/16 and 7,136/15), run 50289479705; Integration run 50468841771, Windows + Ubuntu.
- 2026-12-18 P7-T04d1 Materials data and saving (`4f267d3`): `gui/materials_service.py`
  lists the course model's materials from the last export's DAE with each picture's alpha
  class and gives the material rules for saved or unsaved overrides; notes instead of rows
  for manual mode, no export, an unreadable record or DAE; `save` through Project details'
  checks. `core/materials/overrides.py` edits the table ("auto" clears, empty overrides
  dropped, unknown keys kept); an override under a material's id moves to its name, and
  what the name's hid goes with it, so no other material's choice is hidden or lost (Blender
  "Road"/"Road.001" share a name). The export record is read once (`recorded_files`, also
  for the Textures window). Review: five rounds, APPROVE; 5.7M-case edit/reset probe clean.
  42 mutants caught. Gate 7,108 / 11. CI at `4f267d3`: Check Windows 155088602852 / Ubuntu 155088602401
  (7,103/16 and 7,104/15); Integration run 50281478760, Windows + Ubuntu.
- 2026-12-18 P7-T04c2 Applying wrap through the backends (`f4daadf`): material settings
  carry wrap; ABMatt `set layer` lines change every layer of the edited material, and CT
  Studio's own reader confirms every material's layers afterwards (an edit reaching another
  material is refused, the model left unchanged). The expectation includes ABMatt's save
  rewrite of min filters to match each texture's mipmaps (measured both ways; corrects the
  P7-T04b note in TOOLS.md). Picture names ABMatt cannot address (spaces, non-ASCII, only a
  number) and pictures missing from the model are refused first, in plain words. Review:
  three rounds, APPROVE (round 1: clamp on textures without mipmaps refused; round 2: the
  other direction of the min-filter rewrite). 33 mutants caught. Gate 7,069 / 11. CI at
  `f4daadf`: Check Windows 155031378461 / Ubuntu 155031378884 (7,064/16 and 7,065/15); Integration run 50264602467, Windows + Ubuntu. PHASE_13:
  missing-picture layers on cull/transparency-only edits (unmeasured).
- 2026-12-18 P7-T04c1 Wrap in the project file; texture tiling in the Textures window
  (`1f6cf49`): `wrap_u`/`wrap_v` material overrides (clamp, repeat, mirror; missing = repeat);
  the material rules give each material's effective wrap with a source per direction;
  `picture_tiling` lets the Textures window recommend mipmaps only for textures some material
  repeats or mirrors (an unreadable DAE logs a warning and every texture tiles). Review
  APPROVE; its optional points taken (per-direction source, one `repeats` check, wording,
  P7-T04d note on refreshing the Textures window). 21 mutants caught. Gate 7,034 / 11. CI at
  `1f6cf49`: Check Windows 154958698753 / Ubuntu 154958698392 (7,029/16 and 7,030/15); Integration run 50242658321, Windows + Ubuntu.
- 2026-12-18 P7-T04b Material layers in the reader; tiling for textures (`fc09b8c`): the BRRES
  reader reads each material's texture layers (texture, wrap S/T, min/mag filter, LOD bias),
  equal to rszst's `brres-to-json` on rszst output and on an rszst model ABMatt edited with
  `set layer`; damaged layers refused (count, bounds, enums, non-finite LOD bias).
  `rules.texture_tiling` and `texture_rows(tiling=...)`: a texture only clamped layers use gets
  no mipmaps; the window passes it from P7-T04c (Plan changes). Measured: ABMatt `set layer`
  wrap/lodbias/magfilter work, `minfilter` edits another material (filters stay read-only).
  Review NEEDS_REVISION (NaN LOD bias broke the texture-swap check; real-tool runs of the
  dependent suites; plan note), fixed; round 2 APPROVE. 35 mutants caught. Gate 7,025 / 11.
  CI at `fc09b8c`: Check Windows 154938439285 / Ubuntu 154938439509 (7,020/16 and 7,021/15); Integration run 50236424579, Windows + Ubuntu.
- 2026-12-18 P7-T04a Material rules (`9c6ff29`): `core/materials/dae_map.py` (DAE material →
  name, id, pictures) and `rules.py` (effective transparency and cull with sources, hints,
  unread pictures; `changes` gives only what the imported model lacks plus absent, unnamable
  and blocking materials). Measured: rszst names BRRES materials after the DAE name, ABMatt
  after the id; ABMatt commands cannot name a material with a space; ABMatt cannot open a
  BRRES (or import a DAE) with a non-ASCII material name (TOOLS.md; PHASE_13 note).
  `abmatt.parse_info` reads names with spaces; `abmatt_edit.editable_name` public. Reviews:
  round 1 NEEDS_REVISION (name vs id unproven, silent misses, order untested), round 2 (a
  name equal to another's id mixed up), rounds 3-4 (test gaps), round 5 APPROVE. 66 mutants
  caught. Gate 6,998 / 11. CI at `9c6ff29`: Check Windows 154914434416 / Ubuntu 154914434617 (6,993/16 and 6,994/15);
  Integration run 50229047507, Windows + Ubuntu.
- 2026-12-18 P7-T03c Textures window (`9990fa0`): `gui/views/textures_dialog.py` under Project →
  "Course textures…" on the Project details lifecycle (load and save on the joined worker):
  thumbnails, in-cell format list with each format's size and mipmap box, a "Selected
  textures" row (Apply; "Keep" leaves a value) and Reset, Show filter, total with the
  too-large warning. Save only with changes; Enter never saves; an open cell edit is
  committed before saving; columns sized once per load (name capped, middle elided); the
  table repaints only changed rows. `main_window.py` opens project editors through one
  `_edit_with` (at the 400-line budget). User guide "Choosing course texture formats".
  Review NEEDS_REVISION (Enter saved and closed the window), fixed with all optional points;
  round 2 APPROVE, four optional tests taken (Save off during a first open cell edit left as
  is). 54 mutants caught. Gate: one TD-018 instance (recorded), rerun 6,960 / 11. CI at
  `9990fa0`: Check Windows 154864895598 (rerun once: the known Windows flake in
  `test_force_forgets_what_was_built_before`, P13) / Ubuntu 154864898191 (6,955/16 and
  6,956/15). P7-T03 (T03a–T03c) complete.
- 2026-12-18 P7-T03b Textures table model (`c8f6f6e`): `gui/textures_model.py` — a Qt table
  over the P7-T03a rows (thumbnail and name, size, transparency, recommendation, format,
  mipmaps, estimated size, notes) with plain header tooltips; format and mipmaps editable for
  readable pictures; `edit_rows` / `reset_rows` for one or several rows keep only differences
  from the recommendation; own choices bold; wrong edits refused with `ValueError` (setData:
  False); filter all / changed / with notes. Review NEEDS_REVISION twice (missing tests for
  multi-row reset, every kind of note, bold mipmaps and the one-mipmap wording; header jargon;
  "1 mipmaps"; mipmaps checked only for readable rows), fixed; round 3 APPROVE, optional
  points taken. 55 mutants caught. First gate stopped on vulture (unused Qt parameter), fixed;
  gate 6,938 passed / 11 skipped. CI at `c8f6f6e`: Check Windows 154778286116 / Ubuntu 154778285645
  (6,933/16 and 6,934/15).
- 2026-12-18 P7-T03a Texture rows, overrides and thumbnails (`d2f298c`): `core/textures/rows.py`
  (one row per picture the course model's last export wrote: analysis or read error,
  recommendation, override, chosen format/mipmaps, estimated size, warnings; total and total
  warning; `set_override`/`reset` store only what differs from the recommendation and keep
  unknown keys; palette formats give an unsupported row), `thumbs.py` (64 px PNG per picture
  in `.ctstudio/thumbs/`, named by content hash; 16-bit gray scaled; folder/write problems a
  `ProjectError`), `gui/textures_service.py` (blocking load with notes for manual mode, no
  export and a damaged export record; save through `persist_snapshot`). Every texture counts
  as tiling until P7-T04 (agent decision). Review NEEDS_REVISION (a failed thumbnail write
  broke the whole load; 16-bit gray thumbnails white), fixed; round 2 NEEDS_REVISION (an
  unsearchable thumbs folder still escaped), fixed; round 3 APPROVE, optional points taken.
  55 mutants caught. Gate 6,895 passed / 11 skipped. CI at `d2f298c`: Check Windows 154728017686 /
  Ubuntu 154728017163 (6,890/16 and 6,891/15: the folder-permission test runs on Linux only);
  Integration not triggered (no real-tool paths changed).
- 2026-12-18 P7-T02 Texture analysis & recommendation (`bd6550b`): `core/textures/analyze.py`
  `TextureAnalyzer` (size, alpha class none/binary/translucent, grayscale, smooth gradient on
  visible pixels and on a translucent picture's alpha; in-memory LRU cache by BLAKE2b of the
  file; `analyze_all` on at most 8 threads; pictures over 8192 x 8192 refused from the
  header, larger-than-1024 ones measured on a pixel sample; every Pillow failure a
  `TextureReadError`) and `recommend.py` (rules table as data, mipmaps for tiling textures
  down to 8 px / at most 4, encoded size per format = wimgt 2.42a's whole-block rule measured
  on 80 cases, one warning per picture with a shape-keeping resize hint, 4 MiB total
  warning). Benchmark 100 x 1024² in 1.38–1.42 s (limit 3 s). Review NEEDS_REVISION (other
  Pillow errors escaped, resize hint lost the shape, unbounded decode memory, gradient on
  hidden pixels / not on alpha fades), fixed; re-review APPROVE, its optional points taken.
  99 mutants caught. Real-tool run 187 passed / 23 skipped (local). CI at `bd6550b`: Check
  Windows 154432607806 / Ubuntu 154432606935 (6,844/15 each); Integration not triggered (no
  real-tool paths changed).
- 2026-12-14 P7-T01d ABMatt fallback backend (`17060c5`), closing P7-T01: `AbmattBackend`
  (convert in a work folder, rszst's mipmap rule through the Wiimm route, one delivery with a
  backup; captured edits and capture refused by name), shared `material_settings`, factory
  `backends.backend_for`. Measured ABMatt (TOOLS.md): mipmaps up to 4 down to 8 px, unusable
  `set tex0 mipmapcount`, textures named after the picture file, non-power-of-two pictures
  resized. Fixed a P7-T01c defect found while measuring: swapped TEX0s kept wimgt's work name
  (`0.tex0`) inside, so ABMatt's next edit deleted them; now encoded under their own name,
  non-plain texture names refused before any tool, inner names checked after the rebuild.
  Review NEEDS_REVISION (texture names used as paths unchecked), fixed; APPROVE. 62 mutants
  caught. CI at `17060c5`: Check Windows 151474399780 / Ubuntu 151474400316 (6,736/15 each);
  Integration Windows 151474399513 (186/21), Ubuntu 151474400071 (190/17).
- 2026-12-14 P7-T01c Texture formats on the default backend (`8973f90`): measured route, wimgt
  encodes each source picture with the format and mipmap count and wszst extract/create
  (`--no-encode`) swaps the TEX0 in; the model part stays byte-identical, so ABMatt edits and
  captured presets (an SRT0 too, measured) survive. `core/tools/wiimm_brres.replace_textures`
  checks the rebuild in full (every root folder, models, each texture against its new TEX0
  header) before replacing with a backup; `core/pipelines/texture_formats.set_formats` refuses
  missing tools (SET_UP_WIIMM), non-PNG or wrong-size pictures, unknown textures and too many
  mipmaps before any tool. Review NEEDS_REVISION (rebuilt textures and other folders
  unchecked), fixed; APPROVE. 73 mutants caught. CI at `8973f90`: Check Windows 151409546686
  (rerun once: the first attempt failed `test_build_project.py::test_force_forgets_what_was_
  built_before`, an untouched test, 15/15 locally; noted in P13) / Ubuntu 151409549178
  (6,681/15 each); Integration Windows 151403831891 (177/21), Ubuntu 151403831658 (181/17).
- 2026-12-14 P7-T01b Default backend (`be9922c`): `core/pipelines/rszst_backend.py`
  `RszstBackend` (built per run from the found tools and the cancel token): rszst import with
  captured presets and the mipmap count (`--max-mip N+1`, measured on rszst 5.11.5, TOOLS.md),
  read back through the P7-T01a reader; ABMatt material edits, refused before any tool when
  ABMatt or Wiimms Image Tool is missing (settings that change nothing need no tool); capture
  via `dump-presets`. Review APPROVE (7 optional notes: two in P7-T05, the rest in P13-T04's
  list). 37 mutants caught. CI at `be9922c`: Check Windows 151356931828 / Ubuntu
  151356932035 (6,627/15 each); Integration Windows 151356931913 (174/21), Ubuntu
  151356932210 (178/17).
- 2026-12-13 P7-T01a Backend interface, model reader and backend choice (`2042bb4`; Linux
  test repairs `770f6b3`, `de465ac`): `core/formats/brres.py` reads models (materials,
  polygon/facepoint/triangle totals) and textures (size, format, mipmaps) with no tool and
  refuses what it cannot trust with a hint per kind; `core/pipelines/brres_backend.py`
  protocol, ImportOptions, BackendUnsupported/NoBackend, choose_backend (RiiStudio CLI, else
  ABMatt with Wiimms Image Tool). Captured edits are reapplied during import and win over
  rules (P7-T05/T07 texts). Review NEEDS_REVISION (quadratic work on crafted files, edit
  precedence, missing-ABMatt error), fixed; APPROVE. 71 mutants caught. First Ubuntu run
  showed Linux ABMatt 1.3.2 shares vertices (332 vs 392 facepoints) and orders textures
  differently; the test now pins bounds and compares unordered. CI at `de465ac`: Check
  Windows 151106337174 / Ubuntu 151106337475 (6,607/15 each); Integration Windows
  151106337549 (165/21), Ubuntu 151106337260 (169/17).
- 2026-12-13 P6-GATE Phase 6 review passed (`def955b`; report `docs/reviews/PHASE_06_REVIEW.md`,
  tag `phase-06-done`). Fresh reviewer: 1 Must (unreviewed collection names, wrong hint, the
  promised review prompt missing), 6 Should, all fixed: `BLENDER_COLLECTION_MISSING`, the
  review opens after a .blend is chosen, Copy details, clearer notes, object-stage errors,
  docs and import contract, Integration paths followed recursively. Rechecks: NEEDS_REVISION
  (review opening while the window closed), fixed; APPROVE. 46 mutants caught. CI: Check
  Windows 151051593095 / Ubuntu 151051593358 (6,538/15 each); Integration 151051592952
  (160/21) / 151051593243 (164/17); Blender compatibility 151051593029 / 151051593363 (32/0).
- 2026-12-08 P6-T06 Cross-platform integration (`f424258`): Blender versions in one place
  (tool_catalogue REQUIRED_BLENDER 5.2.2, COMPAT_BLENDER 4.5.14), `ci_blender.py check`
  stops a job with a clear reason before the tests, weekly `blender-compat.yml` on both OSes
  with Blender 4.5, `record-linux.yml` re-records the bridge failures on Linux as an
  artifact. Review NEEDS_REVISION (surviving mutant, recorder could write 4.5 output into
  5.2.2), fixed; APPROVE. 61 mutants caught. Check: Windows 147023777648 (6498/15),
  Ubuntu 147023778245 (6498/15); Integration: Windows 147023776748 (158/21), Ubuntu
  147023776271 (162/17); Blender compatibility: Windows 147023776757 (30/0), Ubuntu
  147023777083 (30/0); Record bridge failures 147023776974 (12 recordings, diff reviewed).
  Note: szs.wiimm.de served a certificate for another host; the bootstrap fell back to the
  web.archive.org copy and the pinned sha256 matched (135 s download).
- 2026-12-08 P6-T05b Export when the .blend is saved (`6e0f069`; closes P6-T05): a per-project
  option on the source card; the project watcher reports saves of the project's own .blend
  (never .blend1/.blend@), a 2 s wait merges saves, one export queues behind a build, check,
  edit or launch and is dropped on project switch or window close; Export now cancels a
  waiting save export, builds do not until P7-T05. Project file key [blender]
  export_on_save written only when on. Reviews NEEDS_REVISION x3 (Lock ignored after a
  toggle, exports while closing, unmerged saves, closing with details open, two racy
  tests), fixed. 61 mutants caught. Local integration 159 passed. Check: Windows
  146924196487 (6465/15), Ubuntu 146924197132 (6465/15).
- 2026-12-07 P6-T05a Blender source card and actions (`8965ab0`; P6-T05 split, T05b =
  rebuild when the .blend is saved): first dashboard cell shows the .blend, last export
  time and summary (read from the export manifest on the status thread), with Open in
  Blender (moved from the header), Export now (export step only, through the build
  owner) and Review mapping…; disabled buttons say why. Review NEEDS_REVISION (a
  disabled Open in Blender gave no reason, damaged-manifest text), fixed; APPROVE. 56
  mutants caught. Check: Windows 146544099408 (6387/15), Ubuntu 146544099879 (6388/14);
  Integration: Windows 146544097917 (158/21), Ubuntu 146544098525 (162/17).
- 2026-12-07 P6-T04b Scene checks as Issues (`1f909ac`; closes P6-T04): the Blender side
  measures per export what the add-on does not report (unflagged collision meshes, reach
  past +-131071 from evaluated vertices, faces without a material, missing / generated /
  stale-packed images of used materials) into optional manifest `checks`; core maps them
  to BLENDER_* Issues with a step in Blender. Only a missing image stops the build (the
  ABMatt course-model build would fail); the rest warn. 4 more real-Blender recordings
  (Windows). Review NEEDS_REVISION (too-big stopped test builds, unused slots, rotated
  boxes), fixed; APPROVE. 45 core + 9 Blender-side mutants caught. Check: Windows
  146314300061 (6336/15), Ubuntu 146314300514 (6337/14); Integration: Windows
  146314300212 (158/21), Ubuntu 146314299918 (162/17).
- 2026-12-07 P6-T04a Bridge failures and add-on warnings as Issues (`f94bd56`; P6-T04
  split, T04b = scene checks): `core/bridge/issues.py` maps the add-on's and bridge's
  reports to BLENDER_* Issues with plain next steps (tool missing, minimap without
  material, add-on load, run failures incl. a .blend that will not open, unsupported
  version 4.5–<6.0, add-on warnings); the export step raises them and keeps the last good
  export. 8 recorded real-Blender failures (Windows). Review NEEDS_REVISION (unrelated
  WinError 2, lost pre-start reason, platform gap), fixed; APPROVE. 66 mutants caught.
  Check: Windows 146268880063 (6298/15), Ubuntu 146268880511 (6299/14); Integration:
  Windows 146268879836 (153/21), Ubuntu 146268880154 (157/17).
- 2026-12-07 P6-T03 Export node (`6902ab4`): one `blender_export` step (resource
  `blender`) writes every export the parts need to `.ctstudio/exports/` via a staging
  folder; keyed on the .blend, the images the last export listed, requests/options, bridge
  version, add-on commit and tool versions; consumers declare `export_files(root, part)`
  (main file + copied textures) so they skip while those are unchanged. Bridge manifest
  gains `images` and `texture_sha256`. Not wired into `plan_build` until its consumers
  (P7/P8). Review NEEDS_REVISION (textures downstream, Windows paths on Linux, folder
  self-cycle, empty collection, swap safety), fixed; APPROVE. 50 mutants caught. The
  real-Blender build test also ran on Ubuntu CI (Windows-made `//textures\` paths).
  Check: Windows 146141400809 (6217/15), Ubuntu 146141400520 (6218/14); Integration:
  Windows 146141401047 (149/21), Ubuntu 146141400629 (153/17).
- 2026-12-06 P6-T02c2 Mapping review dialog (`e55570d`; P6-T02c complete): Project →
  Blender collections… inspects the .blend on the dialog's joined worker and shows one
  choice per part with counts, the saved mapping (a lost name shown as missing) or the
  suggestion, and notes for the current choice (`mapping.review`, the user's own names).
  Cancel stops Blender and closes after the join; Save off read-only/building/busy.
  Review NEEDS_REVISION (unchosen-part advice), fixed; APPROVE; optional points →
  P13-T04. 37 mutants caught. Check: Windows 146092758003 (6137/15), Ubuntu 146092758187
  (6138/14); Integration: Windows 146092758135 (147/21), Ubuntu 146092757857 (151/17).
- 2026-12-06 HC1 repair: a build that would crash stops (`4d1a6db`). The cannon crash was
  missing object files (the cannon's `brasd`/`effect` files) that CT Studio had listed as
  errors while a test build still said "Build succeeded". Now missing object files stop
  every build (`VALIDATE_OBJECTS_MISSING`, before the strict stop; validate impl 3 so old
  cached successes are redone). Review NEEDS_REVISION (stale cache, release advice, docs),
  fixed; APPROVE. 9 mutants caught. Check: Windows 146056367963 (6098/15), Ubuntu
  146056368261 (6099/14); Integration: Windows 146056367900 (147/21), Ubuntu 146056368126
  (151/17).
- 2026-12-06 `P6-T02c1` Mapping service (`57264fb`; P6-T02c split into T02c1 service and
  T02c2 dialog): `core/bridge/addon.py` (bundled add-on folder, `ADDON_COMMIT` checked
  against the submodule pin); `gui/mapping_service.py` inspects the open project's `.blend`
  (refused when read-only, cancellable, `blender.log` kept), suggests with the user's names,
  saves `[blender.collections]` with `reviewed = true` (left out of the settings key).
  Review NEEDS_REVISION (no "never saved" state, no cancel, read-only projects inspected),
  fixed; APPROVE. 24 mutants caught. Check: Windows 146026718582 (6094/15), Ubuntu
  146026718235 (6095/14); Integration: Windows 146026718275 (147/21), Ubuntu 146026718595
  (151/17).
- 2026-12-06 `P6-T02b` Suggested mapping (`912b394`): `core/bridge/mapping.py` suggests one
  collection per part from an inspection (exact names before contained ones; case,
  separators, camel case and `.001` ignored; parents/children of a chosen collection only as
  a last resort, with `MAPPING_OVERLAP`; collision by KCL flags as a fallback), with notes on
  what an export would leave out or add; `collection_synonyms` setting. Review
  NEEDS_REVISION twice (nested layouts, a misleading no-collision message, exact before
  contained), then APPROVE. 57 mutants caught. Check: Windows 145899334874 (6079/15), Ubuntu
  145899335054 (6080/14); Integration: Windows 145899334717 (146/21), Ubuntu 145899334897
  (150/17).
- 2026-12-06 `P6-T02a` Inspection job (`ca16d4a`): a job with `inspect` true writes
  `inspection.json` (mesh and KCL-flagged counts per collection, by the add-on's own flag
  rule; selectable counts as collection exports select) instead of exporting;
  `run_inspection` in core. Review NEEDS_REVISION (selection-disabled meshes counted, flag
  rule untested, docs), fixed; APPROVE. 31 unit + 10 real-Blender mutants caught. Check:
  Windows 145871997383 (6021/15), Ubuntu 145871997603 (6022/14); Integration: Windows
  145871997538 (146/21), Ubuntu 145871997927 (150/17). Deferred to Phase 13: bridge text
  fields accept lone surrogates.
- 2026-12-06 HC1 step 6 (owner): a lap counts, but entering the track's cannon gives two
  Dolphin "Invalid read" warnings (0x96/0x97, PC 0x802245e8; would likely crash on
  hardware). CT Studio packs the KMP and KCL unchanged; waiting on the owner's comparison
  with the original SZS (missing `brasd`/`effect` files, or a KCL cannon id without a CNPT
  entry).
- 2026-12-04 `P6-T01d` Preview mesh (`b3b4f2d`): a job with `preview` true also writes the
  course model as `preview_mesh.npz` (Blender's numpy) or the documented `preview_mesh.bin`,
  gathered with the add-on's own Collada code so triangles, scale, axes, materials and
  texture names match the `.dae`; listed in the manifest. `core/bridge/preview.py` reads
  either, member by member, refusing damaged or hostile files with `BridgeFileError`.
  Review NEEDS_REVISION twice (npz reader robustness, object order, padding, byte order,
  scale test), fixed; APPROVE. 65 mutants caught. Check: Windows 145039484331 (5986/15),
  Ubuntu 145039483973 (5987/14); Integration: Windows 145039484139 (144/21), Ubuntu
  145039483822 (148/17). Open (optional): a fixture image whose name differs from its file.
- 2026-12-04 HC1: Lorenzi's KMP Editor on Linux is the native build (`32d7447`, owner's
  test); `366f0cd` shortened its Tools-page description after the Ubuntu enlarged-font
  layout test failed.
- 2026-12-01 `P6-T01c` Launching a bridge job from core (`4715144`, `core/bridge/run.py`):
  `run_job` writes the job, runs `run_job.py` in headless Blender with Wiimm's and ABMatt's
  folders first on `PATH` (found as doctor finds them), and returns the manifest, or
  `BridgeRunError` (with the `BridgeFailure` and a hint by stage when `error.json` was
  written; without it for a missing or damaged result file), or Blender's own error for any
  other exit. Integration CI now also watches `core/bridge/**` and `blender_bridge/**`.
  22 unit tests, 2 real-Blender tests, 28 mutants caught; review NEEDS_REVISION (one hint
  for every stage), fixed. Check: Windows 141934141888 (5917/15), Ubuntu 141934141346
  (5918/14).
- 2026-11-30 HC1 repairs, found by the owner on Linux Mint:
  `6b1761c` missing Qt library (`libxcb-cursor0`) named before Qt starts; Wiimm's tools
  fall back to a pinned Internet Archive copy while szs.wiimm.de is down.
  `44d860f` a test build crashed in Dolphin: an object (Maple Treeway cannon) was placed
  without its files. Missing object files are now an error naming them; the user's own
  object files go in `files/objects/` (new step `stage:objects`); the Issues panel and the
  Objects card say so; a Windows editor's `.exe` on Linux needs no execute bit.
  `ab1b71e` two real-tool tests updated for that repair (Integration was red at `44d860f`
  and `4715144`; the gate does not run Integration). Check + Integration green at
  `ab1b71e`: Check Windows 141955960519 (5917/15), Ubuntu 141955959669 (5918/14);
  Integration Windows 141955960015 (141/21), Ubuntu 141955959372 (145/17).
- 2026-11-30 `P6-T01b2` The bridge's Blender side (`e20cddb`, `blender_scene.py`, `run_job.py`):
  the add-on loaded straight from `vendor/`, its export functions (and `objkcl`) per job,
  collections limited to meshes visible in the view layer, no `__pycache__` written. The
  bridge now exports the fixture track in one Blender run with a manifest. 11 real-Blender
  integration tests, 23 mutants caught (scratch harness, now `mutate_integration.py` in the
  skill); review NEEDS_REVISION (hidden meshes), then APPROVE. Check: Windows 141662177313
  (5828/15), Ubuntu 141662176926 (5829/14).
- 2026-11-30 `P6-T01b1` Bridge runner logic (`1a5bb7d`, `blender_bridge/runner.py`, no `bpy`):
  checks the job, the opened `.blend` and the add-on, runs each export through a `Scene`
  interface, writes the manifest or stops at the first problem with `error.json` naming the
  stage; one-sentence messages (a Blender traceback gives the exception's line). New
  import-linter contract and a subprocess test: importing the runner loads only the standard
  library and `core.bridge`. 54 unit tests, 100 % branch coverage, 53 mutants caught; review
  NEEDS_REVISION x3, then APPROVE. Check: Windows 141568276399 (5828/15), Ubuntu 141568275932
  (5829/14).
- 2026-11-30 `P6-T01a` Bridge job, manifest and error files, core side (`e6716ad`,
  docs/dev/BRIDGE.md format 1): typed, versioned, damaged or newer files refused naming the
  first bad field; Windows-safe plain file names; a new job deletes the previous results.
  110 unit tests, 100 % branch coverage, 63 mutants caught; review NEEDS_REVISION x3, all
  fixed. Check: Windows 141540795984 (5770/15), Ubuntu 141540796189 (5771/14).
- 2026-11-29 `P5-DEEPCLEAN` Deep Clean #1 (docs/reviews/DEEP_CLEAN_1.md; tag
  `deepclean-1-done`): measurements at `phase-05-done`, then eight steps, each its own tested
  commit with scratch mutants, an independent review, a local gate and exact Check: a
  settings/doctor/Wine duplicates (`36ddcb3`), b complexity and TD-008 (`d682f5d`), c lazy
  version read at start-up (`04cb3b1`; wait repair `83f6c4e`), d plain-label and busy
  helpers (`9aba151`), e the
  offscreen font out of MainWindow (`bfb536e`), f one joined-worker helper (`0427f17`), g the
  pool pages and controllers share it (`90ec16a`), h TD-014 NaN manifests (`50aef5c`),
  TD-013 stale-lock takeover on Windows (`fd6c19a`), pytest-benchmark dropped and
  ARCHITECTURE.md trimmed 1,141 → 865 lines (`1e2a5d7`), a consistency pass (`7294f79`), new
  baselines. Behaviour fixes on the way: wizard plain labels (`09c6a2e`), "&" in labels
  (`699e76d`). Start-up `import ctstudio.gui.app` 708 → 513–517 ms; nothing slower.
  Larger consistency items → P13-T04.
- 2026-11-27 `P5-GATE` Phase 5 review (fixes `ed47f48`; tag `phase-05-done`): fresh-context
  review of `6ca155c` (docs/reviews/PHASE_05_REVIEW.md, brief PHASE_05_BRIEF.md). Must fix: a
  GUI test flake from three bounded-wait copies (5/10 s) → one `tests/gui/waits.py` (20 s
  elapsed). Should fix: "Build succeeded" despite check errors → "Build finished … the check
  found N errors … See Issues"; wizard disk checks per keystroke and per isComplete → once per
  edit and on Back (moving it off the GUI thread → P13-T06); five pasted service guards → one
  `_ready()` (open-editor now says read-only before "still being checked", pinned); end-to-end
  stall watchdog (100 ms, only the screenshot grab excused); ARCHITECTURE §3 tree as built.
  Consider: public `dashboard.sync()`, Help menu last, `spec.manifest_table`, no double retry
  step, wizard spacing; worker-pattern merge and offscreen-font move → P5-DEEPCLEAN. Three delta
  re-reviews (NEEDS_REVISION ×2, then APPROVE); 26 scratch mutants caught. Local gate 5570/10/178;
  integration 129/17. Exact Check on `ed47f48`: Windows 140751413380 (5565 passed / 15 skipped), Ubuntu
  140751413761 (5566 passed / 14 skipped), 5580 selected; artifacts 15234106604 / 15233945946 coverage.xml only.
  Also: `.tools/` was lost to a killed gate run and re-downloaded (Lorenzi's KMP Editor and KMP
  Cloud, hand-installed, are not restored; their two integration tests skip).
- 2026-11-27 `P5-T10j` Close the UX pass (`2f032d9`, docs only; closes P5-T10):
  `docs/reviews/P5_T10_UX.md` reruns the REVIEW_CHECKLIST §5 pictures (light/dark,
  1280×720, enlarged font and a real 1.5×/2×) after P5-T10a–i; every §5 row is "Yes", "Yes
  (tests)" or, for truncated text, "Partly → P13-T06". PHASE_13 P13-T06 records the leftovers:
  the build bar's message does not break paths (cut at the right edge, breaks after "C:") and
  stops at four lines with a sliver of a fifth; a card's description stops without "…" at
  800×600 enlarged; an unbuilt part's blocker shows only in its tooltip. Review NEEDS_REVISION
  (wrong keyboard tests cited; the build-bar cut understated; "Yes" not earned), delta
  NEEDS_REVISION (problem vs missing misattributed), final delta APPROVE. Exact Check on
  `2f032d9`: Windows 139943895587 (5542 / 15), Ubuntu 139943895230 (5543 / 14),
  5557 selected; artifacts 15122738439 / 15121073935 coverage.xml only. Integration not required (docs
  only).
- 2026-11-26 `P5-T10h` High-DPI evidence (`569281d`, tests only): the populated dashboard
  and Settings Tools/Editors checked and pictured at 1.5× and 2× in a child pytest per scale,
  on a realistic offscreen screen (1280×720 logical) with a real font checked to draw
  letters: status icons drawn at the scale; buttons and labels whole inside every parent and
  at their minimum size; no sideways scrolling in scrolled contents, tables or lists; choices
  show their whole text; the dashboard checked once its layout settles. Mutants 7/7. Review
  NEEDS_REVISION (800×800 default screen hid a cut Tools table; glyph boxes; gaps), delta
  NEEDS_REVISION (checked before the layout settled, red with DejaVu Sans; parts past their
  card missed), second delta APPROVE. Gate 5547 / 10 / 178. Exact Check on `569281d`:
  Windows 139915866053 (5542 / 15), Ubuntu 139915866508 (5543 / 14), 5557
  selected; artifacts 15120195180 / 15117534889 coverage.xml only. Integration not required (tests only).
  Deferred to P13-T06: card spacing beside a taller card; a future 1.5× rounding policy.
- 2026-11-26 `P5-T10f` Error details and unexpected errors (`ba86330`, owner decision D4):
  inline errors keep their message and add Copy details (message + details, details never
  on screen) for a failed build step's tool output, a failed build's details or traceback, an
  unusable settings file's reason and a failed status check; errors nothing handled are
  logged to ctstudio.log on any thread and show one "Unexpected error" dialog on the GUI
  thread (worker reports queued there; nested errors logged only; a failing dialog logged
  once; not installed in the headless smoke start). Also fixed: the developer-mode watchdog's
  second stop at exit after Qt deleted its timer (a traceback in 1 of 6 smoke starts). 11 new
  tests in test_error_details.py (the commit message says 14). Mutants 21/21 (+1 dropped with
  a redundant line). Review NEEDS_REVISION (dialog on a worker thread hung pool shutdown),
  delta NEEDS_REVISION (failing dialog recursed; flaky smoke traceback), second delta APPROVE.
  Gate 5545 / 10 / 178. Exact Check on `ba86330`: Windows 139880257050 (5540 / 15),
  Ubuntu 139880256575 (5541 / 14), 5555 selected; artifacts 15114675047 / 15112444158
  coverage.xml only. Integration not required (gui and tests). Deferred to P13-T06: Copy
  details size cap; details for a step failing with a non-CTStudioError; pin the
  dialog-failure traceback in the log test.
- 2026-11-26 `P5-T10e` Card notes and actions (`6262dd4`, owner decision D3): the card's
  Copy path button is gone (More → Copy path, planned path as its tooltip); assignment notes
  say only what was done ("Copied from …", "Kept where it is (not copied)"), the lock outcome
  names the part, not the file; a note stays through other cards' changes and goes with its
  own part's mode/path or another project object (reopening included); a file outside the
  project shows its name before its folder in the status. Mutants 12/12 (+1 equivalent:
  notes only arise in writable projects, each with its own lock token). Review
  NEEDS_REVISION (long outside path hid the name; notes survived reopening), delta APPROVE.
  Gate 5533 / 10 / 178. Exact Check on `6262dd4`: Windows 139727823988 (5528 / 15),
  Ubuntu 139727823637 (5529 / 14), 5543 selected; artifacts 15092647300 / 15092078341
  coverage.xml only. Integration not required (gui and tests). Deferred to P13-T06: the
  outside-edit banner's own note still clears on any re-bind (D3 asks it to stay).
- 2026-11-26 `P5-T10d` Compact header (`551c854`): access line only for read-only projects;
  the status line only while checking or with something to say ("Statuses checked." gone);
  HeaderButtons puts the four project actions on one row when they fit (button widths plus
  measured gaps, per-pair style spacing too), else two, labels never squeezed. First card at
  1280×720 enlarged: 35 % (45 % before), DejaVu 32 %, read-only about 40 %. Mutants 13/13.
  Review APPROVE (1,024-size sweep, Tab order and shortcuts unchanged), delta APPROVE. Gate
  5525 / 10 / 178. Exact Check on `551c854` failed on Ubuntu only: a Tab-scrolling test hid
  the Lock button with a fixed 260 px view, and the shorter header moved it from 304 to 238 px;
  repair `115ab3f` (test only) measures the button first (review APPROVE, gate 5525 / 10 /
  178). Exact Check on `115ab3f`: Windows 139698995183 (5520 / 15),
  Ubuntu 139698995557 (5521 / 14), 5535 selected; artifacts 15089175092 / 15087858824
  coverage.xml only. Integration not required (gui and tests). Noted for P13-T06: in
  reviewers' copies (long scratch paths) 6 `discard-*` cases of
  test_dashboard_outside_visual never settle; they pass in the checkout and CI.
- 2026-11-26 `P5-T10c` Long paths never cut off (`4353e3a`, owner decision D2): PathLabel
  shortens a path in the middle to its width and font, whole path on hover, read out and in
  Copy path (off for placeholders); dashboard folder/source, wizard folder and summary (now
  a form). Started and opened-folder notices name files by their place in the project; a
  launch notice's tooltip is its whole text. Mutants 19/19. Review NEEDS_REVISION, delta
  NEEDS_REVISION, final APPROVE. Gate 5517 / 10 / 178. Exact Check on `4353e3a`: Windows
  139656856243 (5512 / 15), Ubuntu 139656856509 (5513 / 14), 5527 selected;
  artifacts 15082479935 / 15082783028 coverage.xml only. Integration not required (gui and tests).
- 2026-11-26 `P5-T10b` Build bar pinned to the bottom of the dashboard (`139595d`, owner
  decision D1): DashboardPage holds the scrolling cards and, below them, the build bar
  (Build test / Build release / Cancel, progress, messages); empty message lines hidden so
  an idle bar is one row; the whole page is disabled while the welcome page is busy.
  Mutants 5/5. Review APPROVE. Gate 5504 / 10 / 178. Exact Check on `139595d`: Windows
  139332156487 (5499 / 15), Ubuntu 139332156726 (5500 / 14), 5514 selected;
  artifacts 15041576258 / 15039394865 coverage.xml only. Integration not required (gui and tests).
- 2026-11-26 `P5-T10i` Settings → Tools at wide fonts (`93ebd8c`): Tools buttons in two
  rows (573 px instead of 797 px at 132 % stretch in Verdana, enlarged), Tab leaves the
  Tools table, whole text of shortenable cells as tooltips; 1280×720 pictures of all 15
  tools. TD-007 resolved, TD-022 core resolved (remainder measured for P13-T06). The Build
  width test now checks 800 px itself instead of borrowing the Tools page's width. Mutants
  5/5. Review NEEDS_REVISION, three delta NEEDS_REVISION (Linux font, loose check, scroll
  bar counts columns), final APPROVE. Ubuntu Check on `93ebd8c` failed two enlarged
  pictures of test_editor_tools_visual (the chosen tool scrolled out of view once the list
  got shorter); repair `1008740` keeps the selected row in view when the list's height
  changes (new test failed first; review APPROVE). Gate 5497 / 10 / 178. Exact Check on
  `1008740`: Windows 139287720295 (5492 / 15), Ubuntu 139287719495
  (5493 / 14), 5507 selected; artifacts 15034054116 / 15034966844 coverage.xml only.
  Integration not required.
- 2026-11-25 `P5-T10a` Plain words on the dashboard (`6cde29b`): "Replaces" names the
  track (file in tooltip and description); Open in Blender says why it is off; the Open in…
  dialog names the part (carried with the card's request) and file; tooltips on every
  dashboard button; the help button says why it is off. Also the P5-T10 split (T10a-j,
  owner questions D1-D5) and TD-022's new owners. Mutants 14/14. Review APPROVE (two
  minors fixed), delta APPROVE. Gate 5490 / 10 / 178. Exact Check on `6cde29b`: Windows
  139176655376 (5485 / 15), Ubuntu 139176656000 (5486 / 14), 5500 selected; artifacts
  15018966946 / 15018092923 coverage.xml only. Integration not required (gui and tests).
- 2026-11-25 `P5-T09b` End-to-end Open in… and screenshot review (`fe528f9`); closes
  P5-T09 with T09a. `tests/gui/test_end_to_end_open_in.py`: an editor added in Settings →
  Editors… (a real test program, native on Linux) is started by Open in… on Collision with
  exactly the project's course.kcl; dark / enlarged / 1280×720 pictures.
  `docs/reviews/P5_T09_SCREENSHOTS.md`: 13 pictures against REVIEW_CHECKLIST §5, listed for
  HC1 (step 10), feeding P5-T10. Mutants 3/3. Review NEEDS_REVISION ×3 (doc accuracy; a
  longer test folder would break Windows' 260-character limit, reverted), then APPROVE.
  Gate 5481 / 10 / 178. Exact Check on `fe528f9`: Windows 139126961644 (5476 / 15), Ubuntu
  139126962012 (5477 / 14), 5491 selected; artifacts 15012590877 / 15012440450 coverage.xml
  only. P5-T09's original criteria: new project, manual assignment, build with fakes,
  statuses and issues (T09a `test_end_to_end.py`), Open in… and screenshots (T09b), both
  green headless on Windows and Ubuntu CI; no other open task waits on P5-T09.
- 2026-11-25 `P5-T09a` End-to-end flow from a new project to its issues (`98f2b9d`).
  `tests/gui/test_end_to_end.py` + `e2e_helpers.py` on the real MainWindow: wizard →
  Choose file… (kcl) and drop (kmp) → Test build (real stage/assemble/validate on the fake
  Wiimm tools; analyze/check/KMP objects replay recorded real 2.42a output) → statuses
  pinned (owner decision: assigned "your own file", Objects "ready") → issues panel. Mutants
  7/7 (plus the masked assign recheck caught by test_dashboard_assign). Review
  NEEDS_REVISION (layout check passed before layout caught up), fixed, delta APPROVE. Gate
  5480 / 10 / 178. Exact Check on `98f2b9d`: Windows 139087019634 (5475 / 15), Ubuntu
  139087019888 (5476 / 14), 5490 selected; artifacts 15005364585 / 15006917333
  coverage.xml only. Integration not required (tests and docs only).
- 2026-11-25 `P5-T08f` Settings acceptance map and user guide (`3d9690b`); closes P5-T08.
  `docs/reference/SETTINGS_ACCEPTANCE.json`: 14 requirements, 119 test targets (original
  P5-T08 criteria and every leaf's acceptance); one combined run with the Editors page's map:
  42 files, 503 passed, 0 skipped, both maps rc 0. Guide `docs/user/SETTINGS.md`, checked
  against the code by `tests/gui/test_settings_guide.py` (24 cases; keys derived from the
  code). Review NEEDS_REVISION (keys table, damaged-file section, weak guide test), fixed,
  delta APPROVE. Gate 5479 / 10 / 178. Exact Check on `3d9690b`: Windows 138599051635
  (5474 / 15), Ubuntu 138599052138 (5475 / 14), 5489 selected; artifacts 14941434011 /
  14941743466 coverage.xml only. Integration not required (docs and tests only).
- 2026-11-25 `P5-T08e3` Advanced page: developer mode (`efa4add`); closes P5-T08e (e1-e3).
  `settings.json` key `developer_mode` (true/false, absent = off); `gui/watchdog.dev_watchdog`
  reads it once at start and runs the stall watchdog when it is on or `CTSTUDIO_DEV=1` (a
  damaged file: off, logged); the app log says when the watchdog starts. Advanced → This
  computer's third choice. Acceptance by a real `python -m ctstudio --offscreen-smoke` start
  in its own user folders. Review APPROVE (a real start logged a 350 ms stall); fixed the
  tooltip and a test that attached the developer's real ctstudio.log; delta APPROVE. 20
  mutants caught. Gate 5455 / 10 / 178. Exact Check on `efa4add`: Windows 138554191588
  (5450 / 15), Ubuntu 138554190588 (5451 / 14), 5465 selected; artifacts 14938175072 /
  14937090672 coverage.xml only. Integration not required (gui/ and settings.py only).
- 2026-11-25 `P5-T08e2` Advanced page: how many build logs are kept (`eea0bc0`).
  `settings.json` key `build_logs_kept` (1-1000; absent = 20); `run_build` / `build_project`
  `keep_logs`; GUI builds and `ctstudio build` read it fresh; a damaged file keeps 20 (the
  notice names build logs). Pruning always keeps the current build's log (review finding:
  names sorting after it could delete it at small numbers). `machine_choice` sections hold
  several choices with one banner; Advanced → This computer adds "Build logs kept per
  project". 35 mutants caught; review APPROVE, delta re-review APPROVE. Gate: one TD-018
  instance (recorded), rerun 5432 / 10 / 178. Exact CI on `eea0bc0`: Check Windows
  138504457703 (5427 / 15), Ubuntu 138504458242 (5428 / 14), 5442 selected; Integration
  Windows 138504458220 (128 passed, 21 expected skips), Ubuntu 138504458486 (132 / 17); Check
  artifacts 14930066889 / 14929190626 coverage.xml only. Plan check: P5-T08e3, f open.
- 2026-11-24 `P5-T08e1` Advanced page: tool commands in the build log (`fa93f6c`). Split
  P5-T08e into e1/e2/e3 (204 -> 206 planned). Settings → Advanced (last in the page list),
  tab This computer: Shown/Hidden, `settings.json` key `show_tool_commands` (absent =
  shown), saved at once on a worker; GUI builds read it fresh and, when hidden, keep
  `CommandRun` events from the dashboard while the build log file still has them. Tab This
  project: the open project's reserved `extra_wszst_args`, read-only, "not used yet". Two
  tabs because both parts overflowed 800x600. `settings_window._refresh` simplified (CC 12).
  26 mutants caught; review APPROVE first round. Gate 5398 / 10 / 178. Exact Check on
  `fa93f6c`: Windows 138421427900 (5393 / 15), Ubuntu 138421428156 (5394 / 14), 5408
  selected; artifacts 14916823921 / 14917212221 coverage.xml only. Integration not required
  (no path in its filter). Plan check: P5-T08e2, e3, f still open.
- 2026-11-24 `P5-T08d` Appearance page: colour scheme (`7004c29`). Settings → Appearance
  offers Follow system / Light / Dark: `settings.json` key `colour_scheme` ("light"/"dark";
  absent = follow the system; any other value refuses load and save), saved at once on a
  worker and applied straight away through `QStyleHints.setColorScheme`, with a note when the
  system does not honour it; `run_gui` applies the saved scheme before the main window (a
  damaged file: logged, system scheme kept). Measured Qt 6.11.2: Windows repaints at once,
  offscreen ignores the request; Linux desktop not measured. The save-on-pick section is now
  shared (`machine_choice.py`). The wider page list made the window 829 px with DejaVu, so
  Tools' "Open download page" is now "Download page" (760 px). Test-only: picture fit checks
  moved to `settings_visual_helpers.py`, whose `wrapped_fit` now waits for the window's own
  refit (a race the narrower pages exposed). 73 mutants caught; reviews NEEDS_REVISION ->
  NEEDS_REVISION (the width test stretched DejaVu too) -> APPROVE. Gate 5356 / 10 / 178.
  Exact Check on `7004c29`: Windows 138370211287 (5351 / 15), Ubuntu 138370210763 (5352 /
  14), 5366 selected; artifacts 14910632189 / 14909409903 coverage.xml only. The closeout
  makes the width test stretch only Segoe UI (test only, reviewer's suggestion: Arial on a
  machine with neither font missed by 1 px). Plan check: P5-T08e and P5-T08f still open.
- 2026-11-24 `P5-T08c` Build page: build steps at once on this computer (`02f849a`).
  `settings.json` key `build_jobs` (1-64; absent = automatic, `min(4, CPUs)`); any other value
  refuses load and save. `build_project(..., jobs=)` hands it to the runner; GUI builds and
  `ctstudio build` read it fresh per build (damaged file: warned, automatic). Settings → Build
  now has two tabs, This project / This computer (both together were 632 px on a 600 px
  screen): Automatic or a number, saved at once on a worker, unchanged picks write nothing,
  damaged/newer files explained and never overwritten. 44 mutants caught; reviews APPROVE ->
  keyboard fix NEEDS_REVISION -> APPROVE -> 800x600 fix (reason cut short, 271 < 297 px) ->
  APPROVE with a basetemp sweep (first cut beyond ~360 characters). Implementation gate:
  that picture failure plus one TD-018 instance (recorded); rerun 5295 / 10 / 178. Exact CI
  on `02f849a`: Check Windows 138164230292 (5290 / 15), Ubuntu 138164230539 (5291 / 14),
  5305 selected; Integration Windows 138164230327 (128 passed, 21 expected skips), Ubuntu
  138164229958 (132 / 17); Check artifacts 14883696853 / 14883197641 coverage.xml only.
  Plan check: P5-T08d (Appearance) and P5-T08e (Advanced, `extra_wszst_args` read-only) still
  open; P5-T08f maps every leaf.
- 2026-11-23 `P5-T08b` Build page: the project's build settings (`01e326f`, repair
  `a6d7e85`). Settings → Build (between Tools and Editors) shows the open project's test and
  release compression, `_d` copy and auto-add, read on a joined worker at every opening;
  Save writes `ctstudio.toml` through Project details' stale-input checks (one backup per
  save), Undo changes restores; Save is off during a build or launch, on a read-only project
  and after an outside edit (explained; reopen the project); no project: explained. A save
  refreshes the dashboard; closing with unsaved changes asks Save / Discard / Cancel (only
  Discard / Cancel when Save cannot work). Acceptance: after a save, the next GUI test and
  release builds run the fake `wszst create` with the new flag. 48 mutants caught; reviews
  NEEDS_REVISION (825 px with DejaVu Sans; a wrong tooltip; close flag; outside edits) ->
  NEEDS_REVISION (the page locked itself after each save) -> APPROVE; gate 5249 / 10 / 178.
  The implementation Check failed on Windows only (Ubuntu 137673631574 passed; Windows
  137673632043): a new test wrote the project file without UTF-8 and the runner's cp1252
  broke the "é" in its name (hidden locally by Python's UTF-8 mode). Repair: test-only,
  reviewed, gate 5249 / 10 / 178. Exact Check on `a6d7e85`: Windows 137688280123
  (5244 / 15), Ubuntu 137688280662 (5245 / 14), 5259 selected; artifacts 14819255948 /
  14816864857 coverage.xml only. Plan check: P5-T08c adds the machine setting to this page;
  P5-T08e shows `[build] extra_wszst_args` read-only; P5-T08f maps all leaves.
- 2026-11-23 `P5-T08a` One Settings window with a page list (`3f46b57`, repair `54e37e3`).
  Settings → Settings… (Ctrl+,) opens one window at the last page shown; Tools… and
  Editors… open their page; pages are made on first show and refreshed on reopen; Tab goes
  list, page, Close; Close is the default; the list fits its names after font changes.
  Existing Tools/Editors tests run unchanged through thin `ToolsWindow`/`EditorsWindow`
  views. 20 mutants caught; reviews NEEDS_REVISION (Tab order; TD-022 wording) -> APPROVE.
  The implementation Check failed on Ubuntu only (Windows 137520052581 passed; Ubuntu
  137520052812: the two long-path Editors banner tests at 834/849 px and the 800x600 rerun
  of them): one long folder name could not wrap beside the new page list (TD-019). Repair:
  shared `gui/views/wrap_text.py` `breakable` for the Editors and Tools banners, break chances
  measured with Qt's own line breaker; 9 mutants caught; review NEEDS_REVISION (Tools banner,
  STATUS wording) -> APPROVE; gate 5206 / 10 / 178. Exact Check on `54e37e3`: Windows
  137536454663 (5201 / 15), Ubuntu 137536454865 (5202 / 14), 5216 selected; artifacts
  14797156215 / 14795949526 coverage.xml only. The repair review's wording notes are in this
  closeout (TD-019 accent ranges, TD-022 Tools-banner cut range; docs only). Plan check:
  P5-T08b-e add their pages to this window; P5-T08f maps all of them; nothing else waited.
- 2026-11-23 TD-017 fix, pulled forward from P13-T06 (`2a5866b`): Python's cyclic garbage
  collection runs only on the GUI thread (`gui/gc_policy.py`, started by `gui/app.py`; the
  test session follows the same policy in `tests/conftest.py`). Not a planned task: README
  progress unchanged. Probable cause reproduced with a local synthetic script (see TD-017);
  14 source mutants assertion-caught; review NEEDS_REVISION (recurrence rule overclaimed)
  -> fixed -> APPROVE; full gate 5174 passed / 10 skipped / 178 deselected, same 12 min.
  Exact Check: Windows 137456886035 (5169 / 15), Ubuntu 137456886215 (5170 / 14), 5184
  selected; artifacts 14786471624 / 14786272527 coverage.xml only. The reviewer's last note
  (one test assertion that could never fail) is removed in this closeout (test only).
  P13-T06 and TD-017 stay open: the last-reference path is not covered.
- 2026-11-23 `P5-T07g` Original Open in… acceptance and guide (`0acdf00`); **closes
  P5-T07b, P5-T07c and P5-T07**. Map `docs/reference/OPEN_IN_ACCEPTANCE.json`: 18 original
  criteria of P5-T07/b/c/g to 91 targets; one combined run of all five editor maps (1263
  passed, 0 skipped) matched every target of every map. New user guide
  `docs/user/OPEN_IN.md` (defaults table and quoted labels/wording tested against the code),
  linked from README and the navigation guide; HC1 item 8 also asks for Settings → Editors…
  and a Wine prefix; the Editors… tooltip names its three tabs. New tests prove every default
  target through the real preparation (acceptance of existing behaviour, green at once).
  9 source mutants assertion-caught by the two new files; strict pyright 0 on Windows and
  Linux. Review: NEEDS_REVISION (the guide said own .exe editors find Wine like built-ins)
  -> fixed with tests -> APPROVE; its two wording notes are in this closeout (docs only, no
  behaviour change). First implementation gate stopped at 1200 s with the TD-017 signature
  (untouched outside-edit test); rerun once: 5169 passed / 10 skipped / 178 deselected.
  Exact Check: Windows 137235331108 (5164 / 15), Ubuntu 137235331252 (5165 / 14), 5179
  selected; artifacts 14758566397 / 14758311531 coverage.xml only. Plan check: P5-T08's
  Editors page and P5-T09's open-in step build on this; nothing else waited on P5-T07.
  P5-HC1 still owns the real editor run.
- 2026-11-22 `P5-T07f3` Wine-prefix choices and f acceptance (`27cc11d`); **closes
  P5-T07f**. Settings → Editors… now has three tabs (Order, Your editors, Wine (Linux)): a
  fourth section made one page taller than an 800x600 screen at the enlarged font. The
  Wine tab lists the built-in Windows editors (those with a prefix recipe) and the user's
  own .exe programs with their prefix; Choose folder… and Clear save at once on the worker
  (backup, unknown fields kept, also in a prefix record; unchanged writes nothing), it says
  Windows does not use these folders and shows how to make one. No prefix for an own editor
  removed outside; a damaged file hides the tabs. The window refits on every layout request
  (replacing the shown-signal fit). Evidence: fake-Linux preparation through the real
  launch service uses the chosen prefix (built-in and own) without a restart and stops
  after Clear; 40 mutants assertion-caught (two timeouts caught on isolated reruns, TD-017);
  strict pyright 0 on Windows and Linux; light/dark normal/enlarged pictures inspected
  (local only). Review: NEEDS_REVISION (no Wine save into a file damaged after showing) ->
  test and mutant added, two small limits recorded as TD-021 -> APPROVE; the reviewer's
  wider-font sweep fit every tab on 800x800 and 800x600. Combined map
  `docs/reference/EDITOR_SETTINGS_ACCEPTANCE.json`: 11 criteria, 58 functions, 88 of 90
  cases matched, none missing or skipped. Local gate 5118 passed / 10 skipped / 178
  deselected. Exact Check: Windows 137163036295 (5113 / 15), Ubuntu 137163036139
  (5114 / 14), 5128 selected; artifacts 14748443955 / 14748537885 coverage.xml only.
  Plan check: P5-T07c's settings now have controls but b and c still close only through
  P5-T07g's original-criterion map; no other task waited on P5-T07f.
- 2026-11-22 `P5-T07f2` Custom editor programs (`4558734`, repair `7a07831`). Settings →
  Editors… gains "Your own editors" with Add…/Edit…/Remove: an entry window (name,
  program with Browse…, one argument per line, `{file}` prefilled) checks with the
  `CustomTool` rules and shows a plain reason; Remove asks first (Cancel default). Each
  change saves at once on a worker (backup; unknown fields kept, also in an edited record;
  unchanged edit writes nothing); the next Open in… offers it without a restart. Fresh ids
  `custom-<name>` (accents folded) never reuse a custom or Wine-prefix id; an editor
  removed outside is not re-added by an edit. A damaged file hides the choices and the
  list behind the banner; keys, focus and selection kept sane. Evidence: 45 tests through
  the real main window and settings file, an 800x600 picture rerun, light/dark ×
  normal/enlarged pictures inspected (local only), 71 mutants assertion-caught, strict
  pyright 0 on Windows and Linux. Reviews: NEEDS_REVISION (banner cut short on a small
  screen; 8 smaller points) → fixed; one cut off by a usage limit (its probes found two
  more, fixed) → APPROVE. The first exact Check failed on Ubuntu only (a Windows `.exe`
  custom program needs Wine on Linux; entry-window help text cut short with Ubuntu's
  font): repair reviewed NEEDS_REVISION → fixed → APPROVE; a wide-font probe (five
  families, 100-135%) passes on 800x800 and 800x600. Local gate 5098 passed / 10 skipped
  / 178 deselected (four symlink tests now skip on this host). Exact Check for `7a07831`:
  Windows 137058249002 (5093 / 15), Ubuntu 137058249231 (5094 / 14), 5108 selected;
  artifacts 14734464925 / 14734673515 coverage.xml only. Deferred notes: TD-020.
- 2026-11-19 `P5-T07f1` Default-editor choices (`eef0b58`). Settings → Editors… lists
  .brres, .szs and .kmp (kinds with more than one built-in editor): "Default order (X
  first)" or one editor, saved at once on a worker through the user settings file
  (backup, unknown fields kept); the next Open in… lists it first without a restart. A
  damaged or newer file shows a banner and the choices stay off; a save re-reads and
  refuses it too; a failed save shows why and puts the choice back. Labels above
  choices; the window fits a wrapped banner within the screen; a Windows path in the
  banner breaks after each backslash. Plan split f1/f2/f3 (README 122/199). Evidence:
  27 tests through the real main window, settings file and Open in… preparation;
  light/dark × normal/enlarged × healthy/damaged pictures plus long Windows and Linux
  paths inspected (local only); 39 mutants assertion-caught; strict pyright 0 on
  Windows and Linux; reviews NEEDS_REVISION (banner path widened the window past the
  screen at an enlarged font) → fixed → APPROVE (TD-019 noted); local gate 5059 passed
  / 6 skipped / 178 deselected. Exact Check for `eef0b58`: Windows 135298842896 (5050
  passed / 15 skipped), Ubuntu 135298842602 (5051 / 14), 5065 selected; artifacts
  14494231773 / 14493213693 coverage.xml only; Integration not triggered.
- 2026-11-19 `P5-T07e2` Missing-tool guidance and Open in… acceptance (`16c27f2`); closes
  P5-T07e with e1. A missing built-in editor in the choice dialog offers one "Set up …
  in Tools…" (first of several; never for custom or ineligible editors; allowed when
  read-only); the window opens the same Tools window with that tool selected and in view,
  also while its check runs, never over another modal (TOOLS_LATER note); a retired
  dialog asks for nothing; choices found behind a window say how to see them. Tools and
  About moved unchanged to `gui/window_dialogs.py` (main_window 399 → 369). Selection
  rule: a shown row is selected at once; a request is kept only while a check runs and
  the row is not yet shown, and ends with the next finished check (shown or failed).
  Evidence: `docs/reference/EDITOR_MENU_ACCEPTANCE.json` 10 criteria → 45 targets / 68
  cases, all passing; light/dark × normal/enlarged pictures at the smallest window
  inspected (local only; caught and fixed the selected row scrolled out of view); 27
  mutants assertion-caught (two 600 s timeouts caught on isolated rerun, TD-017 note);
  strict pyright 0 on Windows and Linux; reviews APPROVE (notes fixed) → NEEDS_REVISION
  (a pick made during the Set up recheck was overridden) → fixed → APPROVE; local gate
  5032 passed / 6 skipped / 178 deselected. Exact Check for `16c27f2`: Windows
  135007388033 (5023 passed / 15 skipped), Ubuntu 135007388473 (5024 / 14), 5038
  selected; artifacts 14455568188 / 14454203871 coverage.xml only; Integration not
  triggered.
- 2026-11-18 `P5-T07e1` Card Open in… action and editor-choice dialog (`bb5894a`, test
  repair `3fdb838`); P5-T07e stays open for e2. Single-file cards get a signal-only
  "Open in…" enabled only when the status check found the file present
  (`ComponentStatus.present`, evaluated off the UI thread: an unmade output is not present
  even when a missing tool makes it Error, nor an unrecorded leftover). `DashboardEditors`
  prepares through the joined owner, then opens the window-modal
  `views/editor_choices.py` (unavailable rows disabled with reason and next step; read-only
  shows the project's own reason and cannot open; launch-only note); the choice opens via
  d3's guarded `open`; stale choices open nothing and say so; one dialog at a time, retired
  on rebind, never over another modal or a hidden page. Lorenzi is offered only with an exact
  course.kcl (real service). Moved, unchanged: `views/card_files.py`,
  `gui/dashboard_assign.py`. Evidence: 44 mutants assertion-caught (one 600 s timeout once,
  caught on isolated rerun, recorded under TD-017); strict pyright 0 on Windows and Linux;
  review NEEDS_REVISION (unmade outputs offered, wording, modal stacking, fragile tests,
  accessibility) → fixed → APPROVE, post-approval delta APPROVE; local gate 5009 passed /
  6 skipped / 178 deselected. `bb5894a` Ubuntu Check 134784604391 failed
  `test_returning_to_dashboard_keeps_live_progress` (helper waited for the fake build's
  cancel token, not its first event; reproduced 3/3 with a 0.5 s delay); repaired in
  `3fdb838` (test-only, reviewed APPROVE). Exact Check for `3fdb838`: Windows 134797741155
  (5000 passed / 15 skipped), Ubuntu 134797741677 (5001 / 14), 5015 selected; artifacts
  14427945973 / 14426988505 coverage.xml only; Integration not triggered.
- 2026-11-18 `P5-T07d3` Application guards, result text and combined ownership acceptance
  (`0206811`); closes parent `P5-T07d`. `AppServices.start_prepare_editors`/`start_open_editor`
  apply the memory-only refusals (no project, details open, build, busy owner, status check;
  read-only may prepare, never open). `launch_text.describe_editor` routes on `editor_action`
  before Blender/folder wording: "<label> was started (process N) with <file>", "cannot tell
  whether <label> finished opening the file", adapter warnings, exact typed errors; readiness
  note for preparation. `gui/dashboard_editors.py` keeps choices only for the unchanged shown
  project. 24 new tests; 21/21 source faults assertion-caught; strict pyright Windows+Linux.
  Review NEEDS_REVISION (build guard mapped but untested) fixed, re-review APPROVE.
  `docs/reference/EDITOR_OWNER_ACCEPTANCE.json`: 10 original P5-T07d criteria, 35 tests, all
  passing in a combined 61-file run (751 passed / 6 skipped). TD-018 confirmed as an
  intermittent whole-process stall and deferred to Phase 13 by the owner. Full local gate
  4939 passed / 6 skipped / 178 deselected. Exact Check Windows 134619827268 (4930 / 15),
  Ubuntu 134619827471 (4931 / 14): 4945 selected; Integration not triggered (gui/tests/docs
  only). Check ZIPs coverage.xml only. Next P5-T07e; c, T07 and HC1 remain open.
- 2026-11-18 `P5-T07d2` Joined editor preparation and dispatch ownership (`89b1190`).
  `LaunchController.prepare_editors`/`open_editor` run on the existing ctstudio-launch
  worker (no new executor), never overlapping Blender/folder/assign/outside-edit work.
  Dispatch re-reads settings via `open_saved`; only the latest delivered successful
  preparation for the identical project/root/manifest and an offered choice authorises an
  open (stale/foreign/unoffered: ProjectError, nothing starts; busy: False). New, failed
  preparations and successful shutdown retire it; a missing document never reaches Blender.
  18 new tests incl. a real child with settings changed after preparation and damaged
  settings; 15/15 assertion mutants; independent APPROVE after one NEEDS_REVISION (two test
  gaps, one fall-through, fixed test-first). Gate 4915 passed / 6 skipped / 178 deselected
  after one TD-018-class idle-wait failure in an untouched test. Exact Check Windows
  134413060216 (4906 / 15), Ubuntu 134413059754 (4907 / 14): 4921 selected; Integration not
  triggered (gui/tests/docs only). Check ZIPs coverage.xml only. d3 risk: route editor
  results on `editor_action` before `describe_launch`. Next P5-T07d3; d, c, T07, HC1 open.
- 2026-11-17 `P5-T07d1` Immutable editor-choice preparation boundary (`2efa2bd`).
  Blocking read-only service prepares immutable document-compatible built-in and explicit
  custom choices from freshly read settings: saved order, namespace separation, exact sibling
  course.kcl eligibility, damaged settings fail closed, no launch or settings write. 68 new /
  772 combined and locked Unicode-install cases; seven all-primary assertion controls; seven
  files strictly typed per Windows/Linux; independent exact-code APPROVE on a 608-file snapshot.
  Earlier Application Control refusals were resolved by the owner switching Smart App Control
  off. Two full gates stopped at 1200 s on a rare existing Qt/GIL deadlock; the owner shelved
  it to Phase 13 as TD-017 (diagnostics local-only). Full local gate then 4897 passed / 6
  skipped / 178 deselected. Exact Check Windows 133995303457 (4888 passed / 15 skipped), Ubuntu
  133995303062 (4889 / 14): 4903 selected; Integration Windows 133995303124 (128/21 expected)
  and Ubuntu 133995303601 (132/17 expected). Both Check ZIPs contain coverage.xml only. Next
  P5-T07d2; d, c, T07 and HC1 remain open.
- 2026-11-16 `P5-T07c3c2` Saved-choice process acceptance and combined dispatch review (`fd8b690`).
  Tests over unchanged production drive explicit built-in/custom native and synthetic-Wine
  choices through real helpers/children. Two fresh requests change executable/launcher/prefix/
  tokens, with separate project/document folders, exact argv/cwd/WINEPREFIX, independent
  launch/writer PIDs, original options/warnings and unchanged input/settings bytes.
  Post-success refusals passively observe real runner entry without replacing the runner;
  a no-receipt hidden-start control exposed the earlier receipt-only observation gap.
  895 combined/locked Unicode-install cases (19 new), all 17 original requirements mapped to
  actual passing collection; 11 parent plus 7 distinct independent assertion-only controls,
  38 independent adversarial cases and strict 4 actual files per Windows/Linux target.
  Immutable 603-file APPROVE, all 499 legacy source/test files unchanged. First reviewer
  stopped on a provider limit without a verdict; completing review independently executed
  its checks. Retained reviewer PE32/PE32+ fixture-oracle failure was not a product defect.
  Full local 4829 passed / 6 skipped / 178 deselected. Exact Check Windows 133041023051
  (4820 passed / 15 skipped), Ubuntu 133041023437 (4821 passed / 14 skipped): 4835 selected.
  Both actual Check ZIPs contain coverage.xml only. Test/docs-only Integration not applicable:
  unchanged approved production and no workflow-filter match. Individual job-log redirects
  failed DNS twice; the official run-log archive supplied actual totals without job reruns.
  First combined run's two existing Windows Application Control refusals are retained;
  three unchanged fresh affected-file passes and later green checks are nonreproduction,
  not a policy/cause repair. First closeout gate: 4828 passed / 1 failed / 6 skipped;
  Windows Application Control refused a generated native RiiStudio test program. The exact
  failure and initial document freeze are retained. Three fresh unchanged affected-file
  processes passed 4 cases each; no policy repair or security changes are established.
  Second closeout gate: 4827 passed / 2 failed / 6 skipped / 178 deselected, with explicit
  policy refusals in two existing CLI Blender test launches. Three fresh unchanged combined
  CLI/diagnostic processes passed 9 cases each; original failures and second freeze retained.
  The diagnostic ordering exposed refusals before socket waits. No cause or repair is proved;
  only one final full closeout attempt follows those fixed probes, not an unbounded retry.
  No security-log read, security change or weakened acceptance.
  Combined execution and independent review establish original c3/b/c3c dispatch criteria;
  close those three dispatch parents with this leaf only. c/T07/d/e/f/g/HC1 remain open.
  Synthetic dispatch/conversion is not actual Wine/editor loading/save or desktop/UI evidence.
  No game data/fonts/screenshots uploaded; next P5-T07d.
  Separate closeout verification is required before final delivery.
- 2026-11-16 `P5-T07c3c1` Fresh saved-choice routing boundary (`3a9370d`).
  Explicit built-in/custom choices reload settings per request and forward exact saved values
  to existing native/Wine owners; no namespace fallback, settings writes, UI or new executor.
  Receipts, defaults, warnings and exception/cause/interrupt identity retained; native launches
  ignore unused Wine metadata. 876 focused/locked Unicode-install cases (100 new),
  47 independent routing boundaries, 15 routing + 2 diagnostic parent assertion controls,
  6 routing + 2 diagnostic independent controls; strict 9 actual files per target.
  Original 597-file routing APPROVE plus separately approved immutability assertion delta;
  final 598-file snapshot unchanged and diagnostic APPROVE (107 cases); 490 legacy files
  unchanged, existing CLI test has only a status/stderr assertion before the socket wait.
  Full local 4810 passed / 6 skipped / 178 deselected. Check Windows 132986660304, Ubuntu
  132986660341 (4816 selected); Integration Windows 132986659610, Ubuntu 132986659851.
  Both actual Check ZIPs coverage.xml only. Initial gate's native viewer policy block and
  next gate's CLI connection timeout are retained; three fresh affected-file passes and
  exact retained fake handshake replay are nonreproduction, not security/root-cause repairs.
  Test-first diagnostic ordering now exposes a refused CLI before waiting; original timeout
  cause remains unproven. No security-log read ran or was retried; no security/test weakening.
  Failed classifier and equivalent stderr-message control experiments retained, not counted.
  Real-process saved-choice/combined original criteria remain P5-T07c3c2; b/c3c/c3/c/T07 and
  d/e/f/g/HC1 remain open. No real Wine/editor loading/save claim. Separate closeout gate,
  exact Check and actual artifact/clean remote readback are required before final delivery.
- 2026-11-16 `P5-T07c3b2` Custom Wine placeholders and dispatch integration (`36953fa`).
  `open_custom` takes optional explicit `wine_executable`/`wine_prefix`; only a canonical
  Linux `.exe` takes the Wine route and needs both (no discovery); native routes ignore them.
  Only referenced file/dir/project values are converted (once per value per request);
  literals, escaped braces, empty specs/tokens and metacharacters unchanged. Checks run before
  helpers and again before b1's complete-argv Wine owner starts the editor.
  769 focused/fresh locked Unicode-install cases (125 new, original b criteria rerun),
  38 independent boundaries incl. two real synthetic-Wine requests with a separate project
  folder, 25 parent/8 independent assertion-caught source faults; strict 7 actual files per
  target. Immutable 590-file APPROVE (first reviewer stopped on a usage limit, no verdict).
  Parent test-only fix: process-proof helper polls the atomic receipt (Event-gated RED/GREEN).
  Full local 4710 passed / 6 skipped / 178 deselected. Check Windows 132824771366, Ubuntu
  132824771581 (4716 selected); Integration Windows 132824771149, Ubuntu 132824770939.
  Both actual Check ZIPs coverage.xml only. Synthetic process/conversion evidence only; no
  actual Wine/editor loading/save claim. Parent b closure undecided; c3c, c3/c/T07, HC1 open.
- 2026-11-15 `P5-T07c3b1` Checked complete-argument Wine launch boundary (`5a139bf`).
  Fresh canonical Wine/PE/prefix validation, including missing/damaged x86-prefix refusals;
  complete opaque tokens, exact cwd/environment/watch and shared detached startup/errors.
  Inspection causes/interrupts retained; unclassified startup errors no longer self-chain.
  Two actual synthetic Wine processes/atomic receipts preserve independent launch/writer
  PIDs, argv/cwd/environment and input bytes; no actual Wine/editor loading/save claim.
  644 focused/fresh locked Unicode-install cases (68 new), 45 independent boundaries,
  18 parent/10 independent assertion-caught source faults; strict 2 actual files per target.
  Immutable 585-file APPROVE; 484 legacy source/test files unchanged.
  Full local 4585 passed / 6 skipped / 178 deselected. Check Windows 132802695214,
  Ubuntu 132802694992 (4591 selected); Integration Windows 132802695248, Ubuntu 132802694997.
  Existing real-Wiimm archive dispatch executed both OSes; both actual Check ZIPs coverage.xml only.
  API-absence RED is not behavior proof; failed worker HTTP429 supplied no implementation/approval.
  First review's registry-stat cause loss was reproduced (three public entrypoints), fixed with
  explicit stat and re-reviewed on corrected bytes; rejected proof retained, denied command not retried.
  First corrected full gate: 4584 passed/1 failed/6 skipped/178 deselected; existing forced-build
  course.kmp staging reported Access is denied. A fresh case reproduced it; two fixed six-process
  case/file campaigns (with/without observation) subsequently passed unchanged source. Original
  logs/project and sole full-gate rerun retained; no syscall/handle owner/cause/repair established.
  No security/test weakening. Later green checks are nonreproduction, not a demonstrated fix.
  No game data/fonts/screenshots uploaded. b2/c3c, b/c3/c/T07, d/e/f/g and HC1 remain open;
  next P5-T07c3b2. Separate closeout gate/exact Check/artifact readback required before delivery.
  Final closeout bc90de7 passed its separate 4585/6/178 local gate and exact Check Windows
  132808035553 / Ubuntu 132808035336 (4591 selected), with actual coverage-only Check ZIPs
  and clean matching main verified. P5-T07c3b1 is complete; the build-copy denial is not repaired.
- 2026-11-15 `P5-T07c3a` Native custom-editor dispatch (`231180e`).
  Explicit supplied CustomTool keeps canonical file/directory/project substitutions and each
  Unicode/space/empty/metacharacter token intact through the existing detached process owner.
  Fresh regular-file/project-directory checks, typed causes/interrupt/runner identity and
  Linux .exe refusal; no discovery, settings load/write, Wine startup, built-in options or UI.
  Two actual fake-editor launches/atomic receipts retain independent launch/writer PIDs and
  unchanged user bytes; launch-only, not editor loading/save. 544 focused/fresh locked Unicode
  install cases (62 new), 22 independent boundaries, 15 parent/6 independent assertion
  source faults; strict 2 actual files per target. Immutable 584-file review APPROVE;
  483 legacy source/test files match snapshot/live, inherited Git EOL-only differences audited.
  Full local 4517 passed / 6 skipped / 178 deselected. Exact Check Windows 132613173743,
  Ubuntu 132613173500 (4523 selected); Integration Windows 132613173671, Ubuntu 132613173357,
  including existing real-Wiimm synthetic archive dispatch. Both Check ZIPs coverage.xml only;
  no private game data/fonts/screenshots uploaded. API-absence and initial origin-env/Git-path/
  mutation-basetemp harness failures retained, not behavioral proof or product repairs.
  c3/c/b/T07, d/e/f/g and HC1 remain open. Next P5-T07c3b; real Wine/editor loading unmeasured.
- 2026-11-15 `P5-T07c2` Machine-specific Wine-prefix preferences (`80b22b5`).
  Per-editor copied metadata/update/reset, strict damaged-record refusal before save writes,
  independent choices and nested extension isolation; unknown settings, native defaults,
  custom tools, constructor and byte-exact backups preserved. Relative/missing prefix choices
  remain metadata: no resolve/stat/discovery/architecture/Wine/launch/UI delivered.
  390 focused/fresh locked Unicode-install cases (155 new); 29 independent checks,
  14 parent/5 independent primary-assertion source faults; strict3 actual files/target.
  Immutable 582-file review APPROVE. Full local 4455 passed / 6 skipped / 178 deselected.
  Check (ubuntu-latest) job 132588687714; Check (windows-latest) job 132588689471; selected 4461; both
  actual CI ZIPs coverage.xml only. Pure settings Integration not applicable; no real Wine claim.
  Implementation worker exit1 hit its tool limit, not a product result; final legacy/post-format
  and strengthened nested-copy checks were parent-completed. Original Windows path-separator
  oracle failure retained/corrected without source repair; API-absence RED not credited.
  Initial review HTTP429 before execution is not approval; alternate fresh-context reviewer
  supplied the independent proof. Its first CRLF-versus-Git-LF preflight failure is retained;
  exact snapshot/live legacy bytes and empty baseline legacy Git diff were separately verified.
  Initial Ubuntu Check 132579884831 hit pytest's unchanged1200s limit in existing canonical
  recovery GUI construction (none/KeyboardInterrupt/lock/absolute). One60s trace shows main
  signal connection and watcher path resolution; neither a persistent frame nor cause proved.
  GUI/watch/tests/lockfile unchanged from last green; runner/image match. Windows3 fresh cases,
  file48 and GUI predecessor1135 pass without source changes; not a fix or Linux proof.
  Sole same-SHA Ubuntu rerun passes; original failure retained, cause unexplained, no repair claim.
  c/c3/b/T07 and d/e/f/HC1 remain open; next P5-T07c3. No game data/fonts/screenshots uploaded.
  Final closeout 793d1e1 passed its separate full local 4455/6/178 gate and exact Check
  Windows 132593939707 / Ubuntu 132593940311 (4461 selected); actual ZIPs coverage.xml only,
  clean matching local/remote main verified. P5-T07c2 is complete; original timeout unexplained.
- 2026-11-14 `P5-T07c1` Validated custom-tool machine preferences (`7d65fa4`).
  Reuses CustomTool for copied machine-only executable/argv records; recognized damage refuses
  load/projection/update/save before writes or backups. Unknown fields, raw user backups,
  constructor and built-in settings preserved; no custom launch/default/Wine/UI delivered.
  226 focused/final locked Unicode-install cases, 140 new; 48 independent
  behavior probes plus origin; 12 parent/10 independent final source controls assertion-caught.
  Strict 3 actual files per Windows/Linux target; unchanged 580-file original/final snapshots,
  implementation and additive test/doc delta APPROVE. Full local 4300 passed / 6 skipped / 178 deselected.
  Check (ubuntu-latest) job 132430530530; Check (windows-latest) job 132430530706; selected 4306, both actual
  CI ZIPs coverage.xml only. Integration not applicable: pure settings, no matching workflow paths.
  Original reviewer 47-case run retained (46 passed/1 false empty-spec expectation); corrected
  49 checks green. Base CustomTool unchanged; safe empty-spec spellings characterized,
  not repaired. Initial global-stat test-harness crash and test typing errors retained;
  API-absence RED not credited. No game data/fonts/screenshots uploaded.
  c/T07 remain open for c2/c3 and original d/e/f/HC1; next P5-T07c2.
  Final closeout bdc3609 independently passed its full local 4300/6/178 gate and exact
  Check Windows 132435861368 / Ubuntu 132435861579 (4306 selected), both actual ZIPs
  coverage.xml only; clean matching local/remote main verified. P5-T07c1 is complete.
- 2026-11-14 `P5-T07b2` Measured SZS dispatch (`bd7398b`).
  BrawlCrate/RiiStudio accept .szs through existing native/Wine arguments; .brres order,
  path-first/options-after, warnings and launch-only receipts retained. CLI help/selection
  names SZS without claiming loading. Public parser typing avoids private argparse types.
  24 new unit / 122 focused + 2 real-Wiimm synthetic archive/two-process integration cases;
  missing document/editor/prefix refusals and unchanged bytes. Six assertion source controls,
  independent APPROVE with four controls and 19 boundaries on unchanged 578-file snapshot.
  Strict 7 actual files per Windows/Linux target; 122 fresh locked Unicode-install cases
  plus 11 gate self-tests. Reproduced nested Vulture failure corrected with documented
  whitelist entry for the required parser Protocol help= keyword, without lowering checks;
  final metadata delta separately reviewed. Provider-limited review attempts were not approvals.
  Two intentional legacy expectation updates; other 87 assertion ASTs preserved.
  Initial full gate collection error was a duplicate module basename; byte-identical
  integration rename fixed it, with the original failed run retained.
  Native pinned adapter launches/owned windows measured, not loading/save or human HC1;
  Linux/Wine SZS loading remains unmeasured. Local full gate 4160/6/178; exact code
  Check + Integration both OSes passed, selected 4166; new integration cases ran on both,
  actual Check ZIPs coverage.xml only. Closeout has its own exact Check/artifact requirement.
  First local documentation-closeout gate: 111 failed / 4049 passed / 6 skipped, with
  Windows Application Control WinError 4551 blocking synthetic fake wszst.exe. Full log
  retained. test_fake_wiimm.py then passed in three fresh processes (144 cases each),
  without code/test/security changes. Original block is not a demonstrated repair;
  why the policy result differed is unknown. The subsequent unchanged full gate passed
  4160/6/178. Final closeout 72b4c6f passed exact Windows/Ubuntu Check, selected 4166,
  both actual artifacts coverage.xml only; clean matching local/remote main verified.
  P5-T07b2 is complete; the original policy inconsistency remains unexplained.
  P5-T07b and P5-T07 remain open: before-offering collision/worker/menu proof still T07d/e;
  HC1 original requirement retained. Next P5-T07c. No game data/fonts/screenshots uploaded.
- 2026-11-14 `P5-T07b1` Exact Lorenzi collision prerequisite (`38d0fab`).
  Literal lowercase regular sibling course.kcl required before discovery/Wine/dispatch;
  actionable typed inspection errors, no working-directory fallback or user writes.
  27 new / 91 focused + 8 independent boundary cases; two real fake-editor dispatches with
  distinct launcher/writer PIDs, exact Unicode argv/cwd and unchanged KMP/KCL bytes. Existing
  36 legacy assertion ASTs preserved, including reachable missing-Wine-prefix coverage.
  Six primary-assertion source controls caught; reviewer independently repeated three,
  APPROVE with no findings on an unchanged 576-file snapshot. Strict six actual files per
  Windows/Linux target; 91 fresh locked Unicode-install cases. Native synthetic Lorenzi
  launch passed; no loaded/save/round-trip or collision-content-validation claim.
  Full local gate 4136 passed / 6 existing skips / 176 deselected; exact code Check and
  Integration Windows/Ubuntu green, selected 4142; both actual Check ZIPs coverage.xml only.
  SZS Windows capability measured with synthetic input, not yet adapter support; Linux/Wine
  SZS loading unmeasured. No screenshots/fonts/game data uploaded. b/T07 remain open;
  next P5-T07b2, menu/worker eligibility still T07d/e. Final closeout 47fb5f0 passed its
  full local gate and exact Windows/Ubuntu Check, selected 4142, coverage-only actual ZIPs;
  clean local/remote main verified. P5-T07b1 is complete.
- 2026-11-14 `P5-T07a` Built-in editor catalogue and saved preferences (`d5a5164`).
  Immutable defaults, preferred-first/reset projections and persisted machine settings; damaged
  recognized preferences rejected at load and before save writes/backups. Existing constructor,
  unknown settings/preferences, tool paths and exact backup bytes preserved. No dispatch or UI.
  Tests-first evidence: 1 defaults, 25 projection and 24 persistence assertion failures; initial
  missing-module collection and missing-method failure are not behavioral mutation evidence.
  Final 150 focused cases; six source controls assertion-caught with no errors; strict three-file
  Windows/Linux typing/budgets. Independent APPROVE on 574 unchanged files: 76 settings cases,
  39 additional boundary cases and all six independent controls. Fresh locked Unicode install 76.
  Full local gate 4109 passed / 6 existing skips / 176 deselected; exact code Check both OSes
  selected 4115; actual Check artifacts coverage.xml only. Integration not applicable: pure
  settings/catalogue, no adapter/runtime changes and no matching workflow paths.
  Parent P5-T07 remains open; .szs is catalogue intent only. Next P5-T07b; later custom/Wine,
  joined ownership, menus, controls and original acceptance retained. No game data uploaded.
  Required closeout c6f175b Windows job 131990126837 timed out at 1200 seconds; Ubuntu passed.
  Captured case supported-mode spec0/auto: main thread in dialog.open, worker resolving root,
  watcher preparing paths. This narrows location, not root cause. Nine bounded local probes,
  including the 510-case prefix, did not reproduce it; real watchers retained, no leaked dialogs
  in invalid cases. Matching runner/code/lockfile; no demonstrated repair. Original log preserved.
  One controlled same-SHA Windows rerun passed: job 132009094664 4100/15; Ubuntu job
  132009097315 4101/14; 4115 selected, both actual ZIPs coverage.xml only. Cause stays unknown,
  not a known host flake or a fix. Re-close this leaf only, keeping parent P5-T07 open.
  Final closeout 5cbf183: local 4109/6/176; exact Check Windows 4100/15 and Ubuntu 4101/14,
  4115 selected; actual ZIPs coverage.xml only, clean local/remote main verified. Complete.
- 2026-11-14 `P5-T06c2b2c2b` Final original-acceptance closeout (`872b1cc`).
  Original canonical/lifecycle implementation d610b26 remains unchanged: 48 post-write fault
  cases and two real watcher switch/native-close cases; all 25 original criterion groups
  mapped to executed assertions, six assertion-caught source controls, independent APPROVE.
  Ubuntu closeout 03c8008 exposed a separate fake-editor empty JSON receipt race. Repair
  8e5d688 closes a temporary receipt before atomic publication, preserving exact launch/text/
  argv/cwd checks and original polling bounds. Real gated detached-writer RED/GREEN and
  independent APPROVE: seven CLI cases and one assertion-caught publication-omission control.
  Windows Check at 8e5d688 then hit the existing 1200-second suite limit; cause remains unknown.
  Diagnostics 872b1cc retain partial stdout/stderr, verbose case progress and 60-second
  thread dumps, without changing selection/limits. Real blocked-child and pytest stack probes,
  20 focused cases including all 11 original nested-gate contracts; four assertion-caught
  omission controls plus independent stderr control; independent APPROVE on 572 immutable files.
  Coverage-argument extraction/stdout type annotation preserve behavior within strict budgets.
  Final mapped selection 546 passed in 33 files; fresh locked Unicode installation
  77 passed. Strict Windows/Linux checked all five relevant Python files, no errors.
  Full local gate 4,056 passed / 6 existing skips / 176 deselected.
  Exact Check Windows 4047/15, Ubuntu 4048/14 (4,062 selected).
  Synthetic recording triggered Integration: Windows 126/21, Ubuntu 130/17;
  all skips expected, zero failures. Exact remote workflow and actual Check ZIPs coverage.xml only.
  Diagnostics CI did not reproduce the hang; this is not proof its cause was found or fixed.
  Earlier Windows/Ubuntu timeout logs retained. No product sources changed; no acceptance waiver.
  Re-close this leaf and eligible P5-T06 parents; next P5-T07. P7 capture remains deferred,
  Linux desktop appearance nonblocking/unverified; no game data, screenshots or fonts uploaded.
  Documentation closeout still requires its own exact CI and remote read-back before delivery.
- 2026-11-13 `P5-T06c2b2c2b` Canonical recovery and real watcher lifecycle closure (`d610b26`).
  Added 48 real-watcher/native Lock/confirmed Discard post-write canonical-fault cases:
  relative/absolute roots, ordinary/interrupt resolution faults and no/action/native-start/both
  primary errors. Exact errors and saved/manual/backup bytes, worker-only resolution, no reader
  after resolution failure, unchanged memory, retained actual writer lock, refusal and editable
  reopen checked. Single primary-result slot preserves native-start error; action error is
  independently test-recorded, not an invented third result channel. Two real-backend lifecycle
  cases prove actual adoption/current edits/native close, exact Thread joins and real locks;
  adoption stops asynchronously, the test joins retired watchers. Synthetic obsolete callbacks
  are explicitly injected; neither public bridge signals nor replacement/closed view may change.
  No production change. Green-first acceptance proven by 6/6 assertion-caught source controls
  in the new suites, no error-node catches. Independent APPROVE: 519 mapped cases across
  25 original criterion groups, three independent controls and 570 immutable files.
  Strict Windows/Linux each checks both final Python files; budgets pass. Fresh locked Unicode-
  path install: 50 final cases pass. Full tool-free gate: 4,046 passed, 6 existing skips,
  176 deselected. Exact Check Windows 4037/15, Ubuntu 4038/14
  (4,052 selected); exact remote workflow and both actual ZIPs coverage.xml only.
  Integration not triggered: tests/docs only, no adapter/build changes. P5_T06_ACCEPTANCE.md
  retains exact evidence boundaries and prior unexplained full-suite timeouts, not a claimed fix.
  All original P5-T06 criteria have executed coverage. Original implementation evidence is
  retained, but c2b2c2b and parent closure are reopened after required closeout CI exposed
  a CLI fake-editor receipt race. Keep & capture stays P7; Linux native desktop appearance
  remains explicitly unverified/nonblocking. No game data, screenshots or fonts uploaded.
  Next P5-T07; closeout commit still requires its own exact CI/read-back.
- 2026-11-13 `P5-T06c2b2c2a` Real-watcher native-action failure matrix (`dac5481`).
  Sixteen real watcher -> actual stage edit -> mounted native Lock/confirmed Discard cases
  cover creation failure, actual stale-manifest refusal, post-write errors, independent saved-
  read failure, same/replaced-memory post-write rebind and native acknowledgement uncertainty.
  Exact Unicode/comment saved bytes, actual manual files/backups, independent error identities,
  UI delivery after worker join, honest requested-card outcomes, retained real writer lock,
  write refusal and editable close/reopen all checked. No production change was needed.
  Green-first tests proven by 8/8 assertion-caught source controls in the new suite,
  zero error-node catches. Independent APPROVE: 16 new + 147 focused cases,
  three independent source controls, 568 immutable snapshot files and matching live hashes.
  Parent original selection 453 passes; combined final acceptance 469 passes. Strict
  Windows/Linux each checks both touched Python files, all budgets pass; fresh locked Unicode-
  path install passes 16 real failure-flow cases. Full tool-free gate: 3,996 passed,
  6 existing skips, 176 deselected. Exact Check Windows 3987/15,
  Ubuntu 3988/14 (4,002 selected), exact remote workflow and both actual
  ZIPs coverage.xml only. Integration not triggered: tests/docs only, no adapter/build changes.
  Acceptance map: docs/reviews/P5_T06_ACCEPTANCE.md. G01's new full-flow matrix is verified;
  G02 canonical-resolution faults and G03 real watcher switch/close remain c2b's responsibility.
  All P5-T06 parents stay open; Linux desktop appearance unverified. No game data/screenshots/
  fonts committed or uploaded. Next P5-T06c2b2c2b, not P5-T07 yet.
- 2026-11-13 `P5-T06c2b2c1` Whole-dashboard outside-edit presentation and guide (`5d5a443`).
  Sixteen actual MainWindow Lock/native-confirmed Discard cases cover 720x480 and 1280x1000,
  light/dark proxy palettes, normal and 150%-font/120%-stretch layouts; populated cards,
  header/footer, zero horizontal scrolling, complete button labels and Tab reachability.
  Real gated worker, busy sibling guards, joined publication and exact saved files/backups
  checked; working and requested-card outcomes captured and locally inspected. Long backup
  paths intentionally bounded with complete tooltip/accessibility details. User guide explains
  native choices, Cancel, backups, keyboard access, uncertainty and read-only recovery;
  start()/False docstring clarified, behavior AST unchanged. No production geometry fix needed.
  A no-wrap source control exposed a vacuous negative height requirement; exactly two added
  assertions independently reviewed, retaining every original geometry condition.
  Independent APPROVE: 156 focused cases, four assertion-caught controls, immutable 565 files.
  Parent 136 focused cases; 5/5 source controls assertion-caught by the new visual tests;
  strict Windows/Linux each checks all four touched Python files with passing budgets.
  Fresh locked Unicode-path environment: 58 cases pass, including final reviewed assertions.
  Full tool-free gate: 3,980 passed / 6 existing skips / 176 deselected. Exact Check Windows
  3971/15, Ubuntu 3972/14 (3,986 selected).
  Integration not triggered: docs/tests and a docstring only; no adapter/build behavior change.
  Exact remote workflow and both actual ZIPs coverage.xml only. No screenshots/fonts/game
  data committed or uploaded. Local offscreen visual proxies are not Linux desktop proof;
  Linux desktop appearance remains unverified. Next c2b2c2 retains final real-watcher failure,
  recovery/stale matrix and every original parent criterion; all P5-T06 parents remain open.
- 2026-11-13 `P5-T06c2b2b` Mount and route outside-edit controls (`d70a533`).
  Mounted signal-only native Lock/confirmed Discard choices on edited generated cards;
  explicit read-only/check/status/build/edit/launch/pending eligibility, per-card activity and
  honest results through the existing joined owner. Revalidate captured root/manifest after
  modal approval, refresh context after assignment, reject foreign completions and synchronous
  duplicate dispatch. False native-start acknowledgement is not cancellation or rollback.
  Behavioral RED found rebind dropping mandatory saved-state recovery: joined results now
  publish the actual snapshot or protect stale live state read-only while retaining its lock.
  Real synthetic watcher-to-button Lock/Discard/Cancel and offscreen Tab/Space paths pass;
  keyboard fixture now proves the target starts offscreen, rather than demanding needless
  scrolling. Older card height/button-count contracts explicitly include the new panel while
  retaining width/path-copy/status-fit and disabled-edit focus checks. Full local gate
  3,922 passed / 6 existing skips; strict Windows/Linux each
  checks all 11 touched Python files, all budgets pass.
  Independent APPROVE: 349 focused and
  18 adversarial cases, 3 assertion-caught controls,
  immutable 562 files. Separately reviewed assertion-only layout-mount delta:
  14 cases pass. Initial unmount control survived; the strengthened Qt layout
  assertion catches it. Invalid-action control first raised KeyError rather than an assertion:
  a later parent-audited test-only outcome assertion preserves every original refusal check;
  approved/final hashes stay distinct, source unchanged. Final full parent campaign
  33/33 is assertion-caught; 91 final focused cases pass.
  Fresh locked space/non-ASCII install: 6 real button/keyboard/rebind recovery cases pass.
  Local light/dark mounted-card render samples inspected, not whole-dashboard or Linux evidence.
  Exact Check Windows 3913/15, Ubuntu
  3914/14 (3,928 selected); Integration not triggered for GUI-only changes.
  Exact remote workflow and both actual ZIPs coverage.xml only. No game data/screenshots/fonts
  committed or uploaded. P5-T06c2b2c retains full-dashboard visuals, user guide and original
  acceptance; every P5-T06 parent remains open. Linux desktop appearance remains unverified.
- 2026-11-13 `P5-T06c2b2a` Publish joined outside-edit saved state (`a5e1b26`).
  Joined Lock/Discard results publish the actual worker-read snapshot, including after native
  startup/action faults; current project/root/captured identity guards retain stale live state.
  Rebind header/cards/watch plans, invalidate obsolete status checks, retain honest outcomes.
  Unsafe recovery makes all writers read-only without releasing the real project lock; close
  and reopen reads fresh state. Requests that never ran are not unnecessarily made read-only.
  Review found relative roots falsely quarantined: behavioral RED/GREEN and worker-only
  independent canonical provenance fix preserve raw ownership guards and foreign-root refusal.
  33 focused dashboard cases; strict Windows/Linux typing checks all 5 Python files,
  all budgets pass. Independent re-review: 198 passed (7 unchanged original probes and
  50 new thread/fault cases), 3 assertion-caught source controls. Final test-only refusal
  assertion rewrite preserves error type/message acceptance; exact delta reviewed and full
  campaign rerun. Parent campaign 26/26 assertion-caught, no error-node catches.
  Fresh locked space/non-ASCII install: real joined
  Lock/Discard and read-failure write protection; local light/dark outcome screenshots inspected.
  Full gate 3,864 passed / 6 existing skips; exact Check Windows
  3855/15, Ubuntu 3856/14 (3,870 selected).
  Integration not triggered: no adapter/build/validation change. Exact remote workflow and
  both actual ZIPs coverage.xml only. No game data, screenshots or fonts committed/uploaded.
  No new controls mounted yet: c2b2b next, c2b2c retains full dashboard visuals/user guide and
  original end-to-end acceptance. All P5-T06 parents remain open; Linux desktop unverified.
- 2026-11-12 `P5-T06c2b1` Joined saved-state recovery (`7919540`).
  Every Lock/Discard attempt reads a stable saved-manifest snapshot on the same joined worker;
  saved bytes and a separate recovery error survive action/native-start faults without changing
  the live project. Original error identity, ownership and stale-delivery guards are retained.
  RED/GREEN: real actions, native bootstrap faults and read interrupts. 206 focused tests;
  independent APPROVE: 20 new adversarial cases plus origin assertion, 59 focused and 3
  assertion-caught controls. Parent campaign: 15/15 assertion-caught, no error-node catches.
  Initial Ubuntu CI exposed an inherited watcher-test registration race. A forced-order
  RED/GREEN probe and independent review fixed only directory setup, preserving both original
  assertions; 3 repair/filter controls are assertion-caught, production watcher unchanged.
  Strict Windows/Linux typing checks all 3 touched Python files; budgets pass. Fresh locked
  space/non-ASCII install: real joined Lock/Discard, exact saved bytes, no live publication.
  Full gate: 3,831 passed / 6 existing skips. Exact Check: Windows 3822/15, Ubuntu
  3823/14 (3,837 selected). Integration not triggered: GUI-only data plumbing, no tool change.
  Exact remote workflow and both actual artifact ZIPs verified coverage.xml only. No game data,
  screenshots or fonts committed/uploaded. No layout changes or new application controls;
  c2b2 retains mounting, recovery-failure gating and all original full GUI/user-guide acceptance.
  Review's inherited start()/False documentation clarification is carried into c2b2; Linux
  desktop pixels remain unverified, not established by hosted checks.
- 2026-11-12 `P5-T06c2a` Outside-edit banner presentation (`99268e8`). Signal-only native
  Lock/Discard widget: explicit eligibility, Cancel-default/escape/close confirmation, modal
  re-entry and generation guards, owner-driven progress, bounded plain-text outcomes with full
  accessible details, and complete reset. No disk/project/worker ownership; not mounted yet.
  Review exposed construction-only font caps; grow/shrink RED tests and FontChange fix pass.
  Independent re-review APPROVE: 52 focused tests, 11 original probes, 2 font-cause cases and
  3 assertion-caught controls. Main campaign: 35/35 assertion-caught; strict Windows/Linux
  typing checks all 3 touched Python files; budgets pass. Fresh locked install under a space /
  non-ASCII path passed a real Qt request/progress/reset smoke. Full gate: 3,785 passed / 6 existing
  skips. Exact Check: Windows 3,776/15, Ubuntu 3,777/14 (3,791 selected).
  Integration not triggered: presentation-only change. Remote workflow and both real artifact
  ZIPs verified coverage.xml only. Local light/dark widget sheets inspected at normal/150%
  fonts and 120% stretch; no screenshots/font binaries/game content committed or uploaded.
  C2b retains mounting, joined results, saved-state recovery and original full GUI acceptance;
  no new user-facing actions are exposed in c2a. Linux-desktop pixels remain unverified.
- 2026-11-12 `P5-T06c1` Joined outside-edit requests (`3377d56`). Lock/Discard run on
  the existing joined launch worker with memory-only service eligibility; captured results
  identify the action/part/project/root/manifest and retain the original error. The worker
  never publishes a saved manifest. Review found 3 inherited ownership faults (ambiguous
  native startup, replacement during idle callbacks, invalidated completion); fixed tests-first,
  re-review APPROVE: 20 original probes and 154 focused tests. Startup uncertainty retains
  the writer lock until join; it does not promise rollback. 34/34 assertion-only mutants
  (32 ownership/routing, 2 CI-upload), strict 10-file Windows/Linux typing and all budgets pass.
  Full final gate: 3,733 passed / 6 skipped. Exact CI Check: Windows 3,724/15, Ubuntu
  3,725/14 (3,739 selected). Integration not triggered: no real-tool/build/validation
  changes. CI now uploads coverage only, honoring local-only screenshots; exact remote YAML
  and both actual artifact ZIPs verified coverage.xml only. Final safety review APPROVE,
  4 workflow tests. No new visible controls or screenshots in c1; banner/confirmation,
  uncertain-start saved-state refresh, full watcher-to-card acceptance and user guide are c2.
  No copyrighted assets, fonts or screenshots committed or uploaded by this change.
- 2026-11-12 `P5-T06b` Lock as manual and Discard with backup, core (`c4e0488`).
  `core/components/edited.py`: `lock_as_manual` copies the edited output into `files/`
  (through `assign.copy_into_files`, backing up a different copy) and switches the part to
  manual; `discard_edit` moves it in one rename into `.ctstudio/backups/<UTC time>/`, so the
  next build remakes it without a second backup. Both refuse, changing nothing, unless the
  project is editable, the part is made by CT Studio and not manual, ctstudio.toml is
  unchanged and the output really was edited; each message says what was not done. Review:
  4 minor findings (unclear messages, empty folders left after a failed discard), fixed
  tests-first. 44/44 assertion-only mutants; strict 10-file Windows/Linux typing. Gate:
  3,671 passed / 6 skipped. Exact CI Check: Windows 3,662/15, Ubuntu 3,663/14 (3,677
  selected). Integration not triggered. Core only (no screens): GUI and user guide are
  P5-T06c. No copyrighted data committed.
- 2026-11-12 `P5-T06a` Project watcher and live status refresh (`097a204`). P5-T06 split
  into T06a/T06b/T06c (174 tasks). `core/project/watch.py` watches the project folder and the
  folders of outside `.blend`/supplied files (watchfiles, two daemon threads); output,
  `.ctstudio/` state and Blender backups ignored; an outside folder that goes and returns is
  re-watched; a gone project folder or unasked end is reported and stops the whole watcher.
  `gui/watcher_bridge.py` brings changes to the UI thread; a change starts a status check (not
  during a build), so an edited generated file shows "edited outside CT Studio" within 2 s;
  the dashboard has its own watching notice; Refresh retries. Review found a half-dead
  watcher kept, outside folders never re-watched and a stuck check; fixed tests-first,
  re-review no blockers. 73/73 assertion-only mutants; strict 13-file Windows/Linux typing;
  light/dark screenshots inspected. Gate: 3,608 passed / 6 skipped. Exact CI Check: Windows
  3,599/15, Ubuntu 3,600/14 (3,614 selected). Integration not triggered (no tool, build or
  validation files changed). User/architecture docs updated; no copyrighted data committed.
- 2026-11-11 `P5-T05b` Issues panel (GUI) (`7bc350c`), completing P5-T05. The status worker
  reads the saved check report on open, Refresh and after builds; no UI-thread file work.
  Groups show severity counts; selected findings show next step, file and part, with trusted
  wiki help and Copy report. Click or Enter scrolls to the card and focuses its first usable
  control. Missing/damaged reports explained, last results kept on check failure, cleared on
  project switch. Review found unsafe saved help links; HTTPS wiki-only validation/fallback
  fixed tests-first, re-review APPROVE (53 submitted cases + 52 independent probes).
  40/40 assertion-only mutants caught; strict nine-file Windows/Linux typing and budgets clean;
  light/dark screenshots inspected. Gate: 3,526 passed / 6 skipped; 2 real Wiimm synthetic
  validation tests passed. Exact CI: Check Windows 3,517/15, Ubuntu 3,518/14 (3,532 selected);
  Integration Windows 126/21, Ubuntu 130/17, all expected skips. User/architecture docs updated;
  no copyrighted data committed. Native Linux desktop appearance remains unverified.
- 2026-11-11 `P5-T05a` Issue report (core) (`996be87`). P5-T05 split into T05a and T05b (172
  tasks). `core/validation/issue_parts.py` `part_of(issue, root)` names the card a finding is
  about: its part id; the model a check section names (incl. `course_d_model`, the model of
  Wiimm's `_d` tracks); one of the part's files or a folder part, judged inside the project;
  or, for whole-SZS findings only, the part its measured wszst wording names. On the 99
  retail tracks 77 of 1,048 findings stay under Whole track (extra files, effects, object
  models). `core/validation/report.py`: `group_issues` (dashboard order, whole track last,
  errors → notes, stable), `counts_text`, `report_text` (Copy report Markdown; files as exact
  code spans; text escaped, one line), `load_report(root)` (None before the first check; any
  damaged file is a plain ProjectError). Tests from recorded and measured wszst 2.42a output;
  mutants 78/78; three reviews (1: `_d` name, wording, folders, Markdown; 2: slot wordings,
  code spans; 3: approve). Local 3,473 passed; CI all green (Check win 3464/15, ubuntu
  3465/14; Integration win 126/21, ubuntu 130/17).
- 2026-11-11 `P5-T04b` Drop a file on a card or Choose file… (GUI) (`36745a6`). Cards of parts
  with a manual mode and their own table accept one dropped local file or folder (always as a
  copy, so a Shift-drag never moves the original; several files, web links or plain text are
  explained or ignored) and offer More → Choose file… / Reference file in place… (keyboard
  reachable; the chooser result is re-checked). `AppServices.start_assign` refuses from memory
  (read-only, editing, build, launch or status check busy); `LaunchController.assign` runs
  `assign_file` on the single joined launch worker, so closing and project switching wait. The
  dashboard publishes the saved manifest on the UI thread, rebinds cards and rechecks statuses;
  a stale result never overwrites. Plain per-card notes (`gui/assign_text.py`; long paths
  shortened, full path in tooltip and accessible description). Core: a `files` entry that is not
  a folder is explained. Evidence: 3,385 local tests; 52/52 mutants assertion-caught; three
  independent reviews (final APPROVE); light/dark screenshots; CI Check green on Windows and
  Ubuntu (Integration not triggered: no `core/tools`/`core/build` change). P5-T04 complete.
- 2026-11-10 `P5-T04a` Assign a supplied file (core) (`913a888`). `components/assign.py`
  `assign_file(project, part, source, *, reference=False)` refuses, before touching anything and
  with a plain reason and hint: read-only project, ctstudio.toml changed on disk, a part without
  its own manual mode, a missing or unusable path, anything inside or containing `.ctstudio/`,
  a source overlapping the copy target, and the wrong type (same check as status and build).
  Default copies into `files/<game name>` (post-effects as a folder, staged and type-checked
  again); a different existing copy is backed up first (`backups.save_copies`, which removes an
  incomplete backup), an identical one is left alone; reference in place copies nothing. A
  failed copy, swap or save (also Ctrl+C) puts the old copy back or keeps it and names where.
  Tests 49 (RED first); 34/34 assertion-only mutants caught; review: 1 must-fix (raw folder
  backup message) + 7 should-fix, all fixed tests-first, re-review APPROVED. Gate 3,320 passed /
  6 skips. Exact CI `913a888`: Check Windows 3,311 / 15 skipped, Ubuntu 3,312 / 14; Integration
  Windows 126 / 21, Ubuntu 130 / 17. One local gate run failed in `test_cli_project` when a
  Windows Application Control policy blocked the fake blender.exe; it passed 3/3 alone and in
  the next gate (environment, not code).
- 2026-11-10 `P5-T03e33b` Copy command in the live log (`4ea9b40`); this completes P5-T03.
  Each tool a build step starts shows as one bold "Ran:" row (accessible text and tooltip say
  it is a Windows PowerShell/CreateProcess command line, not cmd.exe; POSIX shell elsewhere).
  Copy command (Ctrl+Shift+C on the focused list, or right-click) copies the core command text
  exactly and is disabled and inert on ordinary output, even command-looking; Ctrl+C still
  copies the shown line. A command too long for the list is not copyable (tooltip: disk log);
  an open menu never copies a different command after its row is evicted, and offers nothing
  below the rows. RED 21 + 3 new cases first; 23/23 assertion-only mutants caught; review
  APPROVED with 6 should-fix items, all fixed, re-review APPROVED (8/9 extra mutants, the
  survivor closed by an exact tooltip assertion). Light/dark screenshots inspected. Full gate
  3,271 passed / 6 existing skips. Exact CI `4ea9b40`: Windows 3,262 / 15 skipped, Ubuntu
  3,263 / 14 skipped.
- 2026-11-10 `P5-T03e33a` Trusted command events in core (`61eeba4`). `process.run` reports
  the argv it actually starts to the build step on that thread; the runner turns reports into
  `CommandRun` events with exact command text (C runtime quoting on Windows, documented as
  PowerShell/CreateProcess and not cmd.exe; POSIX shell quoting elsewhere), written to the
  build log and `--json-events`. Values a caller marks sensitive read `<redacted>` in the argv,
  the tool's output lines, the tool log and errors. Tool output never becomes a command. Text
  round-trips through the real OS parser; 23/23 assertion-only mutants caught (reviewer 26/26);
  first review's 3 must-fixes fixed, re-review APPROVED. `progress.py` now counts multi-part
  IDs (plan 91/170). Exact CI `61eeba4`: Windows 3,234 / 15 skipped, Ubuntu 3,235 / 14
  skipped. Integration (ubuntu-latest) had been red nightly since 2026-11-06 because
  GitHub's Ubuntu 26.04 image ships Wine 10's wineserver only in
  /usr/lib/x86_64-linux-gnu/wine/; `928d4d7` finds it there (3 RED tests first, reviewer 9/9
  mutants, APPROVED). Exact CI `928d4d7`: Check Windows 3,237 / 15, Ubuntu 3,238 / 14;
  Integration Windows 126 passed / 21 expected skips, Ubuntu 130 / 17. The first Ubuntu Check
  attempt aborted the Python process ("Fatal Python error: Aborted" during garbage collection
  in an unrelated GUI service test); the job re-run passed (TD-016).
- 2026-11-10 `P5-T03e34` The dashboard now follows the newest build output (`3f7c31a`), per
  the user's decision that it should scroll automatically to show the most recent logs. From an
  eligible build request the dashboard stays at its end as queued layout grows, so the newest
  log lines, build bar and late result/error stay visible in small windows. Scrolling the
  dashboard up (or Tab to a card) pauses following until the reader returns to the end or
  starts another build; rebinding stops it; focus is never moved. RED 5/5 primary assertion
  failures; 6 tests green; 9/9 assertion-only mutants caught; gate 3,225 passed / 6 skipped
  (3,231 selected); independent review APPROVED. Exact CI: Windows 3,216 / 15 skipped,
  Ubuntu 3,217 / 14 skipped (3,231 selected each).
- 2026-11-10 `P5-T03e32` Added the collapsible live build log to the dashboard (`5455d53`,
  enlarged-font card width fix `62a1745`, footer screenshot sync fix `f47420d`). Native
  virtual list on the e31 bounded model, collapsed by default, collecting while hidden,
  literal output with plain history/truncation captions; follows new output only while the
  reader is at the end, and End resumes following. Native 256-row batched layout with
  persistent anchors: geometry clamps at the 20,000-row cap no longer move a reader.
  Current-run lines only, through existing project/context guards; cleared on new run or
  rebind, kept on same-project navigation and completion. Panel sits above the build bar in
  matching Tab order. Ubuntu CI found a 47px overflow at enlarged fonts, fixed by stacking
  each card's mode text above its Change button. Windows CI found TD-015, a test reveal
  between queued layout passes; the helper now waits for settled geometry (closed).
  42 new cases; 38 parent and 3+4 reviewer assertion mutants caught; independent reviews
  approved. Final gate 3,219 passed / 6 existing skips. Exact Check on `f47420d`: Windows
  job 129621211654 (3,210 / 15 skips), Ubuntu 129621211824 (3,211 / 14); 3,225 selected on
  both, remote main verified. Native Linux desktop look not verified; no command copying (e33).
- 2026-11-06 `P5-T03e31` Added the bounded virtual Qt log model (`9ffbb9a`, test-race
  correction `a11067b`): newest 20,000 physical rows, 2,000,000 message characters, 4,096 per
  message and 128 per step ID, visible truncation and exact whole-row omission counts. Literal
  Unicode output, CRLF/CR/LF normalization, O(1) indexed storage, bounded temporary allocation,
  coalesced Qt notifications, persistent selection and clear/reuse. Full disk log unchanged.
  All 44 new cases pass on CPython 3.12/3.13; 84 model/dashboard cases after the test correction.
  Strict four-file Windows/Linux typing, Ruff and file/function/complexity budgets clean;
  model statement coverage 100%. Final hidden-tools gate: 3,176 passed / 6 existing skips.
  All 30 isolated faults assertion-caught; strengthened exact-limit truncation coverage after
  one initial survivor. Main review approved 44 + 232 existing cases, six adversarial probes
  and six independent mutants; reference checks include 262,143 reverse-scanner comparisons.
  Initial Ubuntu CI exposed a pre-existing test race: worker entry precedes queued build-plan
  delivery. Only corrected the test wait; all overlay/navigation/reset assertions retained.
  Independent delta review: 84 + 85 cases, original race assertion fails 3/3, fixed passes 5/5;
  all production hashes unchanged. Local allocation/timing samples: docs/dev/BENCHMARKS.md.
  Exact corrective Check: Windows job 127564745161 (3,167 passed / 15 skips), Ubuntu
  127564745513 (3,168 / 14); 3,182 selected on both matches local, remote main verified.
  No visible log panel or command API yet: e32 wires the view, e33 adds trusted command copying.
  Integration not applicable: GUI model/tests/docs only; no core/adapters/dependency changes.
- 2026-11-06 `P5-T03e22` Connected dashboard builds and live part progress (`1616f99`,
  font-layout correction `731fe93`). Test/release/cancel and shortcuts use the existing joined
  owner, captured project/root/manifest guards, live overlays separate from checked statuses,
  persistent errors/warnings, retry and post-build refresh. Repeated refused closes retain
  project locks and keep results visible; same-project navigation preserves progress.
  Ubuntu CI exposed a four-pixel 150%-font header overflow: reproduced locally, fixed with
  two native action rows in unchanged keyboard order, never weakened labels or width checks.
  Nine readable light/dark/native/minimum-size/font-stress screenshots inspected. 58 focused
  cases pass on Python 3.12/3.13; ten-file strict Windows/Linux typing, lint and budgets clean.
  Main, final test-only and corrective independent reviews passed, including reentrant-worker
  probes and native Tab order. All 39 isolated regressions assertion-caught with in-run origin
  hashes and unchanged checkout. Final hidden-tools gate: 3,132 passed / 6 existing skips.
  Exact corrective Check: Windows job 127269222327 (3,123 passed / 15 skips), Ubuntu
  127269222945 (3,124 / 14); 3,138 selected on both matches local, remote main verified.
  Integration not applicable: GUI wiring/layout/tests/docs only; core/adapters unchanged.
  Native desktop appearance remains a nonblocking platform gap; bounded live log follows in e3.
- 2026-11-05 `P5-T03e21` Tested standalone build-controls view (`7ddfbe2`). Signal-only
  test/release/cancel actions (Ctrl+B / Ctrl+Shift+B / Esc), planning/known-step progress,
  deduplicated terminal events, accurate joined outcomes, persistent warnings, visible errors
  and complete accessible diagnostics. No I/O, controller changes or dashboard integration:
  the controls are tested but not yet available in the app; e22 owns wiring/live cards.
  Eight light/dark/native/150%-font screenshots reviewed; Windows offscreen tests explicitly
  register a local OS font when needed (no font binaries copied or uploaded). Full gate with
  .tools hidden: 3,074 passed / 6 existing skips; all 887 GUI tests and 33 focused cases on
  CPython 3.12/3.13 pass. Strict Windows/Linux typing, lint and budgets clean; independent
  source and final test-delta reviews passed. All 27 isolated mutations assertion-caught with
  in-run origin proofs and unchanged checkout hashes. Exact implementation Check passed:
  Windows job 127213187751 (3,065 passed / 15 skips), Ubuntu 127213188073 (3,066 / 14),
  both 3,080 selected as locally. Integration not applicable: signal-only GUI/tests/docs.
- 2026-11-05 `P5-T03e1` Safe build requests and worker ownership (`98b0c66`). AppServices
  guards current-project builds using memory only (no project/read-only/checking/editing/
  launching/building refusals), preserving test/release/force/component options. Completion
  joins before releasing ownership; startup failures and interrupts retain identity/cause.
  Review reproduced native-bootstrap-before-ident and callback-restart shutdown races; both
  fixed with real bootstrap/lock regression tests, final independent re-review passed.
  24/24 isolated mutants caught by assertions; 78 focused cases passed on Windows Python
  3.12.14 and 3.13.15; six-file strict typing clean on Windows/Linux. Final hidden-tools gate
  3,038 passed / 6 existing skips; exact-commit Check Windows 3,029/15 and Ubuntu 3,030/14,
  3,044 selected on both. No widgets or adapters changed; Integration not path-triggered.
  Dashboard buttons/progress/cards follow in e2; bounded live log/command copying in e3.
  Closeout also extends the progress counter to headings 5/6 and numbered subparts, so the
  new e1/e2/e3 checklist is counted instead of silently omitted; three RED regression cases
  now pass, including e1/e10 sibling separation. Independent counter review passed: 86/165
  (also recovers an older completed Phase-2 numbered split), three isolated faults caught.
  Closeout full gate: 3,041 passed / 6 existing skips; reviewed source hashes match.
- 2026-11-05 `P5-T03i` Dashboard launch ownership and controls (`6f76373`). Open in Blender and
  card More → Open folder run on one joined background worker owned by AppServices; switching,
  editing and closing wait for it, and a timed-out shutdown keeps the project and lock. Read-only
  projects may open folders, not Blender. A separate launch notice/busy bar never clears statuses;
  stale results are ignored; text claims dispatch only. 42/42 isolated mutants caught by
  assertion; three independent reviews (one important re-review defect fixed with a regression
  test); gate 2,987 passed / 6 skips; exact-commit Check green on Windows (2,978/15) and Ubuntu
  (2,979/14), 2,993 collected. Integration not path-triggered (GUI only). Visible-desktop Blender
  and file-manager display remain under Platform verification gaps.
- 2026-11-05 `P5-T03h` Component-folder reveal service (`b57ff16`). Current registry/manifest
  locations open through a portable core adapter: file parents, directory outputs themselves,
  external/manual paths and generated locations. Missing folders/tools and parts without one
  location are actionable errors, never directory creation or fallback to an unrelated ancestor.
  Read-only/closed snapshots remain inspectable; preparation-time root/manifest changes are
  refused. Exact receipts/errors/causes/interrupts survive; no project/settings/files/locks change.
  150 new focused cases and all 761 GUI/service tests pass. Final hidden-tools gate:
  2,945 passed / 6 existing skips / 176 deselected. Adapter/service statements 40/40 and 39/39;
  strict Windows/Linux seven-file typing, lint/complexity/budgets/security scans pass. Isolated
  controls 27/27 adapter/test and 12/12 service caught by assertions with unchanged live hashes.
  Independent review passed 395 regressions, 19 boundary probes and six isolated faults. A
  test-only longer native observation avoids CI scheduling flakiness while asserting the
  unchanged production 0.4-second watch; supplemental review reproduced the old failure and
  caught three negative controls. No security/logic findings; final reviewed hashes match.
  Native Windows Explorer 10.0.26100.8875 displayed the exact Unicode scratch folder through
  the adapter, marker unchanged; only our new matching window closed. Ubuntu native xdg-open
  1.1.3 passed exact Unicode argv/cwd and exit-0/4 checks with an isolated synthetic XFCE helper;
  downloaded JUnit confirms execution, not a real Mint file-manager window. Receipt means dispatch.
  Exact-commit Check Windows 127028566413: 2,936 passed / 15 skipped; Ubuntu 127028566076:
  2,937 / 14. Selected totals 2,951 match local. Integration Windows 127028566345: 126 / 21;
  Ubuntu 127028566065: 130 / 17; every skip expected, native folder test executed on Ubuntu.
  Remote main verified. No widget changes/screenshots; T03i wires controls and worker ownership.
- 2026-11-05 `P5-T03g` Project-aware Blender launch service (`2b4110a`). Uses the selected
  project source and freshly loaded machine settings with the existing detached editor adapter.
  Missing source, read-only/closed and preparation-time project changes are refused; damaged
  settings never fall back to a different discovered executable. Exact launch receipts/warnings
  and typed errors/causes/interrupts are preserved. No files/settings/locks are written or
  changed. This is a blocking service only: caller ownership and dashboard buttons remain
  T03i; component-folder reveal is next in T03h. No original feature is dropped by the split.
  User's add-on fork already matches the tested submodule pin and remote HEAD `ffa905f`;
  README documents that integration, including its Linux/modern-Blender export role.
  Full hidden-tools gate: 2,795 passed / 6 existing skips / 175 deselected; all 686 GUI/service
  tests, including 56 new cases. Real detached runner exercised with a synthetic executable,
  Unicode/external argv/cwd and unchanged files; this does not prove Blender loaded a document.
  Service statements 27/27; strict Windows/Linux touched typing, lint/complexity/budgets pass.
  Final isolated faults 24/24 caught; 56-case baseline/restored copies green, live hashes match.
  Independent service review passed 320 regressions, 20 boundary probes and 10 isolated fault
  controls; supplemental review observed actual runner/child dispatch. All approved hashes match.
  Exact-commit Check Windows 127003211654: 2,786 passed / 15 skipped; Ubuntu 127003212021:
  2,787 / 14. Both selected totals 2,801 match local; remote main verified. No widget, core
  adapter or pipeline behavior changed, so new screenshots/real-tool Integration not applicable.
- 2026-11-05 `P5-T03f` Dashboard mode and component controls (`49eb132`; test fix `c073c9e`).
  Registry-driven mode buttons and native overflow menus open an explicit Save/Cancel dialog.
  Loading/saving use the existing joined worker and modal project ownership; only successful
  saves publish the manifest and recheck statuses. Cancel/errors retain last-good cards and
  user files/settings. Copy path remains available read-only. User/navigation docs updated;
  file assignment remains T04/T07, editor launching T03g and build/log T03e.
  Review caught history/status overlap caching ancestor-disabled widget state. Explicit app/
  project/path eligibility fixes modes and Copy/More; four RED regressions now pass without
  extra refreshes. Independent re-review passed 14 acceptance probes, three reverted R1 faults,
  native keyboard/accessibility and UI-thread I/O instrumentation; all five source hashes match.
  Full gate without checkout tools: 2,739 passed / 6 existing skips / 175 deselected; all 630
  GUI/service tests, including 164 new cases. Card/dialog/dashboard 100% statements; Windows/
  Linux typing, scoped complexity/budgets and native light/dark/error/saving/150% visuals pass.
  Isolated faults caught: window 27/27, overview 35/35, details 25/25, card 30/30, mode 14/14,
  independent 38/38 and history 3/3 (172/172 runs); restored baselines green, source unchanged.
  Initial Windows CI exposed an older global thread-count assertion race. An Event-controlled
  unrelated helper reproduces it; the test now checks only named build workers. Five 12-test
  runs pass, a planted owned-worker leak still fails, and independent test-only review passed
  all three negative controls with the exact test hash. No build implementation change.
  Exact-commit `c073c9e` Check Windows 126947496445: 2,730 passed / 15 skipped; Ubuntu
  126947495877: 2,731 / 14. Both selected totals 2,745 match local; remote main verified.
  Integration not applicable: no adapter, pipeline or integration-fixture behavior changed.
- 2026-11-04 `P5-T03d` Component-mode persistence (`47b70f6`). Added a blocking, registry-driven
  mode service: it changes only supported modes, preserves inactive file/template/custom and
  unknown settings, and never moves user/generated files or publishes the live manifest.
  Shared snapshot commit safety with project details: read-only/closed/foreign/stale guards,
  exact backups, no-op avoidance and expected-byte staging protection stay intact. Dashboard
  controls/worker ownership follow in T03f; launch actions T03g, then build/log T03e.
  Final hidden-tools full gate: 2,575 passed / 6 skipped / 175 deselected; 466 GUI/service
  tests, including 102 new mode cases; 100% statements in both persistence modules (22 + 70).
  Windows/Linux touched-file typing, lint/complexity/budgets and whitespace checks pass.
  New isolated mutations 35/35 caught after closing two load-test gaps; previous details
  campaign 28/28 still caught. Baseline/restored green and checkout unchanged. Independent
  review passed (237 focused regressions + 96 mode cases, three negative probes); production
  hashes verified after the six added regressions. Pre-existing NaN comparison limit is TD-014.
  Exact-commit Check Windows 126472244807: 2,566 passed / 15 skipped; Ubuntu 126472245022:
  2,567 passed / 14 skipped. Both selected totals 2,581 match local; remote main verified.
  No widget, core adapter or pipeline changes: screenshots/real-tool Integration not required
  for this service-only slice; existing details dialog regressions still pass.
- 2026-11-04 `P5-T03c` Project slot and source editing (`da5b2bb`). Project details opens
  from the dashboard; choose a replacement track/arena and optional Blender source, choose/clear,
  then Save or Cancel. Loading, validation and saving run on a joined worker; only successful
  completion publishes the new manifest on the UI thread and refreshes the header/statuses.
  Edits preserve other/unknown settings, back up exact original bytes and refuse stale disk/live
  snapshots. Modal ownership blocks project switching/lock release; active work refuses closing.
  Review caught external edits during replacement staging being overwritten. Expected bytes and
  symlinks are now checked after staging/fsync/mode-copy immediately before replacement; edit,
  deletion and late-symlink regressions pass. The residual unrelated-writer race is documented.
  Full gate without checkout tools: 2,473 passed / 6 skipped / 175 deselected; 364 GUI tests;
  120 focused filesystem/service/race tests; four local real-tool build regressions. Isolated
  mutations caught: UI 25/25, service 28/28, replacement safety 15/15; prior overview 35/35 rerun.
  Restored copies green and checkout unchanged. Both-platform typing, lint/complexity/budgets,
  light/dark/error/saving images and 150% scaling pass. Independent re-review passed (144 + 47
  + 93 tests, three negative probes); all six source hashes verified. An unrelated intermittent
  stale-lock test passed five 23-test reruns; recorded as TD-013, not weakened.
  Exact-commit Check Windows 126449908500: 2,464 passed / 15 skipped; Ubuntu 126449908946:
  2,465 passed / 14 skipped; both 2,479 collected as locally. Integration Windows 126449908427:
  126 passed / 20 expected skips; Ubuntu 126449908768: 129 / 17; no failures. Added fsutil to
  Integration push paths; remote main verified. Component/launch actions are next, build/log later.
- 2026-11-04 `P5-T03b` Live project overview (`f766568`). Opening/creating a project shows
  its metadata and all eight registry-driven cards with native status icons/text, reasons,
  mode, refresh and path copying. Background checks keep the window responsive; errors and
  same-project navigation retain the last good results. Old-project results are ignored;
  read-only/build/checking states, home/dashboard navigation and visible failures are covered.
  Editing and tool actions remain P5-T03c; GUI build controls and log remain P5-T03d.
  Full gate with .tools outside checkout: 2,340 passed / 6 skipped / 175 deselected;
  all 251 GUI tests pass, including 105 new dashboard/card cases. 35/35 isolated mutations
  caught, restored copy green and checkout unchanged. Windows/Linux typing, lint, complexity,
  budgets and 150% visual tests pass; light/dark/checking/error/small-window images inspected.
  Independent review found a same-project status-reset bug; four RED regressions now pass,
  and independent re-review passed with no security/logic findings (105 + 20 navigation tests).
  Exact-commit Check Ubuntu 126419450988: 2,332 passed / 14 skipped; Windows 126419451417:
  2,331 passed / 15 skipped. Both collected 2,346 tests as locally; remote main verified.
  Integration is not path-triggered for this GUI-only change; no tool/core pipeline changed.
- 2026-11-04 `P5-T03a` Build callback failure safety; TD-012 closed (`bb2f4eb`).
  If the event receiver fails, already-submitted workers finish; queued results and logs
  are reconciled before cache/state are saved, without retrying the receiver or starting
  waiting steps. Successful parts retain their records and cache reuse. Ordinary secondary
  recording/save failures are warning-logged; other results and independent saves are still
  attempted while the original error propagates. Interrupts are not silently ignored.
  Full gate with .tools outside checkout: 2,235 passed / 6 skipped / 175 deselected;
  26 new regressions, ten repeated runs of those 26 tests, 12/12 isolated mutations caught
  with restored copy green and checkout byte-identical; 11 real-Wiimm regressions passed.
  Independent re-review and Windows/Linux typing, lint, complexity and budgets green.
  CI Check Windows 126346682773 (2,226 passed / 15 skipped), Ubuntu 126346683093
  (2,227 / 14), both 2,241 collected as locally. Integration Windows 126346682711
  (126 passed / 20 expected skips), Ubuntu 126346683811 (129 / 17), no failures.
- 2026-11-04 `P5-T02b` Welcome screen with New, Open (Ctrl+O) and recent projects.
  Recent history persists in settings (newest ten distinct folders), retains missing entries,
  marks them and offers removal without deleting project files. Settings backups and unknown
  fields are preserved; malformed settings/history are reported without overwriting them.
  Checks, opening and history writes run on a joined worker; successful creation/opening is
  remembered; an already-current project keeps its lock; shutdown closes an undelivered
  project and drops queued results. Five screenshots reviewed (empty, recent, dark, error,
  busy). `docs/user/PROJECT_NAVIGATION.md` explains the workflow. Full gate with .tools outside
  the checkout: 2,209 passed, 6 skipped, 175 deselected; 83 new tests and 47/47 mutations.
  Windows/Linux-mode typing, complexity, lint and file limits green. Commit `8d2f788`;
  CI Windows 126321647735 (2,200 passed/15 skipped), Ubuntu 126321648196 (2,201/14),
  both 2,215 collected as locally. Integration not triggered: no adapter/build changes.
- 2026-11-04 `P5-T02a` New-project wizard (`gui/views/new_project.py`, `new_project_pages.py`):
  name and folder (shown before it is made; a folder with a project or files, a file in the
  way, a relative or empty location are refused in plain words), optional .blend (missing or
  not .blend refused), track to replace (all 42 by cup, search by name, abbreviation or cup,
  Luigi Circuit by default), summary. Finish makes it off the window's thread and waits for
  it; failures show on the summary page and Finish can be tried again. File → New project…
  (Ctrl+N) opens it and then the new project; closing the window gives the lock back.
  11 screenshots looked at (light; summary and track list dark). Mutants 43/43. Commit
  `c0d6e6b`; CI Check Windows 126301434290 and Ubuntu 126301433667 green (2,132 collected
  on each, as locally); Integration not triggered (GUI-only paths).
- 2026-11-04 `P5-T01b` Part statuses in the background and the freeze watchdog
  (`gui/status_service.py`, `gui/watchdog.py`). Statuses are worked out off the window's
  thread, once per burst of requests (300 ms), with exactly one more run when asked during a
  run; they are asked for when a project opens and after every build. With `CTSTUDIO_DEV=1`
  a window freeze over 100 ms is logged once, with where the window was stuck (an injected
  0.2 s sleep is caught; idle and 0.1 s waits are not). Closing stops both and leaves no
  thread. Mutants 41/41 caught, 2 equivalent (a guard only the type checker needs; a
  "still watching" check whose two halves always stop together). 2,079 tests. Commit
  `f548f83`.
- 2026-11-04 `P5-T01a` The app's build controller and services (`gui/build_controller.py`,
  `AppServices` in `gui/services.py`). A build is planned and run on one named background
  thread (settings, finding tools and version checks included), and every build event comes
  back to the window in order. A second build at once and a read-only project are refused; a
  build that cannot start or crashes is reported; Cancel reaches the build; closing stops it
  and leaves no thread behind. The current project stays locked while open, and is not
  switched or closed during a build. 2,054 tests; mutants 31/31. Commit `6a655dd`.
- `P4-GATE` — Phase 4 review passed (2026-11-04). Fresh-context reviewer
  (`docs/reviews/PHASE_04_REVIEW.md`, brief `PHASE_04_BRIEF.md`) re-ran the gate (2,011),
  the real-tool build tests, benchmarks, the local-only disc-track checks, the CLI by hand
  and 8/8 scratch mutations; no disc data in the repo. 1 Must fix (build findings vanished
  from the cache and the report from the second unchanged build on) and 7 Should fixes
  fixed in `2f7824b` (one, reserved project settings, documented and moved to P7-T06; a
  runner edge case logged as TD-012 for P5-T03). Gate `--all` 2,027 passed; Check and
  Integration CI green on Windows and Ubuntu. A separate check of the Must fix passed (the
  new tests fail without the fix, and a made-up project kept its 7 findings over 4 builds).
- 2026-11-03 `P4-T08` Build benchmarks (`tests/benchmarks/test_build_speed.py`, numbers and
  machine in `docs/dev/BENCHMARKS.md`): typical track first test build 0.7 s (limit 10 s),
  no-change rebuild 45 ms in-process / 0.5 s as a process (limit 1 s), 100 MiB part staged
  0.5 s, 1,000-input cache key cold 0.8 s / warm 0.25 s. Found and fixed: the warm 1,000-input
  check took 0.94 s (each path now resolved once); the track check rejected Wiimm's report
  for most real tracks (summaries list only the kinds present; LE-CODE / SLOT / SUGGESTION
  lines), now re-checked on every original track by the local-only
  `tests/realdata/test_build_original_tracks.py`. Integration CI now also runs on
  `core/build/**` and `core/validation/**` changes (it missed this commit; run by hand,
  green). 2,011 tests; mutants 21/21. Commit `5831980`.
- 2026-11-03 `P4-T07b` The `ctstudio build` command (`cli/build.py`,
  `core/build/event_json.py`). Readable progress (one line per step, then what was found,
  the track and the log), `--release`, `--force`, `--only PART`, `--json-events` (schema in
  `docs/dev/CLI.md`, checked by the tests), Ctrl+C cancels cleanly, exit 0/1/2/3; refuses
  while the app has the project open. Real-process tests with the real Wiimm tools green on
  both CI systems. 1,979 tests; mutants 33/33. Commit `7e4db32`.
- 2026-11-03 `P4-T07a` Build a project, core (`core/build/project_build.py`). The build's
  steps come from the project (each hand-supplied part, then pack and check; or one part
  only), and every tool they use is found the way doctor finds it before anything runs; a
  missing one stops the build naming it. `force` rebuilds. Real tools built a made-up
  all-manual project on both CI systems, then skipped every step on the second build.
  1,942 tests; mutants 20/20. Commit `9dc27b9`.
- 2026-11-03 `P4-T06` Validate node (`core/build/validate.py`). Checks `build/<slot>.szs` and
  writes `.ctstudio/issues.json`: one error per missing required part (from `wszst analyze`,
  which sees them with or without a KMP), then `wszst check`'s findings. Test builds never
  fail on findings; release builds fail on any error, still listing everything. The build
  cache now keeps each step's issues, so a step skipped as unchanged reports them again
  (closes the P4-T05b gap). Real-tool test green on both CI systems. 1,928 tests; mutants
  34/34. Commit `f0159fc`.
- 2026-11-03 `P4-T05b` Auto-add and missing objects (`core/build/objects.py`,
  `core/tools/wiimm_objects.py`, user setting `auto_add_library`). The assemble step passes
  `--auto-add` only for a library that passed Wiimm's check this build, and gives one warning
  per object whose files are in neither the track nor the library, naming the object and its
  files (Wiimm's own object list, read with wkmpt). Real-tool test green on both CI systems;
  realdata test with the user's own library passed locally. 1,904 tests; mutants 33/33.
  Commit `ad91b49`.
- 2026-11-03 README: "under development" notice and progress bar (`scripts/progress.py`,
  counted from the phase-file checkboxes; the gate fails while it is stale). Commit `df0bffe`.
- 2026-11-03 `P4-T05a` Assemble without auto-add (`core/build/assemble.py`,
  `wiimm.list_files`). The stage is packed with the profile's compression into
  `build/<slot>.szs` (and the `_d` copy) via a temporary folder; `wszst list` must show every
  staged file before the old SZS is replaced, so a failed build keeps the last good track.
  `wszst list` format measured (TOOLS.md). Real-wszst integration test green on both CI
  systems. Also: a build-log test no longer races the first step line. 1,872 tests; mutants
  26/26. Commit `267b996`.
- 2026-11-03 `P4-T04` Manual-mode stage steps (`core/build/stage.py`). A part in manual mode
  gets a step `stage:<part>` that checks the chosen file with the dashboard's own type check
  and copies it under its game name into `.ctstudio/stage/` (post-effects as a whole folder,
  so removed files go too). No file, not found, wrong type, inside `.ctstudio/` or a failed
  copy each fail the step with one clear Issue (`StepFailed`), shown in the build summary
  and log. Unchanged → skipped; a failed copy keeps the old one whole. Hard links deferred
  (Plan changes). 1,844 tests; mutants 25/25. Commit `4fcf8cc`.
- 2026-11-03 `P4-T03b` Build log & state (`core/build/part_state.py`, `core/build/build_log.py`).
  A step names the track part it makes (`Node.component`); after it runs the build records
  the part in state.json with the user's files behind it (the `.blend`, not the export), so
  status reads Ready, then Stale or edited outside CT Studio. One plain UTC log per build in
  `.ctstudio/logs/`, newest 20 kept; an unwritable log never fails the build. 1,823 tests;
  mutants 31/31. Commit `dc4fbe8`.
- 2026-11-03 `P4-T03a` Runner & events (`core/build/runner.py`, `core/build/events.py`).
  `run_build` runs ready steps in up to `jobs` threads (default min(4, CPUs)); a step waits
  for the steps it needs and for its `resources`, without holding up other ready steps.
  Cache hits are skipped and the cache is saved at the end. First failure or a cancel: nothing
  new starts, running steps finish and see the cancel through `ctx.cancel` (the existing
  `CancelToken`, so no `cancel.py`). Unexpected exceptions are logged and reported as
  `BuildError`; events are delivered one at a time on the calling thread; no thread is left.
  Gate `--all` 1,803 passed; timing tests 10/10 runs; mutants 29/29 (+1 equivalent,
  documented); commit a87bdf7, CI green (Windows + Ubuntu).
- 2026-11-03 `P4-T02` Cache (`core/build/cache.py`, `.ctstudio/cache.json`). Key = BLAKE2b over
  params, `impl_version`, the node's own tool versions and the content of every input (a
  folder by file name, a missing input as null). Fresh = same key and exactly the recorded
  output files, unchanged. Unchanged size+mtime is not hashed; a touched file is hashed once
  and its mtime recorded. A step that did not write a declared output is a `BuildError` and is
  forgotten; `invalidate`/`clear` for `--force`; `save` atomic and only when changed; damaged
  file → empty. Survives a moved project. `state.py` `parse_file`/`parse_object` now shared.
  Gate `--all` 1,776 passed; mutants 32/32 (3 first-round survivors became tests);
  commit 543c146, CI green (Windows + Ubuntu).
- 2026-11-03 `P4-T01` Node & graph (`core/build/node.py`, `core/build/graph.py`). A `Node`
  is checked on creation (id form, absolute paths, at least one output, plain-JSON params
  copied read-only, known tools, `impl_version` >= 1). `BuildGraph` links steps through files
  (an input equal to, inside or holding another step's output waits for it), keeps a step
  given twice once, refuses clashing ids or outputs, keeps the given order where it can,
  names a cycle step by step and gives `subgraph(ids)` for "rebuild just this" with
  did-you-mean. `from_manifest` asks a `make_part(spec, mode)` factory for each part's steps.
  Deviation (phase file): inputs are plain paths, no `Input` class. Found while committing:
  the root `build/` ignore rule hid `src/ctstudio/core/build/`; `.gitignore` exception plus a
  test that no package file is ignored. Gate `--all` 1,735 passed; mutants 39/39; commit
  70ac493, CI green (Check + Integration, Windows + Ubuntu).
- `P3-GATE` — Phase 3 review passed (2026-11-03). Fresh-context reviewer
  (`docs/reviews/PHASE_03_REVIEW.md`, brief `PHASE_03_BRIEF.md`) re-ran the gate (1,670),
  the new real-tool exit test (`tests/integration/test_cli_status_real.py`, a46b515: `new` +
  `status --json` on a fixture project), the benchmark (cold 72 ms / warm 10 ms against
  300 / 30 ms), the CLI by hand, 7/7 scratch mutations and a copyright check (no disc data).
  1 Must fix (redirected `status` output crashed on a non-ASCII name on Windows) and 5
  Should fixes fixed in 431c03f; Consider items fixed, dismissed with reasons, or logged as
  TD-011. A separate check of the Must fix passed (the new test fails without the fix).
- 2026-11-03 `P3-T07` CLI `new`, `status`, `open` (`cli/new.py`, `cli/status.py`,
  `cli/open_file.py`; `cli.COMMANDS` dispatch, still no Qt). `new` takes any slot spelling with
  did-you-mean (exit 2) and never overwrites a project; `status` reads without the lock, finds
  tools without starting any (`core/tools/availability.py`) and prints a table with icons and
  every reason, or `--json` format 1 (schema in `docs/dev/CLI.md`); exit 1 on a part in
  `error`. `open` picks the first installed editor for the file type or `--with`, and says
  that started is not loaded. 1,670 tests (subprocess runs against the fake tools in isolated
  user folders, plus a no-Qt check); mutants 33/33. Commits `a80c502`, `3073e09` (Windows CI
  caught simulated Linux PATHs built from `D:\` temp paths; fixed, skill updated).
- 2026-11-02 `P3-T06` Slot catalogue: `core/project/slots.json` generated by
  `scripts/make_slot_catalogue.py` from recorded `wstrt tracks/arenas --long` (2.42a; `wszst tracks`
  has file names only). 32 race tracks in 8 cups + 10 arenas in 2 groups, with Wiimm's English
  names and abbreviations; `find()` accepts any of them with did-you-mean errors; the loader
  re-checks the file; `--check` catches a stale file; ships in the wheel. 56 tests; mutants 29/29
  (+1 equivalent, commented). Commit `a845a14`; CI Check + Integration green on both OSes.
- `P3-T04` — Status evaluation (2026-11-02). `core/components/state.py` (`.ctstudio/state.json`:
  per made part a settings key + size/mtime/digest of its outputs and inputs; missing or
  damaged = empty, logged) and `core/components/status.py` (`evaluate(project, tools)` →
  `ComponentStatus(state, reasons)` per part). The registry gained each part's expected file
  type. 112 new tests: a 90-row table reaching all 7 statuses across all 8 parts, plus
  hash-count tests (untouched files are never hashed; a touched one once). Benchmark: 20 parts
  ~70 ms cold / ~11 ms warm (limits 300 / 30 ms, asserted) in BENCHMARKS.md. Mutants 40/40
  (one more, Linux-only, left to the Linux CI). `check.py --all` 1,561 passed; CI green — 334c69a.
- `P3-T05` — File-type sniffing (2026-11-02; taken before P3-T04, see Plan changes).
  `core/formats/magic.py`: `identify(path)` / `identify_bytes` read the first and last 64 KiB
  and recognise SZS (Yaz0), U8, BRRES, KMP, KCL, BBLM/BDOF/BLIGHT/BLMAP, PNG, DAE, OBJ and
  .blend (plain, gzip, or Blender 3+'s Zstandard form by its seek-table footer; Python
  3.12/3.13 has no zstd). Size fields must match, so cut-off files are not recognised.
  Found on real files: one original KMP (`old_mario_gc_narita`) has a shorter 0x0C header;
  accepted. `.bfg` has no magic (not recognised). Layouts in MKW_DOMAIN §11. Tests: 85 unit
  (synthetic near misses + committed real-tool files), 3 integration (wszst-built SZS/U8, both
  CI OSes), 1 realdata (every file of the user's 99 original track files, local only; nothing
  committed). Mutants 38/39; the survivor (keep trying other checks after a known magic
  fails) changes no result on any test or real file, and the code documents the rule.
  CI's first Check failed: `test_magic_files.py` read the git-ignored generated fixtures;
  now reads the committed recording inputs (72a00d3). `check.py --all` 1,445 passed; CI green.
- `P3-T03` — Component registry (2026-11-02). `core/components/registry.py`: 8 parts
  (course model, collision, minimap, skybox, course data, post-effects, objects, track info)
  with a one-sentence plain description (a test bans file-format and tool jargon), an
  mkwiiki.org page each opened on 2026-11-02 (no "Skybox" page exists; the skybox links to
  the tutorial's file overview), modes taken from the manifest, stage outputs (no clashes or
  nesting), required (all but objects) and tools per mode (all in the tool registry).
  P3-T01 gap fixed: the skybox's `template` mode + `template_track`. 44 new tests; mutants
  18/18 (P3-T01 probe re-run: 23/23). `check.py --all` 1,363 passed; CI green — d3748e8.
- `P3-T02` — Project layout, create/open, lock (2026-11-02). `core/project/project.py`
  (`Project.create/open/save/close`, §5 folders, default manifest, `.gitignore`; non-empty
  folder refused unless `force`, an existing `ctstudio.toml` always) and `lock.py`
  (`.ctstudio/lock` with pid/host/token via `O_EXCL`; dead pid on this host or damaged > 30 s
  = stale; other host respected; takeover under `lock.takeover` with a re-check; read-only
  with the holder's description). Races of 8 openers (fresh and stale lock) give exactly one
  lock on Windows and Linux CI. User doc `PROJECT_FILE.md` (folder, read-only, crash
  recovery). 41 new tests; mutants 25/25. `check.py --all` 1,320 passed; CI green — e78ca9f.
- `P3-T01` — Manifest model & TOML I/O (2026-11-02). `core/project/manifest.py` (frozen
  dataclasses for ARCHITECTURE §6), `manifest_io.py` (`load` never writes; `save` atomic via
  tomli-w), `toml_table.py` (every `ManifestError` names the key path, what is allowed and
  what was found), `migrations.py` (`(from_version, fn)` steps; v1 only, dummy v0 tested;
  newer files refused with a clear message), `slots.py` (42 `wszst tracks` names). Unknown
  keys kept per table and logged once each. User doc `docs/user/PROJECT_FILE.md` (comments
  are lost on save). 58 new tests; mutants 23/23. `check.py --all` 1,278 passed; CI green —
  commit 89cd626.
- `P2-GATE` — Phase 2 review passed (2026-11-02). Fresh-context reviewer
  (`docs/reviews/PHASE_02_REVIEW.md`, brief `PHASE_02_BRIEF.md`) re-ran the gate (1,191),
  Windows integration (113/14 listed), doctor against `.tools/`, 7/7 scratch mutations and a
  copyright spot-check (no disc-derived data). 1 Must fix (a set path the OS cannot run
  crashed `ctstudio doctor` and stuck the Tools page's Clear) fixed in bb8ef79; all 7 Should
  fixes fixed (43547f4, 02c858b): `.tools/` only in a source checkout, Integration on tool
  changes, a 400-line gate step, "required/optional" in words, typed doctor fields, a
  provenance list for all 31 retained inputs (2 rebuilt byte-for-byte on both OSes), docs.
  Consider items fixed or logged as TD-005–TD-008. Mutants 9/9 and 11/11. `check.py --all`
  1,215 passed; Integration on 02c858b: Linux 114 passed / 17 listed skips, Windows 111 / 20.
  An independent check of the Must fix confirmed it (CLI and GUI, real doctor) and found
  one Should fix, now fixed: only real "not a program" errors say so; others (too many open
  files, needs admin) give the OS reason (`ToolFailedToStart`, `process_errors.py`). Its
  three Consider items are TD-009. No human checkpoint at Phase 2 (HC1 follows Phase 5).
  Gate tag `phase-02-done`.
- `P2-T08f` — rszst adapter test and non-ASCII paths on Linux (2026-11-01).
  `test_riistudio_adapter_native` uses `tool_paths.RSZST` and runs on Linux through Wine;
  new `test_linux_paths.py` (8 tests, `latin é` / `cjk 日本`): rszst.exe through Wine keeps
  the Windows non-ASCII argv bug (exit 255, `FileNotExist`) and the cwd + bare-name
  workaround; Linux ABMatt and wszst handle both folders cleanly. All passed on Linux CI
  as first written; TOOLS.md "Non-ASCII paths on Linux". Linux Integration 112 passed /
  17 listed skips. Gate green (1,191 tests); CI and Integration green — commit c4a596f.
- `P2-T08e` — rszst/ABMatt Linux recordings (2026-11-01). `record-linux.yml` installs
  Wine, runs `wine_rszst.py` (which now records the pinned release in `installed.json`, the
  recorders' pin source; first dispatch failed without it) and records rszst and ABMatt too.
  49 rszst + 39 ABMatt cases: every file effect and input matches Windows; exit codes differ
  only in how a failure is reported (4294967295 vs 255; ABMatt crash -1 vs 1), which
  `test_linux_ops.same_exit` pins; text differences listed (ABMatt backslashes, traceback
  lines, PyInstaller wording, one helper name, rszst threaded progress order). ABMatt's
  Linux PID wording is now scrubbed. Fakes still replay Windows ops. Mutants 23/23; gate
  green (1,191 tests); CI green — commits 0b2a50e, 675cbfc, 762ec7d.
- `P2-T08d` — rszst through Wine for the Linux real-tool tests (2026-11-01).
  `scripts/wine_rszst.py` sets the pinned rszst.exe up through CT Studio's own Wine route in
  `.tools/riistudio-wine/` with a `bin/rszst` launcher; `tool_paths.rszst_path` uses it on
  Linux when no native build exists; the Linux Integration job runs it. test_brres_backends,
  test_rszst_cli, test_material_preservation and test_minimap_paths now pass on Linux CI
  (Linux Integration 101 passed / 20 listed skips, was 65/56). CI found: the launcher must
  not be `rszst` (that is the release folder), and through Wine the usage lines say
  `rszst.exe`. Windows `test_launch_watch` lower bound allows one clock tick (0.391 s read
  for a 0.4 s wait). Mutants 21/21; gate green (1,159 tests); CI and Integration green.
- P2-T08c — Wiimm/ABMatt real-tool tests and fakes on Linux (2026-11-01). The four Wiimm
  and two ABMatt integration modules no longer require Windows; their two skip-list entries
  are gone. Linux Integration on 6b8dfb1 ran all 28 of their tests green first time (65
  passed / 56 expected skips, was 37 / 84). On Linux the fakes repeat Linux help, version
  and Wiimm option-index recordings (`fake_runtime.LINUX_REPLAYED`); operation runs stay on
  the Windows recording. CI on 8ddc24d (Linux red) showed the Wiimm `version` runs must be
  compared with this OS's help reply; fixed. Mutants 10/10. Commits 6b8dfb1, 8ddc24d,
  41ec138.
- P2-T08b — Linux tool recordings from CI (2026-11-01). `record-linux.yml` (manual, and on
  pushes that change it; never pushes) recorded help for wszst/wkclt/wkmpt/wimgt, ABMatt and
  Blender, Wiimm option indexes, and ops for the four Wiimm tools (108 cases) and Blender (21)
  on ubuntu-latest. The first artifact leaked the runner's checkout folder (Linux Wiimm
  prints argv[0]; auto-add path), so the recorder now hides `.tools` as `<tools>`.
  `tests/unit/test_linux_ops.py`: same cases, exit codes, file effects and inputs as Windows;
  text differs only in five listed ways. Fakes keep replaying Windows runs on Linux
  (`fake_runtime.LINUX_REPLAYED`), as CI on 1e4470c showed they must until P2-T08c.
  Mutants 25/25. Commits b09f3b3, 9bfe396, 1e4470c (Linux CI red), fdd153f.
- P2-T08a — Nightly `Integration` workflow with real tools: both OSes bootstrap Wiimms,
  Blender, ABMatt (Windows also the RiiStudio release), generate fixtures and S2 outputs,
  Linux installs Wine 9.0 and runs the Wine rszst route; `ci_network.py --expected
  tests/integration/expected_skips.toml --os` turns any unexplained skip, failure, empty
  run or stale list entry red. First run found 3 real failures on Windows (probe stderr in
  cp1252, no GPU for editor windows) and 84 unlisted Linux skips; fixed/listed. Second run
  green: Linux 37 passed / 84 expected skips, Windows 109 passed / 12 expected skips.
  Reporter mutants 19/19 caught; gate green (1093 passed) — commits 635f82e, f765eaa
- P2-T07b — Tools page (GUI): Settings → Tools… lists every tool with a coloured status,
  details (path, how found, fix, note), Browse…/Clear (saved to settings, then re-checked),
  Re-check and Open download page; checks run in a worker behind a busy bar, newest result
  wins; damaged settings never overwritten. 25 GUI tests; 24 mutants (23 caught, the one
  survivor removed as dead code); gate green (1074 passed); CI green both jobs — commit 7a0abb6
<!-- `P0-T01` — short summary — commit abc1234 -->
- `P2-T07a` — User settings for tool paths. `core/project/settings.py`: `settings.json` in
  the user config folder (format 1, `tools` id → path); no file = nothing set; a damaged,
  unreadable or newer file is a `SettingsError` naming the file and is never overwritten;
  unknown keys (and newer tool ids) survive; every save is backed up. `diagnose(configured=)`
  puts set paths first (`source: "setting"`); one that is not a program is `missing` with
  the path and a choose-or-clear fix (no silent fallback). `ctstudio doctor` reads the file
  and warns on stderr if it is damaged. Mutants 21/21; `.tools` hidden pass; gate green;
  Ubuntu CI green, Windows CI twice missed `test_launch_watch`'s 1.1 s margin (slow runner spawn); margins
  widened (editor sleeps 4 s, watch must return < 3 s); CI green both jobs — commits bcba86f, bc583ac
- `P2-T06e` — `ctstudio setup rszst --wine` (Linux): explains the route and its 48/49
  measurement, downloads the checked release into `riistudio-5.11.5-wine/` and runs it
  through the Wine discovery finds; `--dry-run` prints the Wine commands; no Wine = exit 1
  with `sudo apt install -y wine`; refused on Windows. The default Linux build text and
  doctor's Linux "missing" fix name both routes. **[verified Mint 22.3, wine-9.0]** the
  opt-in `test_linux_wine_route_and_the_adapter_through_it` passed in 17.7 s (setup into
  `données é`, doctor `route: "wine"`, import + BRRES↔JSON + presets through Wine); the real
  CLI (isolated with `XDG_DATA_HOME`) installed, re-ran without downloading, and doctor
  showed `found 5.11.5 … (wine, installed by CT Studio)`. Mutants 12/12; gate green; CI
  green both jobs — commit a504f2c
- `P2-T06d` — Wine + `rszst.exe` route core (Linux). `rszst_wine.install_wine` makes CT
  Studio's own quiet win64 prefix (`WINEARCH=win64 wine wineboot -u`, `wineserver -w`;
  32-bit refused), downloads the checked 5.11.5 zip with the banner read through Wine and
  writes `setup.json` route `wine` last (re-running repairs, never redoes finished work).
  Discovery finds it after the native managed folder (launcher `wine`); doctor reports
  `route: "wine"`, version 5.11.5, or needs-Wine with an install-or-build fix; the rszst
  adapter runs it as `wine rszst.exe …` with `WINEPREFIX`, `WINEDEBUG=-all` and Mono/Gecko
  off, and says how to install Wine if it is gone. Unit tests with a recording Wine
  stand-in (strict absolute argv); mutants 21/21; `.tools` hidden pass; gate green —
  commit 8df8e5c
- `P2-T06c` — Linux `rszst` routes measured on Mint 22.3 (24 CPUs, wine-9.0). **Source
  build works:** `ctstudio setup rszst` built RiiStudio 5.11.5 natively (clang 19.1.1, Rust
  1.91), doctor reports `found 5.11.5 (built from source by CT Studio)`, the opt-in build
  test passed, and the probe matched the Windows recordings on 46/49 cases; the 3 others
  are the `native_only` absolute/non-ASCII path cases, which Linux handles correctly and
  Windows does not. **Wine + `rszst.exe` measured equivalent:** 48/49 (only `\` vs `/` in
  one error message), 8.9 s download + 8.6 s prefix, 12 s for all cases; it inherits the
  Windows path bugs. Enabling it as a setup route is split to P2-T06d. Recipe fixes found by
  the four Mint runs: absolute program paths for build steps, skip Ubuntu's broken cargo
  1.83–1.90 (Launchpad 2139436) and install rustc/cargo-1.91, failed steps print the log's
  error lines; probe fixes: Windows banner check through Wine, Linux stamp/program-name
  normalising. Mutants 18/18, 6/6, 8/8, 8/8. CI green both jobs — commits 052b0b2,
  bc4ea35, 81919f3, 9e56139
- `P2-T06b` — `ctstudio setup rszst [--dry-run] [--jobs N]`: Windows downloads the pinned
  official RiiStudio 5.11.5 release (size + SHA-256 while streaming, unsafe archive names
  refused, banner checked); Linux builds the pinned S3a source as six logged, cancellable
  steps after a programs/headers/disk preflight. Both land in `<user data>/tools/
  riistudio-5.11.5/` and count only once `setup.json` is written. Discovery adds the
  `managed` source; doctor reports `route` (existing/download/build) and, when rszst is
  missing, the route for this OS and what is lost. Real Windows download verified (6.7 s).
  38/38 mutants; gate 975; broad 1089. CI green both jobs — commits d92c3e4, 3e0095e
- `P2-T06` — `ctstudio doctor [--json] [--recheck]` lists every external tool with status
  (found / missing / too old / not working / needs Wine / sandboxed / not needed), version,
  path, how it was found and a plain fix hint; exit 1 only when the required `wszst` is not
  ready. Versions come from the cached P2-T02b prober; no GUI, Wine or Flatpak process is
  started. RiiStudio's GUI is now also found in the bootstrapped `.tools/riistudio/`. Real run
  on this Windows machine: Wiimm 2.42a ×4, rszst 5.11.5, Blender 5.2.2 probed; exit 0.
  27/27 mutants; gate 893; broad 1008. CI green both jobs — commit 5d361e3
- `P2-T05g2` — Windows editors run on Linux through Wine. New `core/tools/wine.py` reads the
  editor's PE architecture and the prefix's `#arch=`, refuses a 64-bit editor in a win32
  prefix before starting, converts the document with `winepath.exe -w`, and watches the
  launch for 3 s (`launch_detached(watch=)`) so `Bad EXE format` and `Wine Mono is not
  installed` (with the `winetricks -q dotnet48 win10` fix) are typed errors, not a silent
  "launched". `open_in(..., wine_prefix=, wine_executable=)` routes Wine editors and names the
  measured prefix recipe when none is given; Blender never runs in Wine, Flatpak still
  refused. Measured by the human's Mint 22.3 / Wine 9.0 probe run. 38/38 mutants; gate 847;
  broad 960; **Linux integration test 5 passed on the human's Mint desktop (27 s)**. CI green
  both jobs — commit 793e1fc (status 52f87e1)
- `P2-T05g` — new `core/tools/editors.open_in(tool_id, document)` starts BrawlCrate,
  RiiStudio, Lorenzi, KMP Cloud or Blender on one document (measured types only, path
  first, options after, detached, cwd = document folder) and returns `Launched`, never
  "opened". RiiStudio on a non-ASCII path launches with a warning; Wine/Flatpak launchers
  are refused until P2-T05g2 (split off). Probe: one window per launch for all five, either
  cwd; detached editors outlive the launcher. 22/22 mutants; gate 797 (794 passed); broad
  907; native Windows test in `dossier é 日本` 5 passed. CI green both jobs — commit 5352567
- `P2-T05f` — new `core/tools/blender.run_script(blend, script, args, …)` runs a script in
  headless Blender with `--python-exit-code 113` placed before `--python` (measured: after
  it, or outside 1..255, a failing script exits 0). Inputs are checked first, Flatpak is
  refused until verified, tool folders go first on PATH, and every nonzero exit is a
  typed `BlenderError` (script exception line, unreadable `.blend`, or exit N) with the
  output tails as details. 29/29 mutants; gate 770 (767 passed); broad 875; real Windows
  test in a `dossier é 日本` folder (arguments, failures, timeout stops Blender) 3 passed.
  CI green both jobs — commit c850029
- `P2-T05e3` — new `core/tools/abmatt_edit` (`edit_materials`, `paste_material`) sets
  translucency and cull mode, and copies one material onto another in the same or another
  archive, on staged copies. Every selector is anchored, escaped and model-qualified
  (ABMatt's are regex searches: `.` matched `matX001`); materials must exist first; no-op
  edits are skipped (ABMatt silently writes nothing); otherwise the archive must change and
  its whole `-c info` table must equal the expected one. Paste reports the textures ABMatt
  removes. 25/25 mutants (P2-T05e2 rerun 25/25); gate 739; broad 844; real Windows
  integration 3 passed in `日本` folders (edit, same-archive and minimap paste). Commit
  cf2f28e (both CI jobs green).
- `P2-T05e2` — new `core/tools/abmatt` (`convert_model`, `convert_minimap`, `parse_info`)
  stages `<model>.dae` → `out.brres` and `map.obj` → `map_model.brres` so the model name
  comes from the caller and minimap bones are made only for minimaps; puts the pinned
  wimgt on PATH; refuses missing or non-plain texture references before running; treats
  ABMatt's exit-0 `ERROR`/missing-texture texts as failures; and confirms every output with
  a fully parsed `-c info` report. Shared staging helpers moved to `core/tools/staging.py`.
  Split: material edits and copy moved to P2-T05e3. 25/25 mutants (P2-T05e still 20/20);
  gate 699; broad 800; real Windows integration 3 passed in a `日本` folder (minimap
  patched by Wiimm). Commits e887f27 (CI red: unit tests found the local wimgt) + 6ef4878
  (green on both jobs).
- `P2-T05e` — new `core/tools/riistudio` (`import_brres`, `brres_to_json`,
  `json_to_brres`, `dump_presets`) stages inputs under fixed ASCII names in a private temp
  folder (the Windows rszst mangles every non-ASCII argv path, relative too) and refuses,
  before running, missing/non-ASCII/out-of-folder textures and empty preset folders, which
  rszst silently replaces or skips at exit 0. Ten new recordings from the self-made fixture;
  replay sorts thread-ordered progress frames. Split: ABMatt moved to P2-T05e2. 20/20
  mutants; gate 653; broad 752; real Windows integration 3 passed in a folder named `é`.
  Commits 9fdf093 (CI red: staged mid-mutation-probe, a planted bug caught by CI) +
  0f3c816 (restored; both CI jobs green).
- `P2-T05d` — new `wiimm_autoadd` reads auto-add search paths, builds a library from a
  `Race/Course` folder (fails when Wiimm read no standard-named archive) and checks a
  library with `-vv` against Wiimm's list of originals. `create_szs(auto_add=)` now takes
  that report and refuses a library with no original files or any wrong file before
  running, since Wiimm silently builds without (or with wrong) objects. Recordings use
  synthetic inputs only; a `realdata` test passed against the user's own library built in
  git-ignored `local_fixtures/` (459 found, 18 missed, 0 invalid). `.gitignore` now also
  guards other disc-image formats and extracted disc trees. 18/18 mutants; gate 624; broad
  720 passed/21 skipped; real Windows 4 + realdata 1 — commits 8bbbc47, fa4c6d4.
- `P2-T05c2` — new `wiimm_kcl` reads a collision file's triangle counts, ranges and
  per-surface flag tables (both tables must agree), and patches minimap positions. Because
  Wiimm reports success when a minimap model has no position bones, that case now fails;
  a reported patch that leaves the file unchanged also fails. Gate 590 passed / 3 skipped;
  broad 681; 4 new real Windows tests; mutations 15/15 (+15/12/11 earlier probes);
  CI run 40685415799 — commit 835eb15
- `P2-T05c` — new `wiimm_convert` turns KMP files into text and back and PNGs into TEX0
  textures in eight formats with chosen mipmap counts. It refuses to overwrite files itself
  (Wiimm silently does), fails on Wiimm's exit-0 script errors, and checks each written
  file's header. P2-T05c2 (KCL + minimap) split out. Gate 557 passed / 3 skipped; broad 644;
  7 new real Windows tests; 15/15 + 12/12 + 11/11 mutations; CI run 40680107361 — commit 4462aec
- `P2-T05b` — `wiimm.analyze()` returns Wiimm's JSON analysis and fails on unsupported
  files even though Wiimm exits 0 for them; `create_szs()` builds an SZS with best/fast/no
  compression, fails on Wiimm's exit-0 "file exists"/"no folder" errors and checks the
  written file; auto-add is refused until P2-T05d. Gate 519 passed / 3 skipped; broad 599;
  7 real Windows integration; 12/12 + 11/11 mutations; Ubuntu/Windows CI run 40674591849
  green. Linux Wiimm output gap recorded — commit aaeae81
- `P2-T05a` — first adapter: `wiimm.check(szs|dir)` returns typed Issues from Wiimm's
  text report, raises on `ERROR #` even at exit 0 and on unexpected exits, checks the
  summary against parsed findings, and refuses the fake's prefix-only output as
  incomplete. New real Windows directory/empty recordings; full-SHA retained inputs.
  Gate 498 passed / 3 skipped; broad 575 passed; 4 real integration; 11/11 mutations;
  Ubuntu/Windows CI run 40669729269 green. Linux Wiimm output gap recorded — commit 1ec0ddd
- `P2-T04e` — seventh executable fake replays 16 real Blender 5.2.2 Windows headless
  runs using retained Python scripts and a known-good `.blend`. It executes exactly
  verified script bytes with the test interpreter, refuses unknown inputs (121),
  mirrors measured banner/quit/error exits and checks full input SHA-256; a `bpy` import
  fails honestly under the fake. Independent review findings fixed or documented;
  11/11 mutation assertions caught; full gate 485 passed / 3 skipped, broad suite
  558 passed / 21 skipped, real Blender subset 11 passed — commit bf90cb0
  ([CI 40660325955](https://github.com/Le-Sponk/ct-studio/actions/runs/40660325955),
  Ubuntu and Windows green). Native Linux Blender operations remain unrecorded.
- `P2-T04d` — ABMatt 1.3.2 fake replays 26 real Windows operations through the runner:
  DAE/OBJ conversion, material copy/edit, info, getopt and frozen errors. Exact inputs,
  separate texture-loss marker, verified rszst setup; unrecorded states exit 121. Review
  findings fixed; 12/12 fake and 3/3 recorder mutations caught; gate 448 passed / 3 skipped,
  broad 521 passed / 21 skipped, real ABMatt integration 8 passed — commit 78f66cc
  ([CI 40645167987](https://github.com/Le-Sponk/ct-studio/actions/runs/40645167987),
  Ubuntu and Windows green). Real Linux ABMatt operations remain unrecorded.
- `P2-T04c` — rszst 5.11.5 fake replays 39 real Windows operations through the runner;
  exact DAE/four PNG bytes, observed option combinations and strict marker contents only
  (unmodelled → 121). The generated DAE has LF in Git. 7/7 review mutations caught;
  gate 401 passed / 3 skipped, Ubuntu and Windows CI green — commits 4c9f209, 3caa5f6
  ([CI 40615110381](https://github.com/Le-Sponk/ct-studio/actions/runs/40615110381)).
  Native Linux operation output remains an explicit recording gap.
- `P2-T04b` — fake wszst/wkclt/wkmpt/wimgt replay 57 recorded real operations and 22 help
  runs; real getopt errors (110/108); anything unrecorded exits 121 with nothing written;
  `fake_tools_path` installs real launchers (Windows `.exe`, Linux sh/Python) on PATH with a
  per-call log. 18/18 mutations caught; gate 308/2, broad 381/20 — commit dd99b04
  ([CI 40595338853](https://github.com/Le-Sponk/ct-studio/actions/runs/40595338853))
- `P2-T04a` — `scripts/record_tool_help.py` records full help for wszst/wkclt/wkmpt/wimgt
  (version + `help <cmd>` for 15 used commands), ABMatt and Blender through the core
  runner (LF, install folder → `<tool-dir>`, refuses unpinned versions) into
  `tests/fakes/recordings/<tool>/<version>/windows-help.json`. `tests/fakes/help_contract.py`
  parses Wiimm/clap/ABMatt/Blender help into per-subcommand flags; all 27 TOOLS.md argv
  templates + 6 prose invocations pass, misspelt/foreign flags and unrecorded subcommands
  fail; 7/7 checker mutations caught. 17 tests; Windows `check.py --all` 215 passed /
  2 skipped. Linux help recordings (except rszst) not yet captured. Commit 9d891bf —
  [CI run 40527275382](https://github.com/Le-Sponk/ct-studio/actions/runs/40527275382)
- `P2-T02b` — `core/tools/versions.py`: documented probes only (Wine/GUI never started),
  ≤8 concurrent, 10 s timeout, exit status ignored (rszst exits -1); JSON cache in the
  user config folder keyed by tool id + resolved path + size + mtime (Flatpak: app id);
  failures not cached; `force` re-check; an unwritable cache never hides a version. Also
  fixed a P2-T03 runner bug the local gate exposed: output still queued after the tool
  exited was dropped when the line callback was slow. 14 version tests + 1 runner test
  with real fake executables and recorded rszst output; Windows `check.py --all` 198
  passed / 2 skipped; broad non-network 271 passed / 20 optional skips. First CI run
  40518987302 failed on Ubuntu (test appended a NUL byte to a script fake; fixed in
  40fbb96). No real tool version probed yet (P2-T06 checkpoint). Commits 6969b1f,
  40fbb96 — [CI run 40519561490](https://github.com/Le-Sponk/ct-studio/actions/runs/40519561490)
- `P2-T03` — `core/tools/process.py`, the only spawning module in src/: `run()` takes
  absolute argv (never a shell), adds to the inherited env, streams both pipes via
  reader threads with incremental UTF-8 replacement decoding, keeps 50-line tails,
  appends a UTF-8 log, raises `ToolNotFound`/`ToolFailed`/new `ToolTimedOut`/`Cancelled`;
  `launch_detached()` for editors. Whole-tree stop on timeout, cancel, callback error
  and leftover helpers: POSIX session + `killpg`, Windows kill-on-close job assigned
  while suspended (ADR-024, `process_tree.py`). 17 tests: live order, 2×25 MB, Unicode
  cwd/argv/env/split UTF-8, timeout/cancel/grandchild heartbeat, console window, AST
  spawn scan. Windows `check.py --all` 183 passed / 2 skipped; broad non-network 256
  passed / 20 optional skips. 12/13 Windows mutations caught; Linux branch passed CI
  but was not mutation-tested. [CI run 40448766227](https://github.com/Le-Sponk/ct-studio/actions/runs/40448766227)
  passed Ubuntu and Windows. — commit c138e66
- `P2-T02a` — filesystem-only `core/tools/discovery.py`: explicit setting → PATH →
  standard Windows/Linux locations (Wiimms, Blender Foundation newest-first,
  `/opt/blender*`, `~/Applications`) → exported Flatpak `org.blender.Blender`
  (not from inside a sandbox) → opt-in `.tools/`. `ToolLocation` records source and
  `direct|wine|flatpak` launcher; Linux GUI `.exe` editors get Wine; Linux candidates
  must be executable; the environment snapshot is copied. No process is spawned
  (ADR-023). 27 focused tests (26 on Windows + a POSIX execute-bit test on Linux).
  Windows `check.py --all` 167 passed / 2 skipped; broad non-network 240 passed /
  20 optional skips. The first Windows CI run exposed a test that put a `C:\` path in
  a simulated Linux `:`-separated PATH; fixed. Pytest failures now also emit
  sanitized public annotations, because anonymous Actions logs need admin.
  [CI run 36370497638](https://github.com/Le-Sponk/ct-studio/actions/runs/36370497638)
  passed Ubuntu and Windows. No Flatpak/Wine/tool execution is claimed.
  — commits 51ef73f, a1bda6b, d6513dc
- `P2-T01` — added typed immutable `ToolSpec` with a single 15-tool table covering
  Windows/Linux executable names, seven verified version probes, upstream URLs,
  licences and usage; unknown version floors are explicit rather than guessed.
  `CustomTool` validates `{file}`/`{dir}`/`{project}` templates and builds argv
  tokens without shell splitting, including Unicode/spaced paths. Ten tests cover
  IDs, URLs, regexes, argv and invalid placeholders. Windows `check.py` seven
  steps green (140 passed / 1 optional skip); broad non-network 213 passed /
  19 optional skips. [CI run 36356549228](https://github.com/Le-Sponk/ct-studio/actions/runs/36356549228)
  passed Ubuntu and Windows with artifacts. No real editor integration was
  claimed. See [TOOLS.md](docs/reference/TOOLS.md#p2-t01-registry-metadata-and-verified-version-probes).
  — commit 157fc62
- `P1-GATE` — independent fresh-context review recorded in
  [PHASE_01_REVIEW.md](docs/reviews/PHASE_01_REVIEW.md): no Must, three Should
  fixed with tests (per-package coverage enforcement, logging on GUI startup,
  atomic/no-clobber screenshot publication). Reviewer verified three scratch
  mutations and inspected Windows light/dark/150%/About screenshots.
  Post-fix Windows `check.py --all`: 130 passed / 1 optional skip, seven steps
  green; integration 71 passed / 6 optional skips; broad non-network 203 passed /
  19 optional skips. [CI run 36353987367](https://github.com/Le-Sponk/ct-studio/actions/runs/36353987367)
  passed Ubuntu and Windows with two artifacts. Linux Mint screenshot pixels
  remain optionally deferred; real-tool/network skips are not green integrations.
  No human checkpoint at Phase 1: HC1 follows Phase 5. — fixes 35fc071,
  gate tag `phase-01-done`
- `P1-T08` — added a truthful 13-line project description and developer quick start
  (`README.md`), short `CONTRIBUTING.md`, canonical verbatim GPLv3 `LICENSE`
  (matched GNU + mirror, SHA-256 in ADR-009), and a development inventory in
  `THIRD_PARTY_NOTICES.md` that does not assert external-tool redistribution rights.
  Expanded existing `docs/dev/BENCHMARKS.md` with baseline guidance and measured a
  second Windows 200 MiB hash at **0.397 s**; the Mint pass had no timing. Eight
  docs tests assert links, commands, dependency coverage, and exact legal text.
  `uv sync --locked`, `ctstudio --version`/`--help`, offscreen PNG, benchmark, Windows
  gate **125 passed / 1 optional skip** and full non-network suite **195 passed /
  19 optional-tool skips**. GitHub [run 36343094142](https://github.com/Le-Sponk/ct-studio/actions/runs/36343094142)
  succeeded on Ubuntu and Windows. The optional Mint screenshot inspection was
  deferred by the user and does not block the phase gate. — commit 65887f7
- `P1-T07` — cross-platform GitHub CI (`ci.yml`) with locked uv, Qt prerequisites,
  coverage and screenshot artifacts; scheduled/manual `integration.yml` selects network
  tests on both OSes. A JUnit reporter publishes exact selected-test skip reasons in logs,
  job summary and public annotations and fails instead of producing an empty green job
  (ADR-022). **Windows:** gate 117 passed / 1 optional skip; full non-network suite
  190 passed / 19 optional-tool skips; actionlint 1.7.12 clean. Main
  [run 36341555661](https://github.com/Le-Sponk/ct-studio/actions/runs/36341555661)
  passed on Ubuntu and Windows with both artifacts. A temporary branch-scoped
  [integration probe 36341608296](https://github.com/Le-Sponk/ct-studio/actions/runs/36341608296)
  ran pytest and uploaded JUnit on both OSes, then deliberately failed the reporter:
  public annotations state `wine not installed` for the selected test and a separate
  `moderngl not installed` collection skip. Probe branch removed; main retains
  nightly/manual triggers. First scheduled run has not yet occurred. See
  [remote evidence](tests/fakes/recordings/github-actions/p1-t07-remote.txt). — commit 14bc60b
- `P1-T06` — minimal Qt Widgets dashboard (no project yet), Help → About with package
  version, GPL-3.0-or-later and third-party-notices placeholder; native Qt palette reacts
  to light/dark changes. No-argument `ctstudio` launches GUI; `--offscreen-smoke <png>`
  forces offscreen, creates a valid PNG under a Unicode/spaced path and refuses to
  overwrite existing user work. `--version` and `--help` remain Qt-free (`-X importtime`
  showed no PySide6/shiboken6). Windows offscreen font database was empty, so ADR-021
  adds an installed-system-font fallback; first tofu screenshot replaced by readable
  light/dark/150% dashboard and light/dark About screenshots, inspected in
  `tests/artifacts/screens/`. **Windows evidence:** `uv run python scripts/check.py` exit 0:
  109 passed / 1 optional fixture skip / 92 deselected; pyright 0 errors, 3 import
  contracts, xenon/vulture green. Full non-network suite: 182 passed / 19 optional-tool
  skips / 1 network deselected. 7 focused GUI tests, screenshot CLI run, budgets, local
  links and `git diff --check` pass. Linux/CI offscreen fonts unverified until P1-T07.
  — commit aefa306

- `P1-T05` — OS/user-directory/sandbox probes, atomic app-managed writes, backed-up user
  replacements, resolved-path containment and lazy, cached, streamed BLAKE2b fingerprints.
  Tests cover Unicode/spaced paths, symlink escapes, failure preservation, unique backups,
  Windows concurrent writes (10 consecutive stress runs), stale hash detection and the
  metadata fast path. **Windows evidence:** `uv run python scripts/check.py` exit 0:
  102 passed / 1 optional fixture skip / 92 deselected, pyright 0 errors, 3 import
  contracts, xenon/vulture green. Full non-network, non-slow suite: 174 passed / 1
  optional moderngl skip / 20 deselected. 200 MiB streaming-hash benchmark:
  0.394 s, digest checked, Windows 11 / Python 3.12.14; see
  [BENCHMARKS.md](docs/dev/BENCHMARKS.md). 14 focused tests, function/file budgets,
  `git diff --check` and local doc links pass. Linux unverified until CI/Mint.
  — commit ba8aa1e

- `P1-T04` — `core/errors.py` adds `CTStudioError(user_message, hint, details)` and typed
  `ToolNotFound`, `ToolFailed`, `ProjectError`, `ManifestError`, `BuildError`, `Cancelled`,
  `ParseError`; `str(error)` shows an actionable next step but never raw stderr or private
  diagnostics. `core/logging.py` adds package-scoped `get_logger(__name__)` and
  `configure_logging()` with `platformdirs.user_log_dir("ctstudio")`, UTF-8 JSON-lines,
  UTC timestamps, 5 MB/3-backup rotation, optional CLI stderr, and safe reconfiguration
  that closes only CT Studio-owned handlers (Windows file handles). Xenon now **runs** on
  real core modules. **Windows evidence:** `uv run python scripts/check.py` exit 0,
  88 passed / 1 optional fixture skip / 91 deselected, 3 import contracts kept,
  pyright 0 errors, xenon + vulture green. Full suite `pytest -m "not network" tests`:
  160 passed / 19 optional-tool skips / 1 network deselected. 15 new errors/logging
  tests cover formatting, private details, Unicode paths, real JSON lines, rotation,
  console duplication and optional default path; `test_check` now asserts xenon wakes
  when core has implementation. 3/3 valid mutations caught (hint display, raw Unicode,
  rotation). Budgets and local doc links pass. Linux unverified until CI P1-T07 / Mint.
  — commit 72a4040
- `P1-T03` — Three import-linter 2.15 forbidden contracts: core↛GUI/CLI/PySide6,
  CLI↛GUI, application↛external `spikes`. Added importable `core`, `cli`, `gui` package
  markers (needed before the linter can evaluate them); no implementation moved from T04/T06.
  The gate's xenon step still says **SKIP** until core has actual modules. AST tests scan
  future `blender_bridge` sources for imports beyond stdlib/`bpy` and all app/scripts/tests
  imports for `spikes`. Gate child PATH now prefers its venv so pyright resolves packages
  when checking scratch trees. **Windows evidence:** `lint-imports --no-logo --no-cache`:
  3 kept / 0 broken, exit 0; `check.py`: 72 passed / 1 fixture skip / 91 deselected,
  0 pyright errors, exit 0; full suite: 144 passed / 19 optional-tool skips /
  1 network deselected. 12 architecture tests (seven forbidden import fixtures incl.
  relative and nested Qt, actual `check.py` rejection of `import PySide6` in core,
  Blender bridge/spike AST fixtures, repository scan) + gate PATH test; 5/5 contract/
  scanner mutations caught. `git diff --check`, budgets, and 24 local doc links pass.
  Linux unverified (CI P1-T07 or Mint). — commit 83f3184
- `P1-T02` — Real `scripts/check.py`: ruff format/check, pyright, import-linter, pytest
  (excludes `integration`, `slow`, `realdata`, `network`), xenon on core, vulture. Fail-fast by
  default, `--all` collects all failures, `--fast` skips pyright + coverage. Every step has
  duration, timeout, status and failure output; absolute venv tool paths + child `PYTHONPATH`
  support a different working tree. `pyright[nodejs]` ships Node in the dev venv (no global Node
  or network bootstrap). Folded `pytest.ini` and `ruff.toml` into `pyproject.toml` (strict marker
  registration; pyright strict on core), added root `.importlinter` (P1-T03 contracts) and an
  empty `vulture_whitelist.py` (moved from P1-T08). Xenon says **SKIP** until `core/` exists in
  P1-T04, not a false green; import-linter reports **0 contracts** until P1-T03.
  **Windows evidence:** `uv run python scripts/check.py`, `--fast`, and `--all`: exit 0;
  59 passed / 1 skipped / 91 deselected in default gate, 0 pyright errors; full suite
  `pytest -m "not network" tests`: 131 passed / 19 skipped / 1 deselected (same optional-tool
  skips as P1-T01: Dolphin, Xvfb/Wine, moderngl). 6 new gate tests cover broken sample,
  fail-fast, `--all`, `--fast`, timeout/missing tool and `network`+`integration` deselection. 3/3 mutations caught.
  `uv lock --check`, `ruff format --check`, `git diff --check` and 18 STATUS local links green.
  **Linux not run** — CI P1-T07 or Mint checkpoint. — commit 980bbd3
- `P1-T01` — `pyproject.toml` (src layout, `uv_build` backend, Python `>=3.12,<3.14`, entry point
  `ctstudio.__main__:main`), `.python-version` 3.12, committed universal `uv.lock` (51 packages:
  PySide6 6.11.2, numpy 2.5.3, Pillow 12.3.0, tomli-w 1.2.0, platformdirs 4.12.0, watchfiles 1.3.0
  + the ADR-010 dev group). Minimal stdlib-only `ctstudio/__main__.py` (`--version`; no args prints
  help until P1-T06). **ADR-020** covers `tomli-w`, `platformdirs` and the `uv_build` backend (rule 5).
  `.gitignore` gains dev-tool caches. Evidence (Windows 11, uv 0.12.19, CPython 3.12.14):
  `uv sync` exit 0 (≈23 s first time); `uv run ctstudio --version` → `ctstudio 0.1.0.dev0`, exit 0;
  fresh `uv sync --locked` in a path with a space **and** `é` → exit 0, same output; `uv lock
  --check` 0; ruff check/format 0; pyright on new code 0 errors; `git diff --check` 0. Full suite
  through the project venv: **125 passed, 19 skipped** (P0-T13 baseline 120/19 + 5 new tests); the
  skips are unchanged (Dolphin, Xvfb/Wine, moderngl). 3/3 mutations caught (eager Qt import,
  hard-coded version, wrong entry point). `pytest.ini`/`ruff.toml` intentionally stay until P1-T02
  folds them into `pyproject.toml`. **Linux not run** — see gaps. — commit dc97f92
- `P0-T13` — Re-bootstrap and re-verify on **native Windows 11**. `bootstrap_tools.py` now works
  on Windows from scratch (220 s; second run 0 s): ABMatt's Windows zip is an NSIS installer,
  now **expanded with a pinned 7-Zip 26.03, never executed**; RiiStudio's release zip is an
  optional tool (`--only riistudio`). New `scripts/tool_paths.py` gives spikes/tests one
  platform-aware tool path (`.exe`, absolute argv — Windows `CreateProcess` ignores `env` PATH).
  The fixture generator now also writes `course.kcl` (a fresh clone could not run S1/S3b/S5).
  Native results: **S1–S5 identical to Linux**; rszst's `exit(-1)` is **0xFFFFFFFF, not 255**
  (ABMatt too); **non-ASCII paths are a Windows-only failure class** — rszst refuses them (cwd +
  bare-name workaround measured), RiiStudio loads nothing silently, ABMatt crashes after writing.
  S7 native: all four editors open argv paths, **none single-instance (RiiStudio now measured)**,
  none registers a file association. `.gitattributes` LF (d194d80). HC1 now uses a fresh Mint
  clone (container workarounds demoted); HC2 has an explicit renamed-material warning item.
  120 passed / 19 skipped on Windows (Dolphin, Xvfb/Wine, moderngl absent); 5 new Windows path
  tests, 3/3 mutations caught. **Linux not re-run** (no machine/CI reachable) — see gaps.
- `P0-T12` — Phase 0 wrap-up **and gate**. Added ADR-017 (editors are launch-only) and
  ADR-018 (test launches use an extracted game folder); synced ARCHITECTURE §9; wrote the six
  HC0 questions with recommendations. **An independent fresh-context review found two
  surviving mutations**, both now fixed: ADR-018's "a bad DOL header boots as an executable"
  was **false** — the executable fallback is selected by an invalid `sys/boot.bin`, and a DOL
  with a zeroed entry point still boots as a disc — and the nine S2 tests were passing against
  a **stale gitignored findings file** (probe made unrunnable, still green in 0.02 s; S3b had
  the same trap). Also fixed: `pytest.mark.timeout` was inert project-wide (plugin never
  installed, 5 files had no mark), RiiStudio's "single instance" cell was never probed, the
  native-Windows rows over-claimed in a table headed "verified by real GUI launches", and S8's
  counts were wrong (13 tests, not 11; 5/6 mutations, not 6/6 — now genuinely 6/6).
  125 passing + 2 wine-skipped, excluding `network`. TD-002..TD-004 logged.
  [PHASE_00_REVIEW.md](docs/reviews/PHASE_00_REVIEW.md) — commit 53d432c
- `P0-T11` — Spike S8 (Dolphin test-launch options): both viable routes measured against a
  real Dolphin (`master 2503`), not its README. **Recommendation: the extracted game folder**
  — `--exec=<game>/sys/main.dol` boots as a disc and installing a build is a plain file copy
  over `files/Race/Course/<slot>.szs`. Traps: `--exec=<folder>` is rejected outright, and a
  half-extracted folder (short/missing `sys/boot.bin`) boots the DOL as a bare *executable* with
  no file system, which looks like success, so P11 must check the `Booting from disc:` log line
  rather than the exit code. Dolphin also
  has a **GUI-free Riivolution route** (its own `dolphin-game-mod-descriptor` JSON, `type`
  and `version` both enforced) — now P11-T02b, with one caveat that shapes the design: a
  patch whose XML is missing, malformed, or scoped to another game id **still boots, exit 0,
  silently**, so CT Studio must validate its own XML and never report "launched" as
  "patched". Also measured: `dolphin-emu --batch` does **not** fail cleanly on a missing file
  (it sits on a modal panic dialog), while `dolphin-emu-nogui` exits 1 with the message.
  MKW-SP "My Stuff" was not probed — it needs the MKW-SP distribution, so it stays a manual
  path. Fixture is synthetic: no MKW data exists here, so whether a patched slot actually
  loads is an HC3 item. 13 integration tests, 6/6 mutations caught.
  [SPIKES.md §S8](docs/dev/SPIKES.md#s8--getting-a-built-szs-into-a-running-game-p0-t11) — commit 754161f
- `P0-T10` — Spike S7 (external editor launch contracts): all five editors launched for
  real under Xvfb, four under Wine. **Every one opens a positional file path and none is
  single-instance**, so "Open in…" is one file and one process per launch — BrawlCrate's
  second argument is a *node path inside* the first file, Blender's replaces the first.
  Three traps: Lorenzi's editor has **no flag parsing** (an option before the path is
  opened as the file, silently showing `[New File]`); **a live process is not a loaded
  file** (RiiStudio kept an empty window up after failing on ABMatt's BRRES with the S3b
  U16 error, no dialog); and two of the five never name the file in the title. Wine is now
  measured: **win32 + dotnet48 + win10** for BrawlCrate/KMP Cloud, **win64** for RiiStudio
  and Lorenzi's Windows build. `course.kcl` auto-load confirmed by pixels.
  9 integration tests, 6/6 mutations caught.
  [SPIKES.md §S7](docs/dev/SPIKES.md#s7--external-editor-launch-contracts-p0-t10) — commit 1307833
- `P0-T09` — Spike S6 (preview rendering stack): **ADR-008 Accepted** — moderngl in a
  `QOpenGLWidget` works; headless GL is 4.5 core, a 200k-triangle VBO is 13.7 MB and
  uploads in <0.04 s. **`QT_QPA_PLATFORM=offscreen` cannot create a GL context at all**,
  so viewport tests need `xvfb-run` + `xcb` (TESTING_STRATEGY §5 and P9-T01 updated).
  ~10 fps on llvmpipe is a software-rasteriser floor, **not** a verdict on the §15
  budget — that needs real hardware at HC3. 6 integration tests, 4/4 mutations caught.
  [SPIKES.md §S6](docs/dev/SPIKES.md#s6--preview-rendering-stack-p0-t09) — commit 26a2c5e
- `P0-T08` — Spike S5 (headless minimap): KCL → `wkclt decode --kcl-script` filter →
  ABMatt is the recommended path for P8-T03; the add-on export is the Blender-authored
  alternative. **rszst cannot make minimap bones at all**, so ADR-004 gains a
  component-level exception. Key trap: ABMatt keys `posLD`/`posRU` off the **destination
  filename**, so an MDL0 named `map` is not evidence of a working minimap, and
  `wszst minimap` reports a boneless file only by printing nothing at exit 0.
  8 integration tests, 5/5 mutations caught.
  [SPIKES.md §S5](docs/dev/SPIKES.md#s5--headless-minimap-p0-t08) — commit c09be45
- `P0-T07` — Spike S4 (preserving external material edits): **ADR-012 Accepted** —
  capture with `rszst dump-presets`, reapply with `import-brres --preset-path`. All three
  candidate routes restore the edit, so failure modes decided it: ABMatt copy/paste
  **deletes the orphaned texture** on a renamed material at exit 0 and its `-a` flag
  cannot disable that in 1.3.2. Presets miss silently, so P7-T07 must report orphans
  itself. 10 integration tests, 5/5 mutations caught.
  [SPIKES.md §S4](docs/dev/SPIKES.md#s4--preserving-external-material-edits-p0-t07) — commit eae0ba3
- `P0-T06b` — Spike S3b (BRRES backend bake-off): **ADR-004 Accepted** — rszst imports,
  ABMatt post-processes, both platforms. Decided by a one-way interop wall: rszst cannot
  read an ABMatt BRRES. 14 integration tests, 4/4 mutations caught.
  [SPIKES.md §S3b](docs/dev/SPIKES.md#s3b-fixture-bake-off-and-backend-decision-p0-t06b) — commit 5f96d10
- `P0-T06a` — built RiiStudio Alpha 5.11.5 CLI on Linux without source patches;
  pinned build recipe, nine CLI recordings and ten integration tests. 68 tests pass,
  ruff clean, overwrite mutation caught. [SPIKES.md S3](docs/dev/SPIKES.md#s3-brres-backend-bake-off-p0-t06a--p0-t06b).
  Help and argument errors both exit 255; conversion/default decision stays in S3b.
  Overall redistribution licence unconfirmed. — commit 08bf2dd
- `P0-T05` — Spike S2 (headless Blender exports): add-on pinned as a submodule at
  v1.12.0; all six exports (KCL x2, DAE x2, OBJ, minimap BRRES) run headlessly via
  operators. [SPIKES.md §S2](docs/dev/SPIKES.md). 10 integration tests, 2/2 mutations
  caught. Minimap BRRES verified by `wszst minimap`. — commit 3a6a453
  **Follow-up (2026-09-19):** the two accepted wishlist items were implemented upstream
  and merged as add-on PR #1 (`ffa905f`); submodule pin bumped and P6-T01 rewritten to
  use the callable API. Also fixed five latent add-on defects — `os.popen` shell
  injection in KCL encoding, ABMatt exit codes ignored (stale BRRES republished),
  child collections skipped by active-collection minimap export, non-mesh objects
  counted in selection-only KCL, and the `blender -b` scripts exiting 0 on failure.
  Verified on Blender 4.2.23 LTS **and** 5.2.2 LTS.
- `P0-T04` — Spike S1 (Wiimms assemble & check): `spikes/s1_wszst.py` +
  [SPIKES.md §S1](docs/dev/SPIKES.md) + adapter command table in TOOLS.md.
  Found that `wszst check`'s exit code is not pass/fail and that `analyze --json`
  supersedes `slots`. 11 integration tests, 3/3 mutations caught. — commit 5688ad1
- `P0-T03` — synthetic fixture track: `scripts/fixtures/` generates two `.blend` variants,
  7 PNGs and a valid `course.kmp` in 0.85 s (budget 60 s), deterministically. Proved with
  the real tools: add-on exported 5 KCL objects / 292 triangles, `wkclt flags` confirmed
  all five flag types. 38 unit tests, 3/3 mutations caught. — commit 1d44633
- `P0-T02` — `scripts/bootstrap_tools.py` + `scripts/tool_catalogue.py` install Wiimms
  2.42a, Blender 5.2.2 LTS and ABMatt 1.3.2 into `.tools/` with checksum verification.
  Fresh run 55 s, second run 0.35 s no-op; 22 unit tests, 3/3 mutations caught.
  [TOOLS.md](docs/reference/TOOLS.md) — commit cbbb5f4
- `P0-T01` — environment audit: Debian 13.4 x86_64 container, root apt works, all four
  download origins reachable, Mesa llvmpipe gives GL 4.5 core via surfaceless EGL and
  Xvfb, no Python 3.12 yet. [ENVIRONMENT.md](docs/dev/ENVIRONMENT.md) — commit b69cc17

## Plan changes
- 2026-12-23 P7-T07c split into c1 (the Materials window shows kept edits and forgets them)
  and c2 (Keep & capture there): the window's worker flow, its table marking and both actions
  with their GUI tests are well over one ~400-line leaf.
- 2026-12-23 P7-T07 split into a (capturing edits, core and CLI), b (forgetting captured
  edits per material) and c (Keep & capture and Forget in the Materials window): reapplying
  captured presets and "captured edits win" already exist (P7-T05); together the rest is
  well over one ~400-line leaf.
- 2026-12-21 P7-T06b split into b1 (the ABMatt command file) and b2 (`extra_import_args`).
  Agent decisions for b1 (owner may overrule): `post_import_commands` names the file, else
  `overrides/course_model.abmatt` runs when it is there; it runs after CT Studio's material
  settings, so its lines win; without ABMatt the build stops instead of leaving it out; a
  named file that is missing or not UTF-8 stops the step; the file's text is in the step's
  cache key.
- 2026-12-21 P7-T06c split into c1 (hooks run, allowed once, CLI) and c2 (the Build page's
  question). Owner 2026-12-21: hooks run only once allowed per project (asked again when a
  script changes); a failing hook stops the build. Agent decisions for c1 (owner may
  overrule): full builds only; they run every build; `TS_OUTPUT` added for post_build;
  the command goes by the file ending; a ten-minute limit; the trust lives in the user's
  config folder, never in the project.
- 2026-12-21 P7-T06b2 agent decisions (owner may overrule): `extra_import_args` go to the
  import of the tool the build uses and are checked against it before anything is built
  (whole long names and `=` values for RiiStudio CLI; ABMatt's convert words); refused:
  the model name, mipmaps, captured edits, `--scale`, `--brawlbox-scale` (collision keeps
  Blender's size), `--merge-mats`, `--moonview`, `patch`, `--ai-json`, `--help`; edited in
  the project file only; in the step's cache key.
- 2026-12-21 P7-T06 split into a (`[build] extra_wszst_args`: checked, passed to `wszst
  create`, in the cache key), b (the ABMatt command file `overrides/course_model.abmatt` and
  `extra_import_args`) and c (the `post_stage` and `post_build` hooks with their environment
  variables). Agent decisions (owner may overrule): an argument must be a whole long option
  name `wszst create` 2.42a knows, with any value after `=`; the options CT Studio sets
  (where the file goes, compression, archive type, auto-add, `--test`, `--zero`, the wszst
  cache options, information-only) are refused naming the setting to use; a problem stops the build before any step runs;
  they stay edited in the project file (Settings → Advanced shows them and any problem).
- 2026-12-21 P7-T05e split into e1 (the Materials window's filter and LOD bias from the built
  model) and e2 (the build-run decisions, after the owner answers); the Textures window's
  tiling stays from the export and the overrides, as the build decides mipmaps, until
  captured edits change the build (P7-T07) (agent, owner may overrule).
- 2026-12-21 P7-T05d2 (release builds optimise the course model) moved to Phase 13: the
  d1 measurement found `rszst optimize` gains nothing on models rszst makes (no fewer
  facepoints, same size) and grows with the square of the size, so running it in every
  release build costs time and risk for nothing; Phase 13 runs it only if real tracks show
  a gain (agent, owner may overrule; P7-T05d1 review).
- 2026-12-21 P7-T05d split into d1 (measure `rszst optimize`, record it, the adapter and the
  backends' operation) and d2 (release builds run it; ABMatt warns; the release-build
  integration test): together they pass the leaf budget (agent, owner may overrule; phase
  file P7-T05d).
- 2026-12-21 P7-T05b2: `ctstudio doctor` keeps checking tools without a project (it cannot
  know a project's backend); the course model card and `ctstudio status` list the chosen
  backend's tools instead (agent, owner may overrule; review 1 of P7-T05b2).
- 2026-12-21 P7-T05b split into b1 (the `stage:course_model` step and its planning, fake
  tools), b2 (component status lists the chosen backend's tools) and b3 (real-tool builds,
  with a3's moved test): together they pass the leaf budget. The backend's optional tools
  (ABMatt, wimgt, wszst on the RiiStudio route) are used when found and otherwise reported by
  the run (agent, owner may overrule; phase file P7-T05b).
- 2026-12-21 P7-T05a3 (course model pipeline run): the real-tool test moves to P7-T05b, as
  the phase file allowed, and the leaf stays one piece at about 570 changed lines with tests
  (the notes belong with the run that makes them); the run also builds without material
  settings when ABMatt is missing (the P7-T05 plan's warning) and reports captured edits for
  materials the model no longer has (agent, owner may overrule; phase file P7-T05a3).
- 2026-12-20 P7-T05 split into a1 (preparing the export: rszst silently swaps JPG/TGA and
  pictures over 1024 px for a stand-in, measured), a2 (texture specs), a3 (pipeline run:
  import, formats, rules, model check, staging without `.bak`), b (build graph, backend choice, caching), c (card),
  d (release optimise), e (windows reading the built model; build-run decisions): no part is
  built in auto mode yet, and together they pass the leaf budget. The ABMatt command file
  moves to P7-T06; JPG/TGA converted, wrong sizes resized or listed, RiiStudio without
  ABMatt warns, a missing named backend stops, optimise only warns, the end-to-end test uses
  the collision as a file (agent, owner may overrule; phase file P7-T05).
- 2026-12-18 P7-T04d3: the Materials window opens from the Project menu like the Textures
  window (the plan said the course model card); "Open in BrawlCrate/RiiStudio" moves to
  P7-T07 with the capture it feeds; unnamable names are shown from P7-T05, the first place
  they are known (agent, owner may overrule; phase file P7-T04d3).
- 2026-12-18 P7-T04d split into d1 (materials service), d2 (table model) and d3 (window), as
  P7-T03a–c; filter and LOD bias move to P7-T05, which builds the course model they are read
  from (agent, owner may overrule; phase file P7-T04d).
- 2026-12-18 P7-T04c split into P7-T04c1 (wrap in the project file and the material rules;
  texture tiling in the Textures window) and P7-T04c2 (applying wrap through the backends,
  confirmed with the reader): one change would pass the leaf budget (agent).
- 2026-12-18 P7-T04b keeps the Textures window's tiling unwired: no course model is built
  before P7-T05 and both importers repeat every layer, so passing it changes nothing yet;
  P7-T04c passes it from the effective wrap (agent; phase file P7-T04b).
- 2026-12-18 P7-T04 split into P7-T04a (material rules, core, applied through the backend),
  P7-T04b (material layers in the BRRES reader; texture tiling from wrap), P7-T04c (applying
  wrap U/V) and P7-T04d (Materials window, d1 service/model + d2 window). Left out (agent
  decision, owner may overrule): min/mag filter and LOD bias as rules (not verified to apply;
  shown read-only) and lightmap/fog flags (no backend applies them). `cutout` = not translucent.
- 2026-12-18 P7-T03b split again: the Qt table model with its edits and filters (`textures_model`,
  about 220 lines) stays P7-T03b; the window, its menu entry and pictures become P7-T03c
  (about 300 lines). Together they are over the ~400-line limit for one reviewable change.
- 2026-12-18 P7-T03 split into P7-T03a (texture rows, overrides, thumbnails; no widgets) and
  P7-T03b (the Textures window). Its acceptance "rebuild uses it (verified via `inspect`)"
  moves to P7-T05, because no build step encodes course textures before the course-model
  node exists. Agent decision (owner may overrule, see the P7-T02 question): until P7-T04
  reads material wrap modes, every course texture counts as tiling, so mipmaps are
  recommended for all of them, as Wiimm's and ABMatt's defaults do.
- 2026-12-14 P7-T01d, decided by the agent (owner may overrule): (1) the ABMatt backend
  changes texture formats through the P7-T01c Wiimm route instead of refusing (measured on
  one ABMatt conversion: MDL0 byte-identical, reader and ABMatt read it, `wszst check`
  passes); ADR-004 amended. (2) Its import gives the mipmap count `ImportOptions` asks,
  with rszst's rule, by re-encoding differing textures from their pictures through the same
  route (ABMatt's `set tex0 mipmapcount` ignores the selector); that needs wszst, else the
  import is refused before delivering. (3) New `Operation` `reapply_material_state` for the
  refusal of captured edits. (4) A P7-T01c defect found while measuring is fixed in this
  leaf: swapped TEX0s kept the work file's name inside, so an ABMatt edit after a format
  change dropped those textures (both backends). The owner may want it as its own commit.
- 2026-12-14 P7-T01b, decided by the agent: `apply_material_settings` with settings that
  change nothing returns without a tool, so a build with no material rules does not fail on a
  machine without ABMatt; any real change still raises `BackendUnsupported` (SET_UP_ABMATT).
  Owner may ask for an always-refuse rule instead.
- 2026-12-13 P7-T01 split into T01a (interface, BRRES reader for `inspect`, backend choice),
  T01b (default backend: rszst imports, ABMatt post-processes), T01c (texture formats on the
  default backend; route to be measured) and T01d (ABMatt fallback backend): an interface, a
  reader and two backends are more than one reviewable change (225 → 228 planned tasks).
  Decided by the agent (follows ADR-012/S4): captured edits are reapplied by `import_model`
  (`ImportOptions.material_state`), so the interface has no separate `reapply_material_state`;
  P7-T05's pipeline text says so. Measured: rszst reads an rszst model ABMatt only edited.
- 2026-12-08 P6-T07 (stretch, needs the owner's approval) stays open after its proposal
  (`docs/dev/ADDON_LIVE_LINK.md`); P6-GATE goes ahead without it. Approving splits it into
  parts after the gate; rejecting closes it as not done.
- 2026-12-07 P6-T05 split into T05a (Blender source card: last export, Open in Blender, Export
  now, Review mapping…) and T05b (rebuild when the .blend is saved: watching, debounce, one
  queued build, a per-project option): more than one reviewable change (224 → 225 planned
  tasks).
- 2026-12-07 P6-T04 split into T04a (bridge failures and add-on warnings as Issues) and T04b
  (scene checks: unflagged meshes, images, coordinates beyond ±131071, Collada meshes without
  a material; new Blender-side measurements and manifest fields): more than one reviewable
  change (223 → 224 planned tasks).
- 2026-12-04 P6-T02 split into T02a (inspection job), T02b (suggested mapping, core) and
  T02c (mapping review dialog): one session each (220 → 222 planned tasks).
- 2026-11-30 P6-T01b split into T01b1 (runner logic, tested with a stand-in scene) and T01b2
  (the `bpy` scene and entry script, integration test) (219 → 220 planned tasks).
- 2026-11-29 P6-T01 split into T01a-T01d (schemas, run_job inside Blender, launching from
  core, preview mesh): one session each (216 → 219 planned tasks). Format 1 of the bridge
  files leaves out materials, object names and skip reasons (ARCHITECTURE §12): the add-on
  does not return them; they can be added later as optional fields.
- 2026-11-26 Owner answered D1-D5: D1 pin a build bar to the window bottom (T10b); D2 one
  line shortened in the middle, full path on hover and Copy, the started notice relative to
  the project (T10c); D3 a card's note says only what is new and stays until that card
  changes, the duplicate "Copy path" button goes (T10e); D4 inline messages plus "Copy
  details" when details exist, a dialog only for unexpected crashes (T10f); D5 not for now:
  P5-T10g leaves Phase 5 and becomes P13-T09, which asks the owner again after hands-on
  testing (216 planned tasks unchanged).
- 2026-11-25 P5-T10 split into T10a-T10j (207 → 216 planned tasks). Open owner questions,
  asked 2026-11-25, unanswered; each gates its leaf (recommended first):
  D1 (T10b) build buttons: pin a build bar to the window bottom / put them in the header
  row / leave as is. D2 (T10c) long paths: one line shortened in the middle with the full
  path on hover and Copy, the started notice relative to the project / wrap at folder
  separators (no longer selectable) / wrap only the notice. D3 (T10e) cards: note says only
  what is new and stays until that card changes, and drop the duplicate "Copy path" button /
  fix the note, keep both buttons / fix only the wording / leave to Phase 13. D4 (T10f)
  errors: inline messages plus "Copy details" when details exist, a dialog only for
  unexpected crashes / a dialog for every failure / only the crash dialog. D5 (T10g) window
  size and position: remember in settings.json, clamped onto the screen / in Qt's store
  (Windows registry) / no. TD-022's owner moves: its core (Tools buttons in two rows, Tab
  leaving the Tools table, 132 % stretch) to P5-T10i, the widest-font sweep (144-162 %,
  page list and Editors tabs) to P13-T06. Decided by the agent (low stakes): the closing review goes in
  `docs/reviews/P5_T10_UX.md`, linked from the P5-GATE review.
- 2026-11-25 P5-T09 split into T09a (flow to issues) and T09b (Open in… and screenshot
  review): about 340 lines in one leaf. 206 → 207 planned tasks (the parent now counts
  through its two leaves).
  Owner answered the same day: "Ready statuses" for now = assigned parts "your own file",
  Objects "ready", every other card pinned; full Ready waits for the generation phases.
- 2026-11-24: Split P5-T08e (Advanced page) into e1 (tool commands in the build log, plus
  the reserved `extra_wszst_args` shown read-only), e2 (how many build logs each project
  keeps) and e3 (developer mode: the stall watchdog from the next start). One setting per
  leaf, each with its own taking-effect proof; e2 changes core build code. Planned tasks
  204 -> 206.
- 2026-11-23: Owner answers for P5-T08 (asked at the split): P5-T08d Appearance offers the
  colour scheme only (Follow system, Light, Dark); P5-T08e shows the reserved
  `[build] extra_wszst_args` read-only, labelled not used yet (P7-T06 wires it). P5-T08b's
  text corrected: the project file is `ctstudio.toml` and saves never keep comments
  (ADR-020); the page saves explicitly (one backup per save).
- 2026-11-23: Split P5-T08 (Settings dialog) into a (one Settings window with a page list,
  Tools and Editors moved into it, the owner's choice), b (Build page: the project's build
  settings), c (Build page: parallel steps on this computer), d (Appearance), e (Advanced) and
  f (original-criterion map and guide). Five pages, two storage places (project file and
  settings file) and the window move exceed one ~400-line leaf. Open owner questions, asked
  2026-11-23 and unanswered: Appearance contents (d) and whether the reserved
  `extra_wszst_args` appears before P7-T06 (e); both are settled before those leaves start.
  The original text stays above the children; P5-T08 closes only through f's map.
- 2026-11-19: Split P5-T07f into f1 (default-editor choices in a new Settings → Editors…
  window), f2 (custom editor programs) and f3 (Wine-prefix choices plus the combined f
  criterion map). Each is its own form, validation and visual evidence over the same
  settings file; together they exceed one ~400-line leaf. All original f criteria stay
  above the children; f, T07 and HC1 stay open (197 → 199 planned tasks).
- 2026-11-18: Split P5-T07e into e1 (card Open in… action, choice dialog and dispatch, with
  room-making extractions) and e2 (missing-tool navigation to the Tools page, main-window
  extraction, visual/keyboard evidence and the combined e criterion map). Both together exceed
  one ~400-line leaf; all original e criteria stay above the children. e/T07 and HC1 stay open.
- 2026-11-16: Split P5-T07d into d1 immutable editor-choice preparation, d2 extension of
  the existing joined owner and d3 application/result guards plus original-criterion audit.
  Catalogue/discovery/settings error matrices and lifecycle/application acceptance exceed
  one ~400-line leaf. All original d criteria remain above the children; preparation alone
  adds no executor/menu or application worker/lock guarantee. d/c/T07 and HC1 stay open.
- 2026-11-16: Split P5-T07c3c into c1 (fresh saved-choice routing boundary) and c2
  (real-process saved-choice acceptance plus combined original-criterion review). Full routing,
  corruption/error/namespace tests and two native/Wine process oracles exceed a small one-leaf
  change; keep the API/contract review separate from the combined acceptance closure. No scope
  removed; c3c/c3/b/c/T07 and HC1 remain open until their own criteria are verified.
- P5-T07c3b is split into b1 checked complete-argument Wine boundary and b2 custom Wine
  placeholder/public-dispatch integration. Shared runtime validation and executable native/
  Wine/refusal matrices exceed one ~400-line leaf. Original b criteria are retained above
  b1/b2 and must be rerun together before b closes; settings facade, UI and HC1 are unchanged.
- P5-T07c3 is split into c3a native custom dispatch, c3b custom Wine argv/runtime validation,
  and c3c fresh saved-choice dispatch. One combined adapter/facade and executable native/Wine/
  settings/refusal matrix exceeds a ~400-line leaf. Original c3 acceptance stays above the
  new child checklists; none removed. Native-only c3a does not close c3/c/T07 or imply UI,
  Wine operation, saved-choice wiring or the original before-offering/HC1 proof.
- P5-T07c is split into c1 validated custom-tool settings, c2 Wine-prefix settings and c3
  explicit native/Wine custom dispatch: combined code and executable acceptance exceed one
  ~400-line leaf. No acceptance removed; menus/joined ownership/configuration remain d/e/f,
  original before-offering collision eligibility and HC1 still required. c/T07 remain open.
- P5-T07b is split into T07b1 exact Lorenzi prerequisite and T07b2 measured SZS dispatch
  after a combined >400-line estimate (325 + 258). Both pinned Windows editors loaded a
  synthetic SZS with existing argv; no new flag or scope change. All original argv/two-launch/
  refusal/byte-preservation/launch-only criteria remain; T07d/e still own worker/menu eligibility.
  Linux/Wine SZS loading is unmeasured. No copyrighted data or local screenshots are uploaded.
- P5-T07 is split into T07a catalogue/preferences, T07b built-in dispatch/collision prerequisite,
  T07c custom-tool/Wine preferences and dispatch, T07d joined preparation/guards, T07e menus/
  Tools guidance, T07f usable configuration controls and T07g final original-acceptance audit.
  Existing core adapters, CustomTool and joined launch ownership are reused. The original
  parent requirements remain verbatim; .szs catalogue intent is not adapter support, model
  persistence is not a configuration UI, and parent closure waits for every original criterion.
  T07a is bounded to the settings model/pure catalogue, approximately one small tested leaf;
  P5-T08 still owns the complete multipage Settings shell, not deferral of T07 configurability.
- 2026-11-13: P5-T06c2b2c2 split into c2a (real-watcher native-action failure matrix)
  and c2b (canonical-resolution fault coverage, real watcher switch/close and final parent
  acceptance). Independent audit found those two executable-evidence gaps in addition to the
  360-line failure matrix. Historical scratch probes and scripted watchers cannot be relabeled
  as committed full-flow coverage. No criteria waived; all P5-T06 parents remain open.
- 2026-11-13: P5-T06c2b2c split after sizing into c1 (populated dashboard presentation,
  local light/dark/font checks, user guide and start/False clarification) and c2 (final real-
  watcher failure/recovery/stale acceptance and original parent closure). No criteria removed;
  P5-T06 and every parent remain open until the final original acceptance audit.
- 2026-11-12: P5-T06c2b2 split into b2a (safe joined-result publication), b2b (mounted
  controls and watcher/action flow), b2c (whole-dashboard visuals and final original acceptance).
  The live dashboard is already 396 lines; publication-failure write protection and full GUI
  coverage exceed one 400-line leaf. No original criterion removed or parent marked done.
- 2026-11-12: P5-T06c2b split into c2b1 (joined saved-state recovery) and c2b2 (dashboard
  wiring plus all original end-to-end/visual/user-guide acceptance). Native-start uncertainty
  can leave saved changes without a success receipt; its failure tests plus dashboard/card
  wiring exceed one 400-line leaf. Nothing removed; c2b1 alone does not mount controls.
- P5-T06c2 split into c2a (signal-only banner presentation) and c2b (mounting, joined results,
  uncertain-start recovery and full original GUI acceptance). Existing card/dashboard files
  are 368/396 lines; the remaining work exceeds one small task. No acceptance removed.
- P5-T06c split into c1 (joined requests) and c2 (card banner and results), preserving the
  full original watcher → card → Lock/Discard acceptance and screenshots in c2.
- 2026-11-11: P5-T06 split into P5-T06a (project watcher and live status refresh), P5-T06b
  (core Lock as manual / Discard with backup) and P5-T06c (the card banner). 174 tasks.
- 2026-11-11: P5-T05 split into P5-T05a (core issue report: grouping by part and severity,
  counts, issues.json loading, Copy report text) and P5-T05b (the dashboard panel). 172 tasks.
- 2026-11-10: P5-T04 split into P5-T04a (core assignment: checks, copy or reference,
  backups, manifest) and P5-T04b (card drop and Choose file… UI). Progress total grows by 2.
- `P5-T03e33` split into `P5-T03e33a` (trusted command events in core) and `P5-T03e33b` (Copy
  command in the live log); total planned tasks becomes 170.
- `P5-T03e34` added (user decision after e32): the dashboard follows the newest build output
  while the reader stays at its end. Done before e33; total planned tasks becomes 169.
- `P5-T03e3` split into `P5-T03e31` (bounded Qt log model), `P5-T03e32` (collapsible live
  dashboard view) and `P5-T03e33` (trusted structured command entries and safe exact copying).
  Existing LogLine events contain only step/text, not command provenance; ordinary output must
  not be mistaken for a command. This session completes e31 only; e32/e33 retain the remaining
  original acceptance, and the full existing disk log remains unchanged.
- `P5-T03e2` split into `P5-T03e21` (signal-only controls/progress view) and `P5-T03e22`
  (AppServices wiring, lifecycle guards and live cards) to keep each review bounded. These
  two numbered IDs are pieces of e2 and run before e3; no original acceptance is removed.
  e21 is deliberately not connected to the dashboard. This session completes e21 only.
- 2026-11-05: Split remaining T03e into T03e1 (safe build requests/worker ownership), T03e2
  (dashboard controls and live part progress) and T03e3 (bounded live log/command copying).
  Existing BuildController has no AppServices start guard, drops its thread before joining on
  completion and misses interrupt/startup failures. Prove that boundary before exposing buttons;
  the combined ownership/UI/log work exceeds one session. All original T03e scope is retained.
- 2026-11-05: T03g's project/settings checks, portable folder adapter and GUI launch ownership/
  controls exceed the session budget together. Keep T03g as the project-aware Blender service;
  add T03h for component-folder reveal and T03i for dashboard launch ownership/controls, before
  T03e build/log. No feature is dropped. The user's add-on fork is already the pinned submodule;
  its current upstream HEAD is the same `ffa905f`, so no dependency change is needed.
- 2026-11-04: P5-T03d's persistence, card controls and launch lifecycles exceed the session size
  budget together. Keep T03d as component-mode persistence; add T03f for dashboard mode/overflow
  controls and T03g for Blender/basic launch actions, before the unchanged T03e build/log task.
  File assignment and configurable editor mappings remain T04/T07. No feature is dropped.
- 2026-11-04: P5-T03c's persistence dialog and component/launch controls each need a separate
  service lifecycle and extensive failure tests. Keep slot/source editing as T03c; move actions
  to T03d and the unstarted build/log slice to T03e. No original feature is dropped.
- 2026-11-04: P5-T03b narrowed to the integrated live overview, refresh and path copying.
  Header editing and component actions exceed the session budget with card/status/navigation
  tests: P5-T03c now owns those controls; the unstarted build/log task moves to P5-T03d.
- 2026-11-04: P5-T03 split into P5-T03a (runner callback-error safety / TD-012),
  P5-T03b (dashboard header and component cards), P5-T03c (build controls and live log).
  Combined scope is larger than one session; the recorded safety prerequisite comes first.
- 2026-11-04: P5-T02 split into P5-T02a (new-project wizard) and P5-T02b (welcome screen
  and recent projects), each about 500 changed lines with tests.
- 2026-11-04: P5-T01 split into P5-T01a (services container, build controller) and P5-T01b
  (status service, UI stall watchdog): about 650 changed lines with tests, over one session.
- 2026-11-03: P4-GATE review deferred the `[build] extra_wszst_args` runtime support and
  `[hooks]` scripts to P7-T06. Both fields already parse into the manifest but the current
  build does not run them; PROJECT_FILE.md now says so. P7-T06 will validate options, pass
  them via the adapter, include them in the cache key and test hooks. The UI callback error
  / missing state.json case is tracked as TD-012 for the P5 Build page before it uses the
  runner. No Phase 4 exit criterion depends on these optional settings.
- 2026-11-03: P4-T07 split (about 700 lines in one go). P4-T07a = the core "build this
  project" (`core/build/project_build.py`: steps, tools, versions, auto-add library,
  `force`, `only`), shared later by the Build page. P4-T07b = `ctstudio build`, its human
  output, `--json-events` with the schema in `docs/dev/CLI.md`, Ctrl+C, exit codes and the
  CLI integration test.
- 2026-11-03: P4-T05b design notes. The object → file table is Wiimm's own (`wkmpt
  objects`), read at build time, not a table copied into CT Studio, so it stays as current
  as the pinned tools. The auto-add library is a per-computer user setting
  (`auto_add_library` in settings.json); nothing passes it to the build yet: P4-T07
  (`ctstudio build`) reads the setting, and P5 adds the Build page control. Object warnings
  are lost when the cache skips the assemble step (the runner keeps issues of steps that ran
  only); P4-T06 (validate node / issues.json) must keep them. [Done in P4-T06.] The dashboard Objects card
  still says "added automatically" whenever auto-add is on; P8-T07 makes it check the library.
- 2026-11-03: P4-T05 split. P4-T05a = assemble, `_d` copy and the `wszst list` post-check,
  never with auto-add. P4-T05b = the auto-add library setting and check, `--auto-add`, and
  the warning naming missing KMP objects (needs a KMP object → file table, a task of its own).
  Until P4-T05b the Objects card's "added automatically" is not yet true.
- 2026-11-03: P4-T04 deviation. Manual files are always copied, never hard-linked. The
  manifest has no setting to turn links on, and a hard link would let a later build step
  that edits a staged file in place write into the user's own file. Revisit in P13 if
  copying large files proves slow.
- 2026-11-03: P4-T03 split. P4-T03a = runner and events. P4-T03b = the per-build log file and
  the `state.json` update, which needs each step to name the part it makes.
- 2026-11-03: P4-T01 design deviation. Build inputs are plain paths (a folder means every file
  in it), not the phase file's `Input` class; steps are linked by matching outputs to inputs,
  and `from_manifest` takes a `make_part(spec, mode)` factory so P4-T04 to P4-T06 each add
  their own steps without changing the graph.
- 2026-11-02: P3-T05 (file-type sniffing) done before P3-T04 (status evaluation): P3-T04's
  `Manual` status needs "the file has the right magic bytes", which is what P3-T05 builds.
- 2026-11-01: P2-T08e split. P2-T08e = rszst/ABMatt Linux operation recordings and their
  comparison with Windows. P2-T08f = the rszst adapter test on Linux (through Wine) and the
  Linux non-ASCII path measurement written into TOOLS.md.
- 2026-11-01: P2-T08d split. P2-T08d = rszst through Wine in `tool_paths` and the rszst-using
  integration tests on Linux CI. P2-T08e = rszst/ABMatt Linux ops recordings, the native
  rszst adapter test and the Linux non-ASCII path measurement.
- 2026-11-01: P2-T08b split again. P2-T08b = Linux help/options/ops recordings for Wiimm
  and Blender from a CI recording job. P2-T08c = run the Windows-gated Wiimm/Blender
  integration tests and fakes on Linux using them. P2-T08d = `tool_paths.RSZST` through
  Wine on Linux (rszst + ABMatt ops recordings, rszst real-tool tests) and the Linux
  non-ASCII path measurement.
- 2026-11-01: P2-T08 split. P2-T08a = nightly integration workflow with tool bootstrap,
  fixtures and a strict expected-skips list. P2-T08b = Linux help/ops recordings from CI,
  Linux real-tool rszst tests (`tool_paths.RSZST` via the Wine route) and the Linux
  non-ASCII path measurement.
- 2026-11-01 (P2-T07): split. P2-T07a = user settings for tool paths + doctor honouring
  them (core/CLI); P2-T07b = the Tools page itself (list, chips, Browse…, Re-check off the
  UI thread, download page, pytest-qt + screenshot).
- 2026-10-31 (P2-T06d): split. P2-T06d = the Wine route's core (setup, discovery, doctor,
  adapter); P2-T06e = `ctstudio setup rszst --wine`, doctor's Linux fix text, the opt-in
  real-Wine integration test and the Mint run.
- 2026-10-31 (P2-T06c): the Wine + `rszst.exe` route passed its measurement (48/49 vs the
  Windows recordings) but offering it needs new code (a Linux `setup rszst --wine` choice,
  a Wine launcher for the rszst adapter with path conversion), so it is split out as
  P2-T06d. The native source build stays the Linux default route.
- 2026-10-30 (P2-T06b, CI): the Windows CI job failed once on a test that put a Windows
  drive path into a Linux-style PATH; fixed in 3e0095e.
- 2026-10-30 (P2-T06b): split into P2-T06b (setup routes, download, build runner, doctor)
  and P2-T06c (measure the Linux source build and Wine + `rszst.exe` on the Mint machine,
  then fix the recipe / enable the Wine route). Neither Linux route can run on this
  Windows machine.
- 2026-10-29: P2-T05g split. Editor launch stays P2-T05g; the Wine adapter (PE-architecture
  prefixes, `winepath -w`, `launcher=wine` in `open_in`) becomes P2-T05g2, because Wine is
  Linux-only and nothing about it can be measured on the Windows dev host.
<!-- Date · what changed · why (evidence link) · affected ADR/phase files -->
- 2026-10-29 (P2-T05e2): split into P2-T05e2 (ABMatt conversion + info parser) and
  P2-T05e3 (material edits + copy). Probes found unanchored regex selectors, silent
  texture loss and silently ignored keys (`drawpriority` not shown by info), each needing
  its own recordings and guards.
- 2026-10-29 (P2-T05e): split into P2-T05e (rszst adapter) and P2-T05e2 (ABMatt
  adapter). Probes found new rszst failure modes (any non-ASCII argv, missing textures at
  exit 0) that need their own recordings; both tools together exceed one session.
- 2026-10-28 (P2-T05c): split into P2-T05c (KMP text + image encoding) and P2-T05c2
  (KCL analysis + minimap). Image encoding alone needs eight measured formats, mipmap
  counts and TEX0 output verification; KCL tables and the silent minimap no-op need their
  own parsers. Phase 2 scope is unchanged.
- 2026-10-28 (P2-T05): split the seven-adapter scope into P2-T05a–g (Wiimm check,
  analyze/create, KCL/KMP/image/minimap, auto-add; rszst/ABMatt; Blender; editors/Wine).
  Its recorded-output parsing, library-content guard, Windows ANSI-path workaround and
  platform-specific launch contracts cannot fit one ~400-line session; each subtask has
  its own real/fake acceptance and both-OS CI. Phase 2 scope is unchanged.
- 2026-10-28 (P2-T04c): split into P2-T04c (rszst), P2-T04d (ABMatt) and P2-T04e (Blender),
  one tool per task. Measuring the three real tools on Windows found three unrelated
  behaviours (clap with -1 for help too; a frozen-Python script that exits 0 on "already
  exists"; Blender framing script output), and rszst first needs a DAE fixture.
- 2026-10-28 (P2-T04b): split again into P2-T04b (Wiimm fakes + real operation recordings +
  `fake_tools_path`) and P2-T04c (rszst/ABMatt/Blender fakes). Measuring the real tools
  showed per-tool error behaviour the fakes must copy (e.g. `wszst create` keeps an existing
  file but exits 0, `wkclt`/`wimgt` exit 64, `wkmpt` overwrites silently), which doubles
  the work per tool.
- 2026-10-28 (P2-T04): split into P2-T04a (real help recordings + flag contract checker)
  and P2-T04b (fake CLI scripts + `fake_tools_path`), because recordings for seven tools plus
  seven fakes exceed one session. The fakes in b reuse a's checker to reject unknown flags.
- 2026-09-28 (P2-T02): Discovery's concurrent version subprocesses precede
  P2-T03's sole permitted spawning adapter, violating AGENTS.md rule 3 and
  ARCHITECTURE §9. Split into P2-T02a (filesystem-only), P2-T03 (runner),
  P2-T02b (version probing + persistent path/mtime cache), keeping Phase 2
  user-visible scope. See ADR-023 and PHASE_02 task acceptance.
- 2026-09-28 (P1-T07): `pytest -m network` exited 0 with its only selected test skipped
  (`wine not installed`), plus an unrelated module-level collection skip. A plain scheduled
  pytest command would falsely report green. Added a JUnit-based job-summary reporter that
  names both reasons and fails for selected skips/zero selected tests; full tool/bootstrap
  coverage remains P2-T08. ADR-022 and PHASE_01 P1-T07 updated; local recording in
  `tests/fakes/recordings/github-actions/p1-t07-windows.txt`.

- 2026-09-28 (P1-T06): native Windows Qt 6.11 offscreen had zero font families and initially
  captured unreadable box glyphs despite a valid PNG. Added a system-font-only fallback for
  offscreen runs, visual light/dark/150% screenshot review, and Linux font availability to
  the P1-T07 CI check. See ADR-021, PHASE_01 P1-T06/T07 and TESTING_STRATEGY §5.

- 2026-09-27 (P1-T03): import-linter 2.15 **fails** with `Module 'ctstudio.core' does not
  exist` if a named source package is absent; a failed linter is not an enforced boundary.
  Created empty `core`, `cli`, `gui` package markers in P1-T03, before their planned code.
  Xenon itself exits 0 on an empty core, so `check.py` now explicitly skips until P1-T04
  adds an implementation module. The application↛external `spikes` contract needs
  `include_external_packages = True`; AST scan also checks scripts/tests, which sit outside
  import-linter's `ctstudio` graph. Pyright also needs the active venv at the front of the
  child PATH: in a copied tree without `.venv`, it otherwise picks a system Python and
  falsely reports PySide6 missing before import-linter runs. Docs: ARCHITECTURE §2,
  TESTING_STRATEGY, PHASE_01, TOOLS.md.
- 2026-09-27 (P1-T02): the pre-P1 `pytest.ini` and `ruff.toml` stand-ins moved to
  `pyproject.toml`; `vulture_whitelist.py` moved forward from P1-T08 because the real gate
  needs the path, but it contains no whitelist entries. `pyright[nodejs]` includes a Node
  wheel so CI needs no global Node and the gate cannot silently bootstrap one over the
  network. Xenon returns 0 on a missing path, so `check.py` must report an explicit SKIP
  until P1-T04 adds `core/`; import-linter reports 0 contracts until P1-T03.
- 2026-09-22 (HC0 answers): **Windows and Linux become equal targets (ADR-019)** — native Windows is
  the reference for the Windows editors, Wine is the Linux reference, and single-platform facts are
  tracked under "Platform verification gaps". Development moves to a Windows machine, so **P0-T13**
  is inserted before P1-T01 to re-bootstrap and redo S3 (Windows prebuilt `rszst`) and S7 (native
  editor launching). Three follow-ups became tasks: **P2-T06b** (how Linux users get `rszst`),
  the preset-coverage table under ADR-012, and **P11-T02c** (Wheel Wizard / Retro Rewind Patches as
  a test route). ADR-009 (GPL-3.0-or-later) is now Accepted. Affects ADR-009/012/019, PHASE_00,
  PHASE_02, PHASE_11, HUMAN_CHECKPOINTS.
- 2026-09-22 (P0 gate): **two Phase 0 claims were wrong and are corrected in place.** (1) The
  Dolphin executable-fallback is triggered by an invalid `sys/boot.bin`, **not** a bad DOL header —
  a DOL with a zeroed entry point still boots as a disc — so ADR-018, SPIKES §S8, PHASE_11 and the
  mutation harness now name the real cause. (2) `pytest.mark.timeout` was inert project-wide
  (`pytest-timeout` was never installed), so TESTING_STRATEGY's "every test file sets a timeout"
  was untrue; the plugin is now in every documented run command and the five unmarked files have
  marks. Both found by the independent review, not by me.
  Evidence: [PHASE_00_REVIEW.md](docs/reviews/PHASE_00_REVIEW.md).
  Affects ADR-018, ARCHITECTURE §9, SPIKES §S8, TOOLS, TESTING_STRATEGY, PHASE_00, PHASE_11.
- 2026-09-22 (S8): **"Build & launch" is the extracted game folder, and launching is not proof.**
  P11-T01 now names `dolphin-tool extract` + `<game>/sys/main.dol` explicitly (the folder itself is
  rejected), and P11-T02 must confirm `Booting from disc:` rather than an exit code, because a
  half-extracted folder boots the DOL as a bare executable with no file system. A GUI-free Riivolution route exists and
  became **P11-T02b**, gated on CT Studio validating its own XML: Dolphin skips an invalid patch
  silently at exit 0. `dolphin-emu --batch` is unusable for error detection (modal panic dialog);
  use `dolphin-emu-nogui`. MKW-SP "My Stuff" stays a documented manual path, not automation.
  Evidence: [SPIKES.md §S8](docs/dev/SPIKES.md#s8--getting-a-built-szs-into-a-running-game-p0-t11).
  Affects TOOLS, PHASE_11 (T01/T02/T02b) and HC3.
- 2026-09-22 (S7): **external editors are one-file, one-process, and cannot be asked whether they
  opened anything.** "Open in…" must never pass two paths (BrawlCrate's second argument selects a
  node *inside* the first file; Blender's replaces the first) and must not infer success from a live
  process or a window title. Lorenzi's editor parses no flags, so options must follow the path.
  Wine prefixes are dictated by executable architecture: win32 + dotnet48 + win10 for
  BrawlCrate/KMP Cloud, win64 for RiiStudio and Lorenzi's Windows build. Evidence:
  [SPIKES.md §S7](docs/dev/SPIKES.md#s7--external-editor-launch-contracts-p0-t10).
  Affects TOOLS, P2-T05 (`editors.py`/`wine.py`), P5-T07, ENVIRONMENT and HC1.
- 2026-09-22 (human auto-add recording): **auto-add does not gate P4.** Synthetic fixture builds
  omit it; `--auto-add` is opt-in and only emitted after a separate library usability check. Status
  output is path discovery, not health: absent, empty and populated paths all return 0 with the same
  basic lines. P2 must parse the reported `CURRENT AUTO-ADD PATH` / `SEARCH PATH[N]` grammar and the
  create form's 47 `ANALYZE YAZ0.U8:<path>` lines using fakes. P4-T05 must warn with the names of KMP
  objects missing from both the stage and library. The real end-to-end test is `realdata` at HC1.
  Affects TOOLS, P2-T05, P4-T05, TESTING_STRATEGY and HC1.
- 2026-09-21 (S6): **GL/preview tests cannot use `QT_QPA_PLATFORM=offscreen`** — it
  cannot create a GL context at all. They must run under `xvfb-run` with
  `QT_QPA_PLATFORM=xcb`; plain widget tests keep using offscreen. TESTING_STRATEGY §5,
  P9-T01 and ADR-008 updated. **AGENTS.md line 49 still says GUI tests run offscreen
  without this caveat — that file is yours to edit, see "Needs human".** Evidence:
  [SPIKES.md §S6](docs/dev/SPIKES.md).
- 2026-09-21 (S6): ARCHITECTURE §15's preview budget (≥60 fps at 200k tris) is
  **not measurable in this container**. llvmpipe gives ~10 fps, a software floor with no
  GPU; upload is ~0.03 s so the CPU path is not the constraint. Recorded as an HC3 item
  rather than treating the budget as met or missed.
- 2026-09-21 (S5): **ADR-004 gains a minimap exception** — that component uses ABMatt,
  not rszst, because rszst produces no `posLD`/`posRU` bones. P8-T03 rewritten with the
  verified recipe plus a mandatory post-conversion bone check (a boneless minimap is
  otherwise silent: `wszst minimap` prints no rows and exits 0). MKW_DOMAIN §5 corrected
  — it said "ABMatt creates the `map` bone automatically on import", but the bones
  actually key off the destination filename. Evidence: [SPIKES.md §S5](docs/dev/SPIKES.md).
- 2026-09-19 (S4): **ADR-012 names a concrete mechanism** (rszst presets) and explicitly
  rejects ABMatt copy/paste, which the plan had listed as an equal candidate. Evidence:
  its autofix silently deletes an orphaned texture and `-a`/`--auto-fix` is unusable in
  1.3.2. ARCHITECTURE §8, P7-T07 and HC2 updated; P7-T07 gains an explicit
  "diff captured presets against regenerated materials" requirement because no tool
  reports an unmatched preset.
- 2026-09-19: **P6-T01 rewritten** for the merged add-on export API (`ffa905f`). The
  bridge now calls `export_kcl` / `export_collada` / `export_minimap_brres` and reads
  counts from the returned dictionary; the planned stdout parsing and the pre-flight
  ABMatt / material checks are dropped, because the add-on returns a typed reason.
  `export_scene.objkcl` still goes through `bpy.ops` (no extracted form). Evidence:
  [SPIKES.md §S2 wishlist](docs/dev/SPIKES.md), TOOLS.md "Callable export API".
  Affects PHASE_06, TOOLS.md, SPIKES.md, submodule pin.
- 2026-09-19: Blender **4.2.23 LTS** added to `scripts/tool_catalogue.py` as an optional
  tool (`--only blender-4.2`). It is the add-on manifest's declared floor, so
  compatibility runs need it reproducibly rather than by hand. Published checksum
  verified on download.
- P0-T06 split under the task-loop size rule: P0-T06a obtains/probes the CLI;
  P0-T06b runs the fixture bake-off and decides ADR-004. The six-hour total is unchanged.
  Native build troubleshooting plus both backends' material/JSON round-trips is too
  large for one bounded change. No backend recommendation is inferred from CLI help.
- 2026-09-17: ADR-016 adds the pre-P1-T02 evidence gate because the mandatory script
  does not exist yet (real invocation exited 2). Evidence: ENVIRONMENT.md, quality gate
  section. Phase 0, WORKFLOW and AGENTS rule 6 now reference this bounded exception.
- 2026-09-17: human rewrote AGENTS rule 3 — `subprocess` is confined to
  `core/tools/process.py` inside `src/ctstudio/`, while `scripts/`, `spikes/` and
  `tests/` may spawn processes directly with argv lists, explicit timeouts and exit-code
  handling; never `shell=True`; spike code is never copied into `src/`. P0-T02 onward
  follows this. No ADR needed (it tightens the wording of an existing accepted rule).
- 2026-09-17: name settled as **CT Studio** (ADR-015 now Accepted). Docs renamed:
  package/CLI `trackstudio` → `ctstudio`, manifest `ctstudio.toml`, app folder
  `.ts/` → `.ctstudio/`, `TRACKSTUDIO_DEV` → `CTSTUDIO_DEV`, `TrackStudioError` →
  `CTStudioError`. Done before any code exists, so P1-T01 writes the new names directly.
- 2026-09-17: **Lorenzi's KMP Editor has no Linux build** — only a Windows `.exe` and a
  macOS arm64 zip, in every release back to v0.7.0 (GitHub releases API). P0-T02 planned
  to install it; it now isn't installed at all and P0-T10 must drive it through Wine like
  BrawlCrate. Affects P0-T02/P0-T10 and the Linux launch contract in TOOLS.md.
- 2026-09-17: bootstrap installs **3 tools, not 5**. uv itself is already present and
  Python 3.12 comes from `uv python install 3.12` (3.12.13, ~4 s), so neither needs a
  catalogue entry. Recorded in TOOLS.md; P0-T02 wording updated.
- 2026-09-18: fixture KMP is complete **except the `[CAME]` opening camera**, which needs
  the four-lines-per-camera layout; compiling therefore reports 2 expected camera warnings
  (asserted by the generator and a test, so a third warning fails the build). P0-T03 allowed
  this deferral; the note landed on **P10-T01**, not P10-T05, because P10-T05 is about
  editor round-trips while P10-T01 is where KMP sections are actually handled.
- 2026-09-18: added `pytest.ini` (marker registry from TESTING_STRATEGY §1) and extended
  `ruff.toml`, both pre-P1 stand-ins that P1-T01/P1-T02 fold into `pyproject.toml`.
- 2026-09-18 (S1): **`wszst check` exit codes are not a pass/fail signal** — valid track,
  warning-laden track and empty archive all exit 2 (`DIFFER`), but a corrupt file exits
  **0** while printing `ERROR #39`. The adapter must parse output and treat `ERROR #` as
  failure. Affects P2-T05 (`wiimm.py`) and P4-T06 (validate node); both updated.
- 2026-09-18 (S1): `check --sections` and `slots --sections` are rejected; **only
  `analyze` is machine-readable** (`--json`/`--sections`). `analyze --json` carries
  `slot_info`, `lap_count`, `n_ckpt0`, coordinate ranges and per-component SHA1s, so
  `slots()` is dropped from the P2-T05 adapter surface in favour of `analyze()`.
- 2026-09-18 (S1): `wszst create` never validates (it builds from an empty directory),
  and `--auto-add` is a **silent no-op** without a library. The app must guard both.
- 2026-09-18 (S2): **calling the add-on's operators is enough** — no context juggling
  needed headless, so the P6 bridge does not need internal-function access. ARCHITECTURE
  §12 and P6-T01 updated with the confirmed entry points.
- 2026-09-18 (S2): `export.minimap` reports a **missing ABMatt as `poll() failed, context
  is incorrect`**, which points at the wrong cause, and it refuses meshes without
  materials. The bridge must check both itself. This also **changed the P0-T03 fixture**:
  KCL meshes now carry a material (collision has no appearance; it is purely for ABMatt).
- 2026-09-18 (S2): `daeExportMethod=AUTO` equals `BUILTIN` on Linux because the bundled
  FbxConverter is a Windows binary. **DAE bytes will differ on Windows CI** — no
  cross-OS byte-comparison tests.
- 2026-09-18 (S3b): **rszst cannot read an ABMatt BRRES** (`Invalid quantization for
  normal data: U16`, exit 255) while ABMatt reads rszst output fine. This one-way wall,
  not a preference, fixes the pipeline order in ADR-004 (now Accepted) and is recorded
  in P7-T01.
- 2026-09-18 (S3b): **`set_texture_formats` is dropped from the ABMatt backend** —
  `set tex0 format:` exits 0 and changes nothing. ADR-004's interface list and P7-T01
  updated; the operation must raise the typed unsupported error instead.
- 2026-09-18 (S3b): ABMatt takes the MDL0 name from the **source filename stem** (no
  flag) and rejects a `<slot>_model.brres` destination that disagrees; `abmatt -c`
  mangles multi-word commands, so command files (`-f`) are the supported route.

## Human checkpoint results
### HC0 — answered 2026-09-22
1. **Licence:** GPL-3.0-or-later **approved** → ADR-009 Accepted; `LICENSE` lands in P1-T08.
2. **GitHub Actions enabled, direct push allowed** → P1-T07 is unblocked, Windows CI is real.
3. **Host visibility:** the workspace is at `~/.hermes/sandboxes/docker/default/workspace` on Mint.
   HC1 now carries host run instructions using a **separate** `UV_PROJECT_ENVIRONMENT`
   (`~/.venvs/ctstudio-host`) so the container's `.venv` is not clobbered. **Found and fixed a real
   blocker:** 303 tracked files and `.git/index` were root-owned, which would have broken `git` on
   the host — the tree is now `chown`ed to uid 1000, and every future session must end the same way.
4. **Real track files in `local_fixtures/`:** not for now. Synthetic fixtures stay the default;
   `realdata` tests remain opt-in.
5. **Platform parity:** Windows and Linux are **equal targets** → **ADR-019**. Native Windows is the
   reference for the Windows editors (the human runs BrawlCrate natively); Wine is the reference on
   Linux. Single-platform facts are flagged under "Platform verification gaps" below.
6. **Spike scope changes approved**, with three follow-ups, all now planned:
   - *How do Linux users get `rszst`?* → **P2-T06b**: detect → Windows/macOS guided download →
     Linux source build (pinned S3a recipe, visible cancellable job) → Wine fallback (unverified,
     must be measured first) → honest degradation. No redistribution (licence unconfirmed).
   - *What does preset capture preserve?* → table in DECISIONS.md under ADR-012. `.rspreset` is a
     **binary BRRES fragment** (`bres`/`MDL0`/`TEX0`), so coverage is probably broad, but only
     xlu/blend/cull/one SRT0 are **measured**; TEV, indirect, multi-layer, PAT0/CLR0 and
     LightSet/FogSet are **unverified** until HC2. A **renamed material loses its capture
     silently** — measured, and the reason P7-T07 must diff preset names.
   - *Wheel Wizard as a test route?* → **P11-T02c**, alongside (not instead of) the extracted-folder
     route. Retro Rewind uses the **Patches** loose-file system (supersedes My Stuff), matched by
     base name — but **Retro Rewind renames tracks**, so a vanilla slot name may silently do
     nothing, and Patches can be disabled in-game with no error. Both are "looks fine, track
     absent" failures.
7. **Moving to a dedicated Windows machine with native Hermes before P1** → **P0-T13** runs first on
   the new machine: re-bootstrap, redo **S3** (Windows `rszst` prebuilt — no 55 min source build)
   and **S7** (native editor launching, plus the single-instance probe S7 never ran), update the
   decisions. Linux stays fully supported via CI and Mint checkpoints; the Wine evidence is kept as
   the Linux reference, not deleted.

## Platform verification gaps (ADR-019)
<!-- Fact · verified on · missing on · who closes it -->
- **P6-T04a/b bridge recordings: Linux measured, committed files stay Windows.** All 12
  recordings in
  `tests/fakes/recordings/blender/5.2.2/` (`error-*`, `manifest-*`, `blender-error-*`; P6-T04b
  added `manifest-too-big`, `manifest-course-checks`, `manifest-rotated-ring` and
  `manifest-slots` and the scene checks of the others) were
  made on Windows; the Linux wording of a wkclt Blender cannot start ("[Errno 2] …: 'wkclt'")
  is hand-made in the unit tests; `test_bridge_issues_blender.py` (all 4 cases, incl. wkclt
  left out of Blender's PATH) and its P6-T04b scene-check cases (image paths on Linux
  included) passed with real Blender on Ubuntu CI at `1f909ac` (9 tests). P6-T06 adds the
  means to close it: `record-linux.yml` job `bridge` (runs on pushes that change the
  workflow, or dispatch) re-records them with Linux Blender 5.2.2 and uploads the
  `linux-bridge-recordings` artifact with `bridge-linux.diff`; the wkclt test now asserts
  the Linux `[Errno 2]` wording on Ubuntu Integration. Measured at `f424258` (job
  147023776974, artifact `linux-bridge-recordings`): all 12 cases fail the expected way on
  Linux; the only differences are `/` vs `\\` in paths, the wkclt wording (exactly the
  hand-made `[Errno 2] No such file or directory: 'wkclt'`) and the Windows-only
  drive-letter mangling already listed in P13-T04. No Linux recordings are committed (the
  unit tests already cover both wordings); re-run the job after recorder changes.
- **P5-T03e32 native desktop appearance.** Local readable light/dark/native/150%-font log
  screenshots and full-cap native Qt behavior tested offscreen on Windows; actual visible Mint
  desktop, native theme and OS-DPI rendering remain unverified. Ubuntu runtime CI is required
  before closeout but does not establish desktop pixels. Nonblocking; no user run requested.
- **P5-T03e22 native desktop appearance.** Windows/Ubuntu headless tests and local readable
  light/dark/150%-font screenshots pass, including the Ubuntu-width regression. These do not
  establish a visible Mint desktop, native theme or actual OS-DPI scaling. This is nonblocking;
  no additional user run is requested for the dashboard-wiring step.
- **P5-T03h Linux file-manager display.** Native Windows Explorer opened the exact scratch
  folder through the adapter. Linux CI measures actual xdg-open dispatch to an isolated
  synthetic XFCE helper, not a Mint/Cinnamon window, desktop association or late rejection.
  A receipt only means dispatch. A future desktop spot-check can close the visible-window
  gap when T03i adds the action; no user run is required for this blocking-service step.
Updated by P1-T07. Automated P1-T01–T06 Linux parity passed in
[Ubuntu CI run 36341555661](https://github.com/Le-Sponk/ct-studio/actions/runs/36341555661):
`uv sync --locked`, seven-step `check.py` (including all three import contracts, GUI,
errors/logging, filesystem tests), coverage and screenshot artifact uploads succeeded.
The human also ran `uv sync`, `ctstudio --version` and the broader non-network suite
on Mint (Python 3.12.3 / Qt 6.11.2): **141 passed, 60 optional-tool skips, 1 network
deselection**, including all seven GUI tests and the 200 MiB hash benchmark. Those
numbers are for the pre-P1-T07 checkout; CI covers the P1-T07 tests and workflow.
- **P2-T06 doctor on Linux with real tools.** Windows real-tool output is measured
  (`tests/integration/test_doctor_real.py`, 2 passed); Linux runs only fake trees in CI.
  Partly closed in P2-T06c: `ctstudio doctor` on Mint found Wiimm 2.42a ×4 in
  `/usr/local/bin`, the built rszst 5.11.5, Wine and winetricks, reported Flatpak Blender as
  sandboxed, exit 0. Still open: `test_doctor_real.py` with a bootstrapped `.tools/` and the
  Wine editor rows.
- **P2-T05a–d Wiimm check/analyze/create/KMP/image/KCL/minimap/auto-add evidence is Windows-only.** The adapters' real
  SZS/stage-directory/empty/corrupt/missing integration tests ran against native Windows
  Wiimm 2.42a; Ubuntu CI exercises only the recorded parser and the prefix-only fake
  (which the adapter must refuse). To close: on Linux bootstrap Wiimm and fixtures, run
  `uv run python scripts/record_tool_outputs.py --only wiimms-szs-tools`, commit the
  `linux-ops.json` files and run `tests/integration/test_wiimm_adapter.py` and
  `test_wiimm_convert_adapter.py`/`test_wiimm_kcl_adapter.py`/`test_wiimm_autoadd_adapter.py` with their `os.name` skips relaxed to accept Linux. Nonblocking for the Windows-derived contract.
- **P2-T04e Blender operation recordings are Windows-only.** Sixteen Blender 5.2.2
  invocations exercise the pinned scripts and known-good `.blend`. Ubuntu CI replays
  Windows diagnostics with deliberate path-separator translation through the no-`bpy`
  executable fake; it does not verify real Linux Blender's Python embedding, output,
  GPU/headless setup or file loading. To close: bootstrap Blender 5.2.2 and fixtures
  on Linux, then run `uv run python scripts/record_tool_outputs.py --only blender`,
  commit `linux-ops.json` and adjust `test_fake_blender.py` to replay the native Linux
  evidence (including `--python-exit-code` and `.blend`). This is nonblocking for the
  fake's Windows-derived contract.
- **P1-T06 screenshot pixels:** Linux Qt GUI tests assert an installed font family and
  generate screenshots; CI uploaded them, but their pixels were not downloaded for visual
  inspection. Human Mint spot-check remains: `git pull && uv run ctstudio --offscreen-smoke
  /tmp/ctstudio-smoke.png`, then open the PNG and report whether text is readable.
  ADR-021 documents Windows' empty offscreen font database, not a Linux issue.
- **P1-T05 performance/platform detail:** the 200 MiB benchmark completed on Mint, but
  its elapsed time was not in the report; sandbox detection outside the unit fakes was
  not exercised on Linux. These are not P1-T07 CI acceptance blockers.

- **P2-T04d ABMatt operation recordings are Windows-only.** The 1.3.2 Windows binary's
  banner differs from the same-tag Linux build (which reports 1.3.1); neither Linux
  help nor real operations have been captured. Ubuntu CI replays Windows outputs
  through the executable fake with LF/status translation, but that does not verify Linux
  ABMatt's timing, diagnostics or file effects. To close: on Linux bootstrap the pinned
  ABMatt and fixtures, run `uv run python scripts/record_tool_help.py` and
  `uv run python scripts/record_tool_outputs.py --only abmatt`, commit the Linux
  recordings, and update the replay to use them. Nonblocking for this Windows-pinned task.

- **P2-T05g/g2 editor launches.** Native Windows evidence is Windows 11 only. The Linux side
  is now measured on one machine (Mint 22.3 Cinnamon X11, Wine 9.0 Ubuntu): RiiStudio,
  Lorenzi and BrawlCrate (win32 + dotnet48) start through `open_in` on a `dossier é 日本`
  path, and the wrong-prefix / missing-.NET errors are real (`test_wine_editors.py`, 5 passed).
  Still unmeasured: KMP Cloud under Wine, other Wine versions/distros, Wayland sessions, and
  Linux-native Blender through `open_in`.
- **P2-T05f Blender script adapter evidence is Windows-only.** Flag order, exit codes and
  the unreadable-`.blend` report are measured on Windows 5.2.2; Flatpak Blender is refused,
  not run. Closing it: on Linux record the `BLENDER_ADAPTER_CASES` rows and run
  `tests/integration/test_blender_adapter_native.py`; verify Flatpak path access before
  allowing it.
- **P2-T05e3 ABMatt material edit/paste evidence is Windows-only.** Selector semantics,
  the silent no-op edit and paste's texture removal are measured on the Windows 1.3.2
  binary. Closing it: record the P2-T05e3 rows of `ABMATT_ADAPTER_CASES` on Linux and run
  `tests/integration/test_abmatt_edit_native.py` there with the skip lifted.
- **P2-T05e2 ABMatt conversion adapter evidence is Windows-only.** The CJK print crash,
  texture-loss texts and staging names are measured on the Windows 1.3.2 binary only (its
  banner says 1.3.2, the Linux build 1.3.1). Closing it: record `ABMATT_ADAPTER_CASES`
  on Linux and run `tests/integration/test_abmatt_adapter_native.py` there with the
  skip lifted.
- **P2-T05e rszst adapter evidence is Windows-only.** The ASCII staging, texture and
  preset refusals are proven against the Windows build (non-ASCII argv mangled through the
  ANSI code page; missing textures replaced by a 32x32 placeholder at exit 0). The Linux
  build may accept UTF-8 argv; staging stays because it is harmless there. Closing it: on
  Linux, run `tests/integration/test_riistudio_adapter_native.py` with the skip lifted and
  record the adapter cases in `linux-ops.json`.
- **P2-T04c rszst operation recordings are Windows-only.** Ubuntu CI exercises the
  fake's Linux executable and compares the Windows runs after translating the independently
  verified help/version differences and the runner's LF progress-line normalization.
  That does not prove the Linux real converter's progress or file effects. Closing it:
  on a Linux checkout with the pinned source-built rszst 5.11.5 and generated fixtures,
  run `uv run python scripts/record_tool_outputs.py --only riistudio` and commit
  `linux-ops.json`; then make `test_fake_rszst.py` replay the native recording. No
  Mint action needed for this task.
- **P2-T04b operation recordings are Windows-only.** The Linux fakes replay the Windows runs
  of Wiimm 2.42a (path display differs: the Cygwin build prints `/` for `\`). Closing it:
  on Linux run `scripts/record_tool_outputs.py` after bootstrap + fixtures, commit
  `linux-ops.json`, and make `test_fake_wiimm.py` replay it (it loads `windows-ops.json` today).
- **P2-T04a help recordings are Windows-only** (except rszst, recorded on both). Linux
  builds of Wiimm 2.42a, ABMatt 1.3.2 and Blender 5.2.2 may list different flags; the
  contract assumes they match. Closes when someone runs `uv run python
  scripts/record_tool_help.py` on a Linux checkout with bootstrapped tools (Mint spot-check
  or P2-T08 CI) and commits the resulting `linux-help.json` files.

- **P0-T13 changes on Linux — mostly closed.** Human ran a fresh clone on Mint 2026-09-27
  (Python 3.12.3, repo path containing a space): bootstrap, fixture generation (incl. the new
  `course.kcl` export) and tests → **79 passed, 60 skipped, 0 failed**. Skips: 36 need `rszst`,
  which a fresh Linux clone does not have (S3a source build, not bootstrapped); 13 Dolphin; 5
  Xvfb/Wine; 5 Windows-only paths; 1 moderngl. **Still unexercised on Linux since P0-T13:** the
  36 rszst tests (their only changes are the shared path and exit constants, which resolve to
  the same values as before on Linux). P1-T07's quality CI does not install rszst;
  this closes when anyone builds it on Linux (S3a recipe) or the P2-T08 tool bootstrap
  runs these real-tool tests.
- **Non-ASCII paths**: Windows measured (rszst/RiiStudio fail, ABMatt partial, Wiimms/BrawlCrate/
  Lorenzi fine). Linux/Wine unmeasured. P2-T08 or HC1.
- **Editor file-association / double-click launch**: nothing registered on this Windows machine;
  untested on both. HC1.
- **Editor save behaviour** (Lorenzi, BrawlCrate): neither platform. HC1.
- **BrawlCrate model preview**: **works natively on Windows** (human, 2026-09-27, on a real
  track's `course_model.brres`); Linux/Wine not working under llvmpipe, real GPU untested. HC1.
- **Lorenzi `course.kcl` auto-load, KMP Cloud tree pane**: Wine pixels only; native not captured.
- **S7 Wine contracts** (Linux): unchanged since P0-T10, not re-run (container not used).
- **Dolphin launch routes (S8)**: Linux only; Windows Dolphin not installed. HC3 / P11.
- **Preview stack (S6)**: llvmpipe only; no GPU measurement on either platform. HC3.
- **`rszst` on Linux**: source build (S3a), unchanged. Windows prebuilt verified (P0-T13).
- Closed by P0-T13: Windows bootstrap, Windows S1–S5, native editor argv/single-instance
  (incl. RiiStudio's first real single-instance measurement).

## Needs human — BLOCKING
<!-- Question · options · agent's recommendation · what is blocked -->
- **HC2 — Course model automation (≈25 min; Windows, or Mint with BrawlCrate through Wine).**
  Follow docs/process/HUMAN_CHECKPOINTS.md "HC2" in a fresh clone at tag `phase-07-done`
  (or `git pull`, `git submodule update --init`, `uv sync` in your clone; then
  `uv run ctstudio`). It needs no Phase 6 live link. As built:
  1. File → New project… from a real `.blend` (or the fixture); Project → Blender
     collections… shows which collection is the course model; set the course model card to
     auto. Build test (Ctrl+B) exports from Blender and builds the course model itself.
  2. Race it in Dolphin: are textures right, are see-through materials (water, glass) right,
     any "Harry Potter" effect (see-through surfaces showing each other in the wrong order),
     and is it slower than your usual BrawlCrate/RiiStudio import? Expected for now: a fence
     whose material is Cut-out is built solid, so its holes show as solid colour; write down
     how it looks (task P8-T09 adds the real cut-out).
  3. Project → Course textures…: do the recommended formats match what you would pick?
     Change one, Save, Build test again and check it in game.
  4. Project → Course materials…: set a material's "Sides drawn" to Both (and, if you like,
     "See-through" to Cut-out, built solid for now); Save; rebuild; check in game.
  5. On the Course model card choose More (…) → Open in… → BrawlCrate (on Linux through
     Wine, with your prefix). Does it open, and does the choice window say "Edit and save it
     in BrawlCrate or RiiStudio…"? Change a material setting you care about, save. Does the
     card show "Edited outside CT Studio" with Lock as manual, Discard… and Keep material
     edits…, and does Keep material edits… open Project → Course materials… with Keep &
     capture on? Press it; the kept materials show in the list. Repeat once with RiiStudio.
     Keyboard, in that window: Alt+K is Keep & capture, Alt+F Forget kept edits, Alt+T Forget
     those (only shown when kept edits belong to materials the model no longer has).
  6. Move a mesh in Blender, save, Build test: did your BrawlCrate edit survive in game? Try
     the edits the checkpoint lists (a shader/TEV edit, an indirect texture, a multi-layer
     material, a PAT0 or CLR0 animation, LightSet/FogSet): which survive? Then rename a
     material whose edits are kept, rebuild: the card should say "Your BrawlCrate edits for
     material … were kept but not used" and how to forget them. Note material counts and
     build times.
  7. Also from Phase 7: open one model saved by BrawlCrate in CT Studio and note any
     refusal message; build a skybox from a Blender collection and look at it in Dolphin
     (seen from inside? lighting and fog like an original track's sky?).
  8. Windows spot check (if you used Mint): `uv sync`, `uv run ctstudio`, steps 1-2 briefly.
  Report anything confusing, slow, ugly or wrong; results go to "Human checkpoint results".
- **HC1 — Manual-mode MVP (≈15 min, Mint host; blocks Phase 6's start, not Deep Clean #1).**
  Follow docs/process/HUMAN_CHECKPOINTS.md "HC1" in a fresh clone at tag `phase-05-done`
  (`git clone https://github.com/Le-Sponk/ct-studio.git`, `git submodule update --init`,
  `uv run python scripts/bootstrap_tools.py`, `uv sync`, `uv run ctstudio`). As built: Settings →
  Tools and → Editors…; File → New project… (the .blend is optional); assign files with a
  card's "Choose file…" or by dropping a file on it; Build test (Ctrl+B) in the pinned
  build bar: when the check finds errors it says "Build finished … See Issues", not "Build
  succeeded"; Issues panel; Open in… on a card's file. Report: anything confusing, slow, ugly
  or wrong, and the step 9 editor answers (native Windows launch, non-ASCII paths, save
  behaviour, BrawlCrate preview). Results go to "Human checkpoint results".

## Needs human — non-blocking
<!-- Answered 2026-09-27: BrawlCrate preview renders natively on Windows (recorded in gaps and
TOOLS.md); non-ASCII plan approved — rszst adapter always uses cwd + bare names, and "Open in
RiiStudio" warns before launching on a non-ASCII path (PHASE_02 P2-T05/P2-T08). -->
- **Nightly `Integration` is green (P2-T08a, run on f765eaa).** On Linux 84 tests still skip
  for listed reasons, mostly Windows-only recordings and rszst through `tool_paths`; P2-T08b
  shrinks that list. Both workflows warn that `actions/*@v4` target deprecated Node 20 and
  that `ubuntu-latest` moves to Ubuntu 26; neither has failed a job yet.
- **Optional Mint GUI pixel spot-check — deferred by the human:** CI verified Linux
  font families and screenshot generation, but its pixels were not inspected.
  When convenient, `git pull && uv sync && uv run ctstudio --offscreen-smoke
  /tmp/ctstudio-p1t07.png`; open the PNG and report whether the text is readable.
  Choose a new output name if it exists. Do not prompt again until the human
  volunteers the result; this is not a phase gate.
- ~~RiiStudio licence / bundling~~ **answered 2026-09-18: never bundle it.** Ship
  detection + a link to the official releases page + an optional user-initiated
  download from the upstream URL; keep it out of the installer. Asking the maintainer
  for an explicit LICENSE is a **Phase 12** question, not a blocker. Recorded in
  ADR-004 and P12-T01/T03.
- ~~S2 add-on wishlist~~ **answered and closed 2026-09-19.** (1) minimap poll message and
  (2) callable export functions returning result dictionaries: both **merged** as add-on
  PR #1 (`ffa905f`); the submodule pin is updated and P6-T01 now specifies the callable
  API with no stdout scraping. (3) a module-name-safe package directory: **declined**;
  the bridge keeps the copy-to-`mkw_utilities` step.
- ~~Auto-add library/output~~ **answered 2026-09-22.** The user's library is built and working.
  `wszst autoadd <Race/Course dir>` emits 47 `ANALYZE YAZ0.U8:<path>` lines and no summary;
  status emits current/search paths but no health/count signal. P2 parser/fakes and P4's optional
  behavior are now specified; the real end-to-end test is `realdata` at HC1. Not a P4 gate.
- **One-line AGENTS.md edit for you** (I am not permitted to write that file): line 49
  reads "GUI tests run headless with `QT_QPA_PLATFORM=offscreen`". S6 proved that is
  false for GL/preview tests — offscreen cannot create a GL context. Suggested wording:
  "GUI tests run headless with `QT_QPA_PLATFORM=offscreen`; GL/preview tests instead need
  `xvfb-run` + `QT_QPA_PLATFORM=xcb` (offscreen cannot create a GL context — S6)".
  Not blocking: TESTING_STRATEGY §5, ADR-008 and P9-T01 all carry the correct rule.
- **S7 editor unknowns for HC1** (added 2026-09-22, nothing to answer now — they need your
  machines): ~~native-Windows launch behaviour~~ and ~~non-ASCII paths on Windows~~ (measured
  in P0-T13); whether a file-association launch differs from an argv one (no editor registers
  one here); non-ASCII paths on Linux; how Lorenzi's editor and BrawlCrate
  **save** (in place, temp+rename, or backup?), which P5-T06's change detection depends on;
  and whether BrawlCrate's model preview works in your setup. Listed as HC1 step 9.
- ~~P6-T07 Live link~~ **answered 2026-12-23: approve B** (the panel's button asks a running
  CT Studio to export; one leaf, after P7-GATE; the add-on change goes on a branch of the fork
  and is merged only with the owner's OK). Owner-may-overrule decisions confirmed as built the
  same day: P7-T01d (the ABMatt backend changes texture formats and mipmaps through Wiimm's
  route), P7-T07a/T07c2 (lighting-only edits kept only with `ctstudio capture --material`),
  P7-T07c1 (Forget kept edits off with unsaved choices, no confirmation), P7-T08 (no Keep
  material edits… under ABMatt), P7-T09 (skybox choices set in ctstudio.toml). The Alt+F,
  Alt+T and Alt+K checks move from HC1 to HC2 step 5. HC1 step 7's automated part ran on the
  agent's Windows PC (own library, never committed): `pytest -m realdata tests/realdata` 5 passed,
  after the real-track test was given the track's object files (it predated the HC1 repair
  that stops a build lacking them); steps 7-10 by hand stay with the owner. Original question (2026-12-08), kept
  as the record: approve A, approve B, reject or later. Proposal:
  `docs/dev/ADDON_LIVE_LINK.md`. A = a "CT Studio" panel in Blender that exports inside your
  Blender session into `.ctstudio/exports/` (no second Blender, but Blender freezes while it
  exports, plus a shared lock and an add-on module on a branch of your fork). B = the panel's
  button only asks a running CT Studio to export (small, no new exporter). Agent's
  recommendation: B now, A later only if Blender's start-up time matters in practice. Nothing
  in the add-on or its submodule is changed until you choose.
- **P7-T02 texture recommendation — confirm or change (added 2026-12-18; nothing waits on
  it, defaults stay until HC2):** (1) mipmaps only for textures a material repeats (Wiimm and
  ABMatt make them for every texture)? (2) the 4 MiB "huge total" warning is a guess — no
  documented limit found. (3) thresholds (alpha within 8, 2 % soft edge pixels, gray within 4,
  gradient 5 %/75 %) are tuned at HC2. (4) the resize hint rounds sides up to a power of two
  (as ABMatt resizes); rounding to the nearest would save memory. Agent's recommendation:
  keep all four for now and judge them on real tracks at HC2.
- ~~Blender range and a reader-based model check~~ **answered 2026-12-18:** the supported
  Blender range 4.5 ≤ version < 6.0 is confirmed as built (P6); every build checks the
  course model with CT Studio's own BRRES reader (`formats.brres.read_model` on the staged
  `course_model.brres`, refusing with its plain message), because `wszst check` does not look
  inside a BRRES. Recorded in PHASE_07 P7-T05.
- **S8 game-file unknowns for HC3** (added 2026-09-22, nothing to answer now — they need your
  own game copy): whether an installed SZS actually loads (a `Booting from disc:` line proves the
  disc mounted, not that your track is in it); whether a Riivolution-route patch really lands,
  given Dolphin skips a broken one at exit 0 in silence; real `dolphin-tool extract` time and disk
  use; and whether you use MKW-SP, which would make "My Stuff" worth automating rather than
  documenting. Listed as HC3 step 6.

## Tech debt
- **TD-001 · P5-T07/editor-launch adapter · RiiStudio load output has an undeclared network
  precondition.** `File: <path>` appears only after RiiStudio's mandatory GitHub update check
  completes; when the endpoint is unreachable the line never appears. Upstream Alpha-5.11.5 has no
  usable disable switch: `UpdaterView` constructs `Updater` unconditionally; the unused
  `setCheckUpdate(false)` would suppress only drawing, not the request; no flag/env/config/build
  define exists. The adapter must report only "launched" and never consume this line as proof.
  `test_riistudio_reports_the_file_it_opened_only_on_a_tty` now carries `network` and precisely
  skips if `https://api.github.com/repos/riidefi/RiiStudio/releases/latest` is unreachable;
  `check.py` must exclude `network` (P1-T02), nightly integration must include it (P1-T07). The
  no-tty observability question remains HC1.
- **TD-002 · P8-T03/minimap · the KCL filter fixture exercises 2 of its 7 conditions.** The
  drivable-surface filter removes types 0x0c, 0x0d, 0x0f, 0x10, 0x14, 0x1e, 0x1f, but the synthetic
  fixture contains only 0x00, 0x03, 0x06, 0x0c, 0x10 — so deleting `t == 0x1f` survives while
  deleting `t == 0x0c` is caught (the logic is right, the fixture is thin). P8-T03 must extend the
  P0-T03 generator to emit one triangle of each filtered type, and move the filter script to a
  single shared file: it is currently duplicated verbatim between `spikes/s5_minimap.py` and
  `tests/integration/test_minimap_paths.py` with only a comment holding them in step.
- **TD-003 · P2/P9 · spike-script tests assert on source text, not behaviour.**
  `test_the_spike_script_is_runnable_and_self_describing` (in `test_editor_launch.py` and
  `test_preview_stack.py`) greps the spike source for identifiers; it passes on a completely broken
  script and its name overpromises. Rename to `..._still_parses` and use `ast.parse`, or delete
  them — spikes are throwaway per AGENTS.md rule 3. Same visit should revisit the fixed
  `SETTLE = 14.0` sleeps, which exist only because Wine GUIs give no readiness signal.
- **TD-004 · P1 docs pass · TOOLS.md marker convention has four spellings.** The header defines
  `[doc]`/`[unverified]`/`[verified vX, run]`, but the file also uses `[verified S7]`,
  `[verified S8, run]`, `[verified S7 + source …]`, `[verified S7 + IL of …]`, and there is no
  marker for "read the source at a pinned tag" — which is how several of the strongest claims were
  established. Define `[run S<n>]`, `[source <file>@<tag>]`, `[doc]` and apply them uniformly so
  the next phase review can grep instead of read.
- **TD-005 · P5-T01 · closing the Tools page can wait for a running check.** Its
  `QThreadPool(self)` is waited for when the page is deleted, so closing the dialog during a
  forced Re-check can block for up to the probe timeout (10 s). P5-T01 (GUI services and
  threading) should give version probes a `CancelToken` and cancel/clear on close. Found in
  the P2-GATE review (Consider).
- **TD-006 · P13-T07 · GitHub Actions pinned by tag; Node 20 deprecation warnings.** `ci.yml`,
  `integration.yml`, `record-linux.yml` use `actions/checkout@v4`, `cache@v4`,
  `upload-artifact@v4`, `astral-sh/setup-uv@v7`. Pin each by commit SHA and move to the Node 24
  releases in the security review. Permissions are already least-privilege. (P2-GATE.)
- **TD-007 · P5-T09 · Tools page screenshots are small.** Only 900×520 with a 3-tool stub;
  add 1280×720 with the full registry and one at 150 % scaling in the GUI screenshot review
  (REVIEW_CHECKLIST 5). (P2-GATE.) Resolved by P5-T10i: `tests/gui/test_tools_page_wide.py`
  pictures Settings → Tools at 1280×720, normal and enlarged, with every tool CT Studio knows
  (15 rows), and asserts the list does not scroll sideways there and that the tool, status
  and version cells are never shortened. With the enlarged font on Linux (DejaVu Sans) the
  "Used for" column gives way by a few pixels; those cells show their whole text as a
  tooltip, which the test also asserts.
- **TD-008 · resolved by Deep Clean #1 step b (`d682f5d`).** `scripts/bootstrap_tools.py`
  `unpack` and `scripts/check.py` `run_step` are C(12); xenon only gates `core`. Split them in
  the next Deep Clean. (P2-GATE; pre-existing.)

- **TD-009 · P5-T01 · start-failure edges from the P2-GATE verification.** (a) A command line
  too long for Windows (error 206) arrives as `FileNotFoundError` and reads "… was not found";
  check for 206/E2BIG first. (b) The Tools page test for a non-program set path uses a fake
  doctor; add one that runs the real `diagnose` limited to Blender with a scratch cache.
  (c) doctor's `not_working` fix for a *set* path could say "choose another file or Clear".
- **TD-010 · P5-T01 · `test_launch_watch` still flaky on Windows under full-suite load.**
  On 2026-11-02 (`check.py --fast`, docs-only change on 54b5937) the detached child of
  `test_a_launch_still_running_after_the_watch_returns_its_pid` never wrote `opened.txt`
  within 4 s + 12 s; the file passed 5/5 alone right after. Not the clock bound fixed in
  P2-T08d: find whether the child is slow to start or ended early (log its pid/exit), then
  make the test wait on a signal, not a sleep.
  Again 2026-11-27 (P5-GATE closeout gate, docs and a test-helper move only):
  `test_exit_255_is_a_failure_too` did not raise because the fake child had not exited within
  its 5 s watch; the file then passed 5/5 alone (one run 14.8 s instead of 6 s, an
  occasional whole-run delay like TD-018). Same cause family: a slow Python spawn under load.
- **TD-011 · P13-T02 · `ctstudio status` start-up.** P3-GATE measured a whole `status --json`
  run at ~400 ms on this workstation: ~110 ms Python start, ~210 ms imports (`ctstudio.cli`
  imports `cli.doctor` and so `core.tools.doctor`; `importlib.metadata` for `__version__`
  ~70 ms), ~75 ms work. The 300 ms exit limit is for evaluation (~70 ms, met). Import each
  subcommand module lazily from `COMMANDS` and read the version only for `--version`.
- **TD-013 · resolved in Deep Clean #1 step h (`lock._unlink_stale`).** Measured with a
  scratch probe (8 openers racing on a stale lock, 300 rounds, 8 busy and 8 process-spawning
  helpers): 7 of 600 rounds had no winner, every one because the takeover's delete of the
  old lock hit a Windows sharing violation (WinError 32) while a rival opener was reading
  it; dead-process ids were reused (~60 per 300) but never alive at the race. The takeover
  now retries the delete for up to 0.1 s; 0 of 600 rounds afterwards. Original note:
  During P5-T03c's pre-commit fast gate on Windows, all eight openers returned read-only in
  `test_openers_racing_to_take_over_a_stale_lock_get_exactly_one_lock`; no lock code changed.
  The complete 23-test project-lock file passed five consecutive reruns afterward. Measure
  takeover-guard contention and the dead-process test fixture under full-suite load before
  changing the lock algorithm or test bounds. Keep this visible at the Phase 5 review.
- **TD-014 · resolved in Deep Clean #1 step h (`manifest_io.same`).** Unknown TOML NaN values
  falsely looked like stale state; the guards now compare manifests with any NaN equal to
  any NaN (nested tables and arrays too; the sign is ignored because a save writes every NaN
  as plain `nan`).
  Original note:
  P5-T03d review reproduced this in both the new mode service and ProjectDetailsService
  loaded from HEAD: separately parsed NaN values compare unequal, so an otherwise unchanged
  manifest is refused by the live-snapshot guard. It fails closed and retains all disk data;
  not introduced by this refactor. Add nested NaN/positive-negative NaN comparison regressions
  before choosing a NaN-aware snapshot equivalence rule; do not drop other stale-state guards.
- **TD-016 · Deep Clean #1 · one Ubuntu 26.04 CI test process aborted during garbage collection.**
  `928d4d7` Check (ubuntu-latest) attempt 1 (job 129709015756) died at ~27% with "Fatal
  Python error: Aborted" while collecting garbage inside
  `test_save_backs_up_and_preserves_all_other_settings_without_publishing` (a TOML read; the
  loaded extensions were PySide6 and yaml). No assertion failed; the re-run (job 129711998985)
  passed 3,238 / 14. First seen on the new Ubuntu 26.04 runner image. Likely a Qt object
  freed off its thread by a cyclic collection; if it recurs, run the GUI suite with
  faulthandler and `gc.collect()` after each test to find the owning test.
- **TD-017 · P13-T06 · rare full-suite hang: Qt/GIL deadlock in worker-thread garbage
  collection.** Shelved from P5-T07d1 by the user on 2026-11-17 (little benefit for the work
  still needed). Two P5-T07d1 full local gates stopped at the 1200 s pytest limit; earlier
  1200 s CI timeouts (c6f175b and 8e5d688 Windows, Ubuntu job 132579884831) and TD-016 may be
  the same bug but are unproven. Native captures of one hang show the GUI thread holding the
  Python GIL while waiting on a Qt signal-connection mutex, and the file-watcher thread, in
  Python's cyclic garbage collector, running PySide weakref cleanup for `_Cancels`
  (`gui/build_controller.py`, `destroyed.connect(self._cancels.cancel)`) while holding that
  mutex and waiting for the GIL. No small reproduction or proven fix: one repair experiment
  was rejected, and a bounded three-experiment Qt launcher stopped at design (it needs a
  separate supervisor process to be safe). Phase 13 first builds a deterministic reproduction,
  then tries making that cleanup independent of cyclic GC on worker threads. Evidence and full
  notes are local-only in `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T07d1/` (dumps never
  uploaded). Until then: if a gate or CI job hits the 1200 s limit, compare its stacks with
  this signature; rerun once on a match and record it, and investigate anything else.
  Possible further instance (P5-T07e1 mutation run, 2026-11-18): one mutant's focused pytest
  run (`dialog_offers_unavailable`) hit the 600 s mutation timeout with no output, though the
  same mutant was assertion-caught in four earlier runs and in an isolated rerun with thread
  stacks armed at 90 s (not triggered). Unproven (no stacks); the mutation runner now keeps
  partial output on a timeout. Evidence local-only in
  `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T07e1-TD017/`.
  Two more possible instances (P5-T07e2 mutation run 5, 2026-11-19): `setup_label_generic` and
  `select_wanted_even_idle` each hit the 600 s timeout after their first test failures had
  already printed (partial output kept); both were assertion-caught in an isolated rerun
  with thread stacks armed at 90 s (not triggered), and `setup_label_generic` in four earlier
  runs. Still unproven (no stacks). Evidence local-only in
  `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T07e2-TD017/`.
  Possible further instance (P5-T07f2 repair, mutation run 9, 2026-11-22):
  `list_enter_passes_on` hit the 600 s timeout after two test failures had printed (`FF`);
  assertion-caught (2) in an isolated rerun and in eight earlier runs. Partial output kept
  local-only in `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T07f2-TD017/`.
  Possible further instance (P5-T07f3, mutation run 2, 2026-11-22): `svc_prefixes_not_read`
  (a new mutant) hit the 600 s timeout after 13 test failures had printed; assertion-caught
  (13) in an isolated rerun with thread stacks armed at 90 s (not triggered). Partial output
  kept local-only in `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T07f3-TD017/`.
  Possible further instance (P5-T07f3, mutation run 3, 2026-11-22): `sec_selection_lost`
  hit the 600 s timeout after its first failure had printed; caught in runs 1 and 2 and in an
  isolated rerun (see the P5-T07f3 commit). Partial output kept in the same folder.
  Signature match (P5-T07g implementation gate, 2026-11-23): the full gate stopped at the
  1200 s limit in the untouched `test_dashboard_outside_failures.py::test_native_
  acknowledgement_fault_still_joins_real_write_and_recovery[discard]` (60 s faulthandler
  dump): the GUI thread was inside a signal `connect` while building a dashboard card
  (`component_card.py:142`) and the file-watcher thread was allocating in `watch.py`
  `_variants` (where cyclic GC can run). 890 earlier cases passed, none failed. Rerun once
  per the rule above; log local-only in `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T07g-TD017/`.
  Signature match (P5-T07g closeout Check `c252f3d`, Windows job 137242715048): 1200 s limit
  in `test_dashboard_outside_failures.py::test_actual_write_then_unreadable_recovery_
  quarantines_without_losing_lock[False-lock]`, GUI thread in `dashboard.set_project`, watcher
  thread in `watch.py` `_variants` path resolve. The one job rerun passed (137248670883).
  **Probable cause reproduced, fix in progress (2026-11-23).** A synthetic script (QObjects in
  reference cycles whose signals are connected to plain Python methods; the GUI thread keeps
  connecting signals; two worker threads allocate) crashed or froze in 8 of 8 runs within 2-9
  rounds: 6 access violations or heap corruption, 1 freeze in the TD-017 shape (GUI thread in
  `connect`, workers at an allocation), 1 "Fatal Python error: Aborted" (the CI crash in
  TD-016's family). Without the workers: 3 of 3 clean (about 6500 rounds each). With automatic
  collection off and a full `gc.collect()` on the GUI thread every 50 ms: 3 of 3 clean over 20
  s (about 35 rounds each, slower because of the collections); the shipped threshold policy
  (`GuiThreadCollector`): 3 of 3 clean over 20 s (23-39 rounds, reviewer's runs). The real
  outside-edit files under frequent collection did not reproduce in 2 runs (nonreproduction,
  not proof either way). Fix: `gui/gc_policy.py` (see In progress). **Not covered:** a worker
  dropping the last plain reference to a GUI-thread Qt object reaches the same PySide clean-up
  without any collection (the reviewer's variant of the script crashed 3 of 3 under the shipped
  policy). Candidates to audit in P13-T06: `status_service.py` `_Work.relay` and the watcher
  closures capturing `relay` in `watcher_bridge.py`. Recurrence rule: one more TD-017 hang
  after this fix reopens the investigation, starting with that uncovered path.
  Script and logs local-only in `%LOCALAPPDATA%/ct-studio-diagnostics/TD017-fix-20261123/`.
- **TD-018 · P13-T06 · outside-edit failure test can miss its 5 s idle wait under full-suite
  load.** The P5-T07d1 closeout gate (docs-only change, same code that passed every check) failed
  once: `test_postwrite_canonical_failure_keeps_errors_bytes_and_real_ownership[both-
  KeyboardInterrupt-lock-relative]` got its joined result, then "dashboard did not return idle"
  within `settled`'s 5 s. That exact case passed 3/3 alone and its 48-case file passed 3/3;
  4896 others passed. Nonreproduction, not a fix. 2026-12-18 (P7-T03c gate): a >100 ms UI stall in
  `test_end_to_end_open_in` during the New project wizard under full-suite load; 3/3 alone,
  rerun green. 2026-12-20 (P7-T05a2, core code only): the same test, same stall, on CI
  Windows (Check job attempt 1); the job rerun was green. Find which busy flag stays set (likely a
  queued watcher status refresh) before changing waits; do not just lengthen the timeout.
  Second instance (P5-T07d2 implementation gate, a different test):
  `test_build_dashboard_visual.py::test_result_reveal_waits_for_queued_footer_growth` failed
  "initial status did not settle" (dashboard status check not idle within 5 s, early in the
  run); 4914 others passed. Exact case 3/3 and its 5-test file 3/3 passed alone (one solo run
  took 7.6 s vs ~1 s, suggesting host load). Same class: a 5 s idle wait under load. A repeat
  of either test, or a third test with this symptom, makes it a defect to investigate now.
  **Now a confirmed defect (P5-T07d3, 2026-11-18), deferred to Phase 13 by the owner after one
  more investigation round.** Third instance (P5-T07d3 implementation gate, 1 failure in 4938):
  `test_postwrite_canonical_failure_keeps_errors_bytes_and_real_ownership[none-PermissionError-
  discard-absolute]` never showed the outside-edit banner with Lock enabled within 5 s. Exact
  case 3/3, its 48-test file 3/3, and the file 3/3 with four CPU-saturating processes all
  passed, so ordinary CPU load alone does not cause it. Four more full-suite runs with a
  scratch recorder on that helper's wait (logs which idle part stays set, then watches 30 s
  more) caught no miss there; one of them (run 4) failed a fourth test instead:
  `test_dashboard_reconcile.py::test_a_pre_save_status_result_cannot_publish_after_recovery`,
  "the old snapshot was never evaluated" - the status worker did not reach its evaluator within
  5 s of `status.request` (test took 6.23 s; 1.17 s in the other runs, neighbours normal).
  So in about 2 of 6 full runs one wait anywhere stalls ~5 s while the same test is fast alone:
  an intermittent whole-process pause (the GUI thread or a worker not scheduled), most likely
  related to TD-017's worker-thread GC/GIL contention, not a per-test timing bug. Phase 13:
  capture all thread stacks (faulthandler.dump_traceback) at the moment any `settled` wait
  passes 4 s in a full run, compare with TD-017's signature, and fix the cause; never lengthen
  the waits. Recorder and runs are local-only in
  `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T07d3-TD018/`. Until then a single such failure in an
  untouched test is recorded here and the gate rerun once; two in one gate, or a hang, stop
  release.
  Recorded instance (P5-T07e2 closeout gate, docs-only, 2026-11-19): `test_dashboard_reconcile.py::
  test_action_faults_recover_disk_without_claiming_success[error3-discard]` (an outside-edit
  repair whose action raises a bare RuntimeError) failed its `settled` wait for the launch and
  status workers to go idle (line 105) at 17% of the run; the 13 sibling cases passed. Same
  code had passed the implementation gate and the exact Check; gate rerun once per the rule.
  Log local-only in `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T07e2-TD018/`.
  Recorded instance (P5-T07f2 implementation gate, 2026-11-19): `test_dashboard_states.py::
  test_settings_problem_is_visible_with_valid_statuses_then_clears` (untouched) timed out in
  `overview`'s first 5 s wait for the dashboard to go idle (dashboard_helpers.py line 29), at
  18% of the run, before the test body started. The change touches only Settings → Editors…;
  gate rerun once per the rule. Log local-only in
  `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T07f2-TD018/`.
  Second P5-T07f2 instance (2026-11-22), in a diagnostic rerun of the gate's selection
  with `-rs` (not a gate; the gate itself had passed):
  `test_dashboard_reconcile.py::test_action_faults_recover_disk_without_claiming_success
  [error4-lock]` failed its `settled` idle wait, the same test family as the e2 closeout
  instance. Logged in the same folder. That rerun also showed 4 more local skips than
  before (10, not 6): this host no longer grants symlink creation (WinError 1314), so
  four symlink tests skip locally; CI still runs them.
  Recorded instance (P5-T08c implementation gate, 2026-11-24): `test_issues_panel.py::
  test_enter_on_a_finding_goes_to_its_card` (untouched) timed out in `issues_dashboard`'s
  first 5 s wait for the dashboard and status check to go idle (issues_helpers.py line 108),
  at 25% of the run, before the test body started. The same gate's other failure was this
  task's own (the 800x600 picture test, fixed test-first), so one TD-018 instance; gate rerun
  once per the rule. Log local-only in `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T08c-TD018/`.
  Recorded instance (P5-T08e2 implementation gate, 2026-11-25): `test_outside_canonical_
  failures.py::test_postwrite_canonical_failure_keeps_errors_bytes_and_real_ownership[both-
  RuntimeError-lock-relative]` (untouched; the original TD-018 test family) failed
  `failure_flow`'s 5 s wait for the dashboard to go idle with Lock enabled
  (outside_failure_helpers.py line 67), at 28% of the run; its sibling cases passed. The change
  touches build logs and Settings → Advanced only; gate rerun once per the rule. Log
  local-only in `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T08e2-TD018/`.
  Recorded instance (P5-T10b, a full GUI run before review, 2026-11-26):
  `test_dashboard_outside_flow.py::test_real_dashboard_tab_path_reaches_and_activates_lock`
  (a standalone dashboard, untouched by the build bar) failed its 5 s wait for launch, status
  and page to go idle after Lock (line 116); 1593 others passed. Passed 3/3 alone and 3/3 in
  the review copy; the implementation gate then passed. Log local-only in
  `%LOCALAPPDATA%/ct-studio-diagnostics/P5-T10b-TD018/`.
  Recorded instance (P7-T01a closeout gate, 2026-12-14, docs-only change):
  `test_outside_canonical_failures.py::test_postwrite_canonical_failure_keeps_errors_bytes_
  and_real_ownership[action-PermissionError-lock-absolute]` failed
  `outside_failure_helpers.py` line 68 "watcher-to-banner exceeded two seconds" at 26% of
  the run. New for Phase 13: the 48-test file then failed once alone (run 5 of 5; that
  run's output was not kept), then passed 6/6 more alone (about 59 s each), so it is not
  full-suite-only. Gate rerun once per the rule. Logs local-only in
  `%LOCALAPPDATA%/ct-studio-diagnostics/P7-T01a-TD018/`.
  Recorded instance (P7-GATE closeout gate, 2026-12-24, docs and one test assertion):
  `test_outside_canonical_failures.py::test_postwrite_canonical_failure_keeps_errors_bytes_
  and_real_ownership[bootstrap-PermissionError-discard-absolute]` failed
  `outside_failure_helpers.py` line 68 "watcher-to-banner exceeded two seconds" at 25% of
  the run; its sibling cases passed. The 48-test file then passed 5/5 alone (about 60 s
  each). Gate rerun once per the rule. Logs local-only in
  `%LOCALAPPDATA%/ct-studio-diagnostics/P7-GATE-TD018/`.
- **TD-019 · resolved by the P5-T08a repair (2026-11-23).** One very long folder name in a
  damaged-settings banner widened the window; with the P5-T08a page list beside the page,
  Ubuntu's Check hit it with the deliberately long test paths (folder names of 48 and 56
  characters: 834 and 849 px > 800 at the enlarged font). The shared `gui/views/wrap_text.py`
  `breakable` now puts a zero-width space after each backslash and inside every run of more
  than 24 characters Qt's line breaker cannot break (no breaking space, "/" counts only when
  no "." follows; never before a combining accent in the listed Unicode ranges: other
  marks, such as Devanagari or Thai vowel signs and variation selectors, can still be split
  off at a 24-character boundary; fix by skipping every mark category), measured with
  `QTextBoundaryFinder`.
  Both banners that name the settings file use it (Editors and, new, Tools); tested with a
  100-character name (Editors 1385 px and Tools 2105 px before) and on a real 800x600 screen.
- **TD-020 · P13-T06 · small Settings → Editors… polish (P5-T07f2 review notes).** None
  loses or overwrites data. (1) A file damaged at open leaves the Editors window at its
  first, taller size after the sections hide (`EditorsWindow._fit` only grows); (2) the
  intro still says "Choose which editor…" while nothing can be chosen; (3) an add whose
  fresh id was freed outside meanwhile is not selected afterwards; (4) if an identical
  record appears outside during an add, the outside copy is selected (rows look the
  same); (5) the entry window is sized for its narrowest width, so a wide window can show
  up to ~270 px of empty space (letting the arguments box take spare height would fix
  it); (6) the small-screen test's child writes its pictures over the normal ones in
  `tests/artifacts/screens` (local only). Phase 13: fix each with a test.
- **TD-021 · P13-T06 · Settings → Editors… keyboard and small-screen limits (P5-T07f3
  review).** None loses data. (1) Enter on a focused in-page button (Add…, Edit…, Remove,
  Choose folder…, Clear) presses the window's Close instead of the button, because those
  buttons are not auto-default (so Enter in a list or combo never presses them); Space works.
  Fix: make Close the explicit default and let focused buttons take Enter, with a key test.
  (2) The window only grows taller, never wider: on an 800x600 screen at the enlarged font a
  failed-save banner naming a path of about 97+ characters cuts the Order intro (62 < 81 px),
  ~140+ also the Wine tab's text; 800x800 fits. Before the tabs the window did not fit 600 px
  at all. Fix: widen toward the screen width before capping the height, with that test.
- **TD-023 · P13-T06 · test runs write to the developer's real CT Studio log (P5-T08e3
  review).** `tests/gui/test_shell.py`'s `--offscreen-smoke` subprocess tests start CT Studio
  with the developer's real user folders, so `configure_logging` appends to the real
  `ctstudio.log` (seen during a mutation run). Harmless today (a few lines, no settings
  written), but a test should never touch the user's folders. Fix: give those children the
  overridden user folders the P5-T08e3 start test uses, and add a session check that the real
  log folder is unchanged. The in-process leak (the no-argument entry-point test) was fixed in
  P5-T08e3.
- **TD-024 · P13-T06 · the damaged-settings build notice does not mention auto-add (P5-T08f
  review).** With a damaged settings file, builds in CT Studio and `ctstudio build` run with
  empty settings, so the auto-add library is not used and no missing object files are added,
  even with Auto-add on. `BUILD_IGNORED` names tool paths, build steps and build logs only;
  the Settings guide states the auto-add consequence. Fix: name it in the notice (and the
  guide test's quote follows).
- **TD-025 · P13-T06 · the dashboard does not know about the ABMatt command file (P7-T06b1
  review O1/O2).** A default `overrides/course_model.abmatt` created after the last build
  leaves the course model card Ready (the next build does rebuild it, through the cache key;
  new captured presets behave the same), and with the rszst backend and no ABMatt the card
  only notes left-out material settings although a command file stops the build. Fix: record
  the file as absent in the part record and, when there is a command file, list ABMatt and
  wimgt as needed in `components/status._tools`.
- **TD-027 · P13-T06 · a re-capture keeps an old capture time (P7-T07a review 3 O1).** A
  re-capture that saves a material's preset again with new values but no new fields keeps its earlier capture time in
  `captured.json`/`CAPTURED.txt` (`capture._record` re-stamps only new or grown entries).
  Fix: re-stamp every material written now, keep the time only for unchanged ones.
- **TD-026 · P13-T06 · file names in the issues panel and report are not made visible
  (P7-T06c2 review 3 O1).** Hook messages write out hidden characters in script names
  (`hooks.visible_name`), but an error's `file`, shown through `report.shown_file` in the
  issues panel and the validation report, is printed raw, so a name holding U+202E could
  read as another there. Not seen reaching those views from a hook. Fix: apply the same
  writing-out in `shown_file`, with a unit test.
- **TD-022 · P5-T10i (core) and P13-T06 (widest-font sweep) · Settings window width with
  very wide fonts, Tools table (P5-T08a review).** Core resolved by P5-T10i: the Tools
  buttons sit in two rows (the page's minimum width in Verdana at the enlarged font fell
  from 797 to 573 px at 132 % stretch and is 685 px at 162 %), Tab leaves the Tools table,
  and every cell that can be shortened has its whole text as a tooltip
  (`tests/gui/test_tools_page_wide.py`). Still open for P13-T06: the Editors tabs and the
  page list at 144-162 %; the Tools list in an 800 px window at the enlarged font, which is
  wider than its view by 41 px (Segoe UI) / 368 px (DejaVu Sans) with "Used for" shortened
  (the window fits; the list inside scrolls sideways; whole text in each tooltip), and more
  so at 162 % stretch; "Used for" shortened (89-99 % shown) at 1280x720 with the enlarged
  font in DejaVu Sans; Settings with a project open at 162 % stretch, 815 px wide in
  Verdana (817 px in DejaVu Sans) because of the Build page (575 px) beside the page list
  (it fits at 132 %,
  `test_the_build_page_fits_800_px_with_a_wide_font`, which replaced the test that
  borrowed the Tools page's width as Build's limit); and the 800x600 damaged-settings
  banner below. Measure list overflow
  as total column width minus the visible width (the list scrolls a column at a time, so
  its scroll bar counts columns). Original entry: Extra scope for P5-T10 beyond its "no text truncation at 1280×720" criterion:
  an 800 px screen with fonts wider than the tested enlarged one. All eight Settings pictures
  fit 800 px at the tested enlarged font (150% size, 120% stretch) in Segoe UI, Verdana and
  Tahoma (tightest: Tools in Verdana, 762 px). Wider, measured in Verdana: Tools about 806 px
  at 132% stretch and 965 px at 162%, set by the Tools page's single button row ("Open
  download page" alone needs 267-350 px); Editors exactly 800 px at 132%, 802 px at 144% and
  884 px at 162%, set by the Editors tabs (702 px) plus the page list (136 px). At 144-162%
  the page list itself pushes windows past 800 px that fitted before (without it: Tools 755,
  Editors 742 px). Separately, older than P5-T08a: at the enlarged font the Tools table's
  "Used for" column is shortened with "…" (161 px; with Verdana it scrolls sideways; the old
  Tools window was 900 px wide, past an 800 px screen), and Tab cannot leave the Tools table
  (Qt's default tab-key navigation moves between its cells; Shift+Tab from Close and Esc
  work). Fix: wrap the Tools buttons into two rows, let the page list or the Editors tabs give
  way at very wide fonts, tooltip or wrap cut cells, `setTabKeyNavigation(False)` on the
  table; test with a wider-font sweep of 132-162% stretch on both pages and a real Tab walk.
  Also: on an 800x600 screen at the enlarged font, the Tools page with a damaged settings
  file named by a long path is taller than the screen, so the banner's last lines are cut
  (reviewer, DejaVu Sans as Ubuntu's font: the 100-character name from a 129-character
  temporary folder, the CI's 48+34-character names from 184; Windows' default font at 130:
  nothing cut) (its width now always fits; the repair's
  Tools picture test checks width and wrapping only). Fix with the same pass: hide the
  table's empty space or let the page scroll when the banner is long.
## Blocked tasks
<!-- Task ID · what was tried · what's needed -->
_none_

## Tech debt (each item has a task ID or "Deep Clean #N")
_none_

## Human checkpoint results
<!-- HC0..HC4: date · outcome · issues filed as task IDs -->
- HC1 (in progress, Mint host) · 2026-11-30 to 2026-12-01 · Found and repaired: missing Qt
  library `libxcb-cursor0` and Wiimm's site down (`6b1761c`); a test build crashed in
  Dolphin because an object's files were missing, and a Wine editor `.exe` was refused as
  "not a program" (`44d860f`, `ab1b71e`). Lorenzi's KMP Editor draws no text under Wine;
  the native Linux build (npm, electron-builder) opened the project's KMP with no changes —
  recorded in TOOLS.md and OPEN_IN.md as the Linux route.
- HC0 supporting input · 2026-09-22 · Auto-add library built successfully from the user's own
  `Race/Course/`; output contract supplied and incorporated. Real-data use deferred to HC1 as
  requested; no P4 blocker.
