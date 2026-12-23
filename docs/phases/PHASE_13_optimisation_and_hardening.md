# Phase 13 — Final optimisation & hardening (Deep Clean #3)

**Goal:** meet every budget in ARCHITECTURE §15 with evidence, and leave the codebase smaller and
simpler than it was at the start of the phase.
**Acceptance for every task here:** before/after measurements (or findings lists) recorded in
`docs/dev/BENCHMARKS.md` or `docs/reviews/DEEP_CLEAN_3.md`; `check.py` and integration CI green;
no behaviour change without a test proving it.

### [ ] P13-T01 — Profile the real workflow
pyinstrument on CLI builds of the fixture and (if available) a `realdata` track; py-spy on the GUI
during build + preview. Fix the top 5 hotspots; record before/after in BENCHMARKS.md.
### [ ] P13-T02 — Start-up time
`python -X importtime`; lazy-import numpy/Pillow/moderngl/watchfiles on first use; defer tool
discovery until after first paint; budget < 2 s packaged cold start.
### [ ] P13-T03 — Memory, threads, GL resources
Open/close project 20×, run 10 builds, toggle preview: RSS, thread count, GL object counts stable.
### [ ] P13-T04 — Code health sweep
vulture, radon/xenon, pylint duplicate-code, coverage gaps in core (< 85 % modules), remove speculative
abstractions and dead feature flags, merge duplicate helpers, delete stale docs.
From the Deep Clean #1 consistency audit (docs/reviews/DEEP_CLEAN_1.md):
- Six background jobs log ordinary refusals (`CTStudioError`: read-only, damaged settings,
  "already has a project") at ERROR with a traceback; only `new_project` and `tools_page`
  pass `expected=(CTStudioError,)`. Pass it at `build_page`, `project_details`,
  `machine_choice`, `editors_page`, `status_service` and `welcome_page` (whose jobs catch
  everything themselves, so its `failure` text is never used), with tests that a refusal is
  not logged and a fault still is.
- `gui/editor_settings.py` coverage 54 % (gui bar 60 %): its job runs on a `QThreadPool`
  thread coverage.py does not trace; enable thread tracing for pools or measure it another
  way.
- pylint duplicate-code after Deep Clean #1: `dashboard_editors`/`dashboard_outside` and
  `editors_page`/`tools_page` (6-line row and job wiring): merge if a shared helper stays
  simpler than the copies.
- Six near-identical "exception to reason text" helpers (`assign_text`, `dashboard_reconcile`,
  `launch_text`, `build_controls`, `build_page`, `editors_parts`) treat `OSError`
  differently: merge them into one.
- A newer-version `ctstudio.toml` reads "Invalid value at 'schema_version'" with the hint
  "Correct the value" while its reason says "Update CT Studio": let `ManifestError` take a
  hint.
- User text says both "component" and "part" (`gui/services.py` 193 vs 206, 224): pick one.
- "retry" left in `core/errors.py` (the `BuildError` hint), `views/build_controls.py`
  (pinned by two tests) and `views/project_details.py` ("Close and reopen to retry."): say
  "try again". Unreadable check results are worded two ways
  (`validation/report.py`, `status_service.py`).
- Log messages: core uses lowercase fragments, gui full sentences (some pinned by caplog
  tests): settle on sentences.
- Blender collections dialog (P6-T02c2 review, optional): closing the main window while
  Blender inspects is refused ("Work is still finishing") — cancel the dialog first
  instead, and test the refusal; a test for Blender returning a normal result after
  Cancel; tests for label buddies/access keys/tab order; `mapping.review` wording: "'X'
  looks like it" for a collision found by its flags (say it holds the flagged meshes) or
  a collection already used for another part, "No collection is chosen for the …" for
  every unchosen part, where to give the skybox a file, "(none)" in the lost-name note
  for skybox/minimap, and a warning when one collection is chosen for two parts other
  than collision + course model.
- `tests/gui/test_watchdog.py::test_each_stall_is_logged_once_and_a_second_one_again`
  failed once in a full local gate (2026-12-06, docs-only change; 5/5 alone pass): a
  stall report came from the first `qtbot.wait(50)`, i.e. the machine paused the process.
  Make it tolerant like `test_an_idle_ui_is_not_logged` (count only reports whose stack
  shows `_block_the_ui_thread`).
- Blender export cache key (P6-T03 review): files of linked libraries
  (`bpy.data.libraries`) and the frames of UDIM / image-sequence textures are not in
  `blender_export`'s key; list them in the manifest (like `images`) and add them as
  inputs, with a real-Blender test for each.
- `blender_export._check_textures` compares texture names case-sensitively: on Windows
  and macOS `Road.png` (course) and `road.png` (skybox) overwrite each other unnoticed;
  key them by `name.casefold()` (P6-T03 review, optional).
- core's Blender adapter (`core/tools/blender.py`, `_REPORT`/`_blend_report`) mangles error
  reports containing a drive letter: "'C (\Users\…': Missing DNA block)" (P6-T04a review,
  seen in `blender-error-blend-damaged.json`); fix the parsing.
- `core/bridge/issues.py` (P6-T04a review, optional): the WinError-2 lookahead only
  rejects `: '`, so a missing temp file in a path with an apostrophe (Python quotes it with
  `"`) is still read as a missing tool — use `(?![^\n]*: ['"])` plus a test; the
  pre-start message names `run_job.py` ("Blender could not run run_job.py: course.blend1
  is not a .blend file") — drop the script name when the .blend is the problem.
- `blender_bridge/scene_checks.py` reach check (P6-T04b review, known gap): it measures the
  evaluated vertices × `matrix_world` × `kclExportScale`, so wkclt's encode transforms
  (`kclEncode*` options), instanced geometry (VERTS/FACES instancing) and objects outside
  the view layer are not reflected; measure what wkclt encodes (or its own warning) instead.
- `blender_bridge/scene_checks.py` (P6-T04b review, optional): the reach confirmation
  loops over vertices in pure Python — use numpy (bundled with Blender) for meshes with
  hundreds of thousands of vertices; loose vertices count although wkclt uses faces only.
- Dashboard build entry points (P6-T05a review, pre-existing pattern): Export now and the
  build buttons are enabled from the dashboard's state, but `DashboardBuilds.start` silently
  does nothing while `services.can_start()` is false (e.g. a status check or another window
  holds the project), so a click has no effect and no message; fold `can_start()` into the
  buttons' eligibility (with the reason in the tooltip) or say why the click was ignored.
- Dashboard part-card banner (found in the P6-T05a review): with a long project path the
  outside-edit backup banner ("…backed up in <project>\\.ctstudio\\backups\\…") gets 51 px
  (3 lines) of its 68 px maximum, so the text is cut; `test_dashboard_outside_visual`
  fails when pytest's temp folder has a long path. Let the banner take its full height
  (or elide the path) and make the test independent of the temp path length.
- CI scripts outside the type check (P6-T06 review): `scripts/ci_blender.py` and
  `scripts/record_bridge_failures.py` passed strict pyright by hand only; add them (and
  other scripts used by CI) to `[tool.pyright]` include so the gate keeps checking them.
- Wiimm download (seen at P6-T06): szs.wiimm.de presented a certificate for another host
  on CI; `bootstrap_tools` fell back to web.archive.org (checksum verified, 135 s). Keep
  the fallback; consider caching Wiimm's archives across workflows so CI does not depend
  on either site.
- BRRES reader names (P7-T01a review): every polygon entry decodes its own copy of a shared
  name although only the count is kept; 100,000 polygons sharing a 1024-byte name (2.4 MB)
  took 2.5 s and peaked at 122 MB. Linear, so acceptable; cache names by offset or skip
  polygon names in `core/formats/brres.py`.
- P7-T01b review leftovers (`core/pipelines/rszst_backend.py`, `core/tools/riistudio.py`):
  (a) for a Wine rszst the backend passes no path and the adapter re-runs `discover` without
  the configured location, so it may run a different rszst than the build found (builds
  cannot reach it today: `project_build._tools` refuses non-direct launchers); pass the
  run's `ToolLocation`. (b) The imported model is read back only after it has replaced the
  old one (a backup exists); parse the staged bytes before delivering. (c) `import_brres`
  does not check `mipmaps` (-1 gives `--max-mip 0`); raise `ValueError` outside
  0..`MAX_MIPMAPS`. (d) No-op material settings skip the model/material name check that
  real edits make. (e) Docs: "none whose shorter side is below `min_mipmap_size`" in
  `brres_backend.py`.
- Windows CI flake (P7-T01c, Check windows-latest job 151403831376 on `8973f90`):
  `test_build_project.py::test_force_forgets_what_was_built_before`'s forced rebuild stopped
  after `stage:posteffect`, so `stage:objects` most likely failed (a file briefly in use while
  `object_files` unlinks or copies on the runner); the assertion shows only `ran`. Passed
  15/15 locally and on the job rerun. Make the test assert on the result's failed steps and
  issues so a repeat shows the error, then decide whether `_remove`/`_copy` should retry.
  Second instance: P7-T03c, Check windows-latest job 154859072118 on `9990fa0` (same stop
  after `stage:posteffect`); rerun green.
- Non-ASCII material names (found in P7-T04a, TOOLS.md "BRRES material names after import"):
  ABMatt 1.3.2 exits -1 importing a DAE whose material id is non-ASCII, and cannot open a
  BRRES holding such a material. The ABMatt route then fails with "abmatt exited 4294967295";
  add a preflight that names the material and says to rename it in Blender.
- Layers whose picture is missing from the archive (P7-T04c2 review; from ABMatt's source,
  not measured): ABMatt's `rename_unknown_refs`/`remove_unknown_refs` rename or drop such a
  layer on any save. Wrap edits refuse it first; cull/transparency-only edits (and pastes) do
  not re-read layers, so the change goes unnoticed. Measure it, then refuse or report it the
  same way.
- Course textures window, "Changed by you" (P7-T04d3 review 3; since P7-T03c): an open
  editor whose value goes back to the recommendation commits when it loses focus, so a click
  on another row removes the edited row before the click is placed; the click lands on the
  row below (or none). Fix by re-filtering after the event (a deferred filter refresh) and
  test with a real mouse click on the next row.
- Course model texture plan, a picture named `.png` that is not PNG data and could not be
  converted (P7-T05a2 review 2): when `course_pictures` cannot save the PNG (a write error
  in the work folder), the copy keeps the original bytes under the `.png` name, so
  `course_textures.texture_plan` plans it and `set_formats` refuses the build with "not a
  PNG file" (a clear message). Mark such copies in `PreparedPicture` (converted or left)
  and skip them in the plan; test by forcing the save to fail for a JPEG named `x.png`.
- Course model step, the export record read twice (P7-T05b1 review 2): the cache key reads
  the pictures from the export record (`late_inputs`) and the run reads it again, so a
  build in another process finishing an export in between could make the key and the run
  see different pictures. Keep the list the key read and reuse it in the run; test with a
  record that changes between the check and the run. Also: drop the never-taken
  `[step] if export is None` branch in `auto_parts`, and add a `run_build` test with
  `jobs=2` that skips the course model on the second build and runs it after a repaint.
- Course model card, a Blender minimap and no ABMatt (P7-T05b2 review 3): on the RiiStudio
  route the card says "without ABMatt, material settings are not applied" while the Blender
  export (shared with the minimap from Blender) stops on the missing ABMatt; the minimap card
  already names it. Skip that note when the export step needs ABMatt; test with the minimap
  in auto mode and every tool but ABMatt. Also: a unit test that checks the card against the
  build plan for every set of tools (review 3's probe), so the two cannot drift apart.
- Release optimise (was P7-T05d2; deferred after P7-T05d1's measurement): `rszst optimize`
  gained no facepoints on any model rszst made (fixture, 7,200 and 28,800 triangles), grows
  about with the square of the size and leaves a backup beside the model it replaces. Run it
  in release builds only if a measurement on real tracks (the owner's, or one saved by
  BrawlCrate) shows a gain: optimise in the step's work folder before the model is staged
  (no `.bak` in the stage, which the pack step would put in the SZS), scale its timeout with
  the facepoints, warn on the ABMatt route; acceptance as planned: a release build of the
  fixture optimises and passes the reader and `wszst check`, a test build does not, ABMatt
  warns, no backup in `wszst list`. The backends' `optimize` (P7-T05d1) is ready.
- Course model card read during a build (P7-T05c review 1): a status refresh while a build
  runs can open the staged `course_model.brres` (the card's counts) just as the step replaces
  it, and on Windows `os.replace` fails while the file is open. The window is short and the
  status checks already hash staged files the same way. Either keep the card's last summary
  while a build runs, or retry the replace on `PermissionError`; test with a slow reader
  holding the file open while a fake step replaces it.
- Course materials window, Keep & capture (P7-T07c2 review 1): whether the built model was
  edited outside CT Studio is read when the window loads, so an edit saved in BrawlCrate
  while the window is open leaves the button off until the window is reopened. Read it
  again when the window is activated; test: open with no edit, make `edited_files` report
  one, activate the window, the button turns on.
- Course materials window without a Blender export (P7-T08 review): after an outside edit of
  the course model when the export is missing, the window shows "No course materials yet"
  and Keep & capture's tooltip says to open the model in an editor first. Give it its own
  reason (the export is needed to compare); test with an edited model and no export.
- Outside-edit visual tests (P7-T08 review): `test_dashboard_outside_visual.py[discard-*]`
  timed out in `settle_layout` in the reviewer's isolated offscreen setup, before and after
  P7-T08 (they pass in the gate and CI). Find why the banner's label heights do not settle.
- Keep material edits… under ABMatt (P7-T08 review 2): the button is hidden, but
  `DashboardOutside.request("course_model", "keep")` still opens the Materials window. Refuse
  it in `_allowed` when `made_by_abmatt`; test that a direct request emits nothing.
- Hand edits of ctstudio.toml while a project is open (P7-T08 review 2, older behaviour):
  a changed `backend` is read only on reopen, yet the Materials window's ABMatt hint says to
  edit the file. Reload the project file when it changes, or add "then reopen the project"
  to the hint; test the hint or the reload.
- An error card's visible line (P7-T09 review 2, every part): `status._judge` puts the
  blockers after "… has not been made yet", so a red card shows that line and the cause
  ("no Blender collection is chosen for it", "needs Blender, …") only in its tooltip. Put
  the blockers first for an error; test `reasons[0]` and the card's summary text.
- The skybox's "no Blender collection is chosen for it" (P7-T09 review 2) could name where
  to choose one (Project → Blender collections…), as the build's message does.
- After an export alone the bar shows only the export's result while the cards keep the
  last build's (P7-T05e2 review): add "The cards still show the last build." to the bar's
  summary when a card shows a build result; pin it in `test_export_keeps_last_build.py`.
- The "Export only: … kept" log line is labelled `[blender_export]` though it is CT Studio's
  note (P7-T05e2 review): give it its own label (e.g. `ctstudio`) once nothing reads the
  label of export lines.
- Phase 7 review (P7-GATE, Consider):
  - Hook scripts are read (`_hooks`, `shown_text`) and `HookTrust.load`/`allow` run on the
    GUI thread: a huge script blocks the window. Cap the read or use a worker.
  - `core/build/hooks.py` builds the runner flags itself (`cmd /c`, `-NoProfile
    -ExecutionPolicy Bypass -File`, `py -3`); checklist §2 puts tool flags in `core/tools`
    adapters, recorded in TOOLS.md. Move them there.
  - Each Allow leaves one more `hook_trust.json.<time>.bak` with no limit, and its
    load-then-write can lose an allowance a second CT Studio made meanwhile. Keep a few
    backups; re-read under a lock or merge before writing.
  - A UTF-16 `.ps1` shows as replacement characters in the hook question: say "not UTF-8:
    open it to read it" instead.
  - A `post_stage` hook that rewrites `course_model.brres` makes capture say it has "no copy
    of the course model it last built", hiding the reason: say the model changed after the
    build (a hook) when the stage record no longer matches.
  - Notes say "Your BrawlCrate edits" for RiiStudio edits too (`pipelines/course_model.py`
    152, 195): say "outside edits" or name the program.
  - Choosing IA8 (grey) for a colour picture (`glass.png` in the textures screenshot) gives
    no warning: warn that its colours are lost.
  - The Keep material edits… banner is set when the project is bound, so a build that falls
    back to ABMatt shows the button until the project is shown again (the Materials window
    and capture itself refuse, with the reason). Refresh `offer_keep` after a build.
  - (Verification review) After Discard from a main-window close CT Studio stays open and
    must be closed again: continue the close after Discard.
  - (Verification review) `ProjectDetailsDialog.close_now`'s busy guard has no test (a mutant
    survived); it looks unreachable while the question blocks the window. Test it, or drop
    it if it cannot happen.
  - (Verification review) Capture's ABMatt message says "because RiiStudio CLI could not run
    directly" also when backend was changed to "rszst" since the last build: word it for
    that case (the hint, build again, is right either way).

### [ ] P13-T05 — Dependency & size audit
Remove unused dependencies; check licences; package size budget; exclude unused Qt plugins/translations.
### [ ] P13-T06 — Robustness
hypothesis-based fuzzing for KCL/KMP readers and TOML loading; kill-during-write tests for atomicity;
watcher + build race review; long-path tests on Windows. Includes TD-017 (rare full-suite Qt/GIL
deadlock during worker-thread garbage collection; see STATUS Tech debt): reproduce it first, then fix.
Also TD-018 (a confirmed intermittent ~5 s whole-process stall that makes 5 s idle waits miss in
about 1 of 3 full-suite runs; capture all thread stacks when a wait passes 4 s and compare with
TD-017 first). Also: the six `discard-*` cases of tests/gui/test_dashboard_outside_visual.py
never settle ("queued dashboard/banner geometry never settled") when the project sits under a
long folder path, as in reviewers' scratch copies (P5-T10d review); they pass in the checkout
and CI. Reproduce with a long basetemp, then make the wrapped outside-section text settle.
Also (P5-T10e review): the outside-edit banner's own note ("Locked as manual …") is cleared
by ComponentCard.bind's outside.clear() on every re-bind, so another card's change wipes it;
owner decision D3 asks a card's note to stay until that card changes. Keep the pending-request
reset on re-bind, but keep the finished outcome unless the card's own part changed.
Also (P5-T10f review): Copy details has no size cap. A tool's stderr tail keeps 50 lines of up
to 1,000,000 characters each, so one copy reached 5,000,228 characters; cap the copied text
(keep the head and tail). A build step failing with something other than a CTStudioError
becomes a BuildError without details, so no Copy details appear (the traceback is only in the
log); carry the traceback as details. The test for a failing crash dialog checks only the log
message: also assert the record carries its traceback (exc_info).
Also (P5-T10h review): a dashboard card beside a taller card (Minimap beside Skybox with its
outside-edit buttons) spreads its own lines over the row height, at 100 % too; top-align the
card's layout or end it with a stretch. The high-DPI tests use Qt's default PassThrough
rounding, and QT_SCALE_FACTOR is never rounded, so they would not notice a future
setHighDpiScaleFactorRoundingPolicy that turns 1.5× into 2×; add a check with the policy if
one is ever set.
Also (P5-GATE review): the new-project wizard still checks the disk once per edit on the GUI
thread (no longer in isComplete); add a short delay and run it on the wizard's worker for slow
or sleeping network drives.
Also (P5-T10j review, docs/reviews/P5_T10_UX.md): the build bar's message labels
(BuildControls._label) wrap without wrap_text.breakable(), so a long path in a notice or
error is cut at the right edge mid-name and breaks straight after "C:"; pass the text through
breakable() as the other views do. The same message stops at four lines and shows a sliver of
a fifth (`p5-t03e21-build-error-*-150`), and a card's description stops at its line limit
without "…" at 800 × 600 with an enlarged font; show only whole lines and end the last one with
"…" (the full text is in the tooltip and Copy details). An unbuilt part that also cannot be
made right now (status.py _blockers: a tool or the .blend missing) says "problem", but the
card's one line shows only its first reason, "…has not been made yet", so the blocker is only
in the tooltip; show the blocker in the summary (for example first). The status words are
right and stay.
Also (Deep Clean #1 f review): a refused window close leaves the welcome page stopped.
`MainWindow.closeEvent` stops the welcome page before the services; when a service then
refuses (a launch or the watcher will not stop), the window stays open but
`WelcomePage._stopped` stays set, so New, Open and the recent list do nothing until restart.
Older than Deep Clean #1 and rare (needs a stuck service); give the page a resume on refusal
(or stop it last) with a test that refuses the close and then opens a project.
Also (Deep Clean #1 g review, older test gaps): `LaunchController.shutdown`'s
`or thread.ident is None` (a busy callback calling shutdown before `start()`) and its
`start` call to `may_have_started` with a thread registered but not yet running have no
launch-level test; the shared primitives are unit-tested. Add both launch tests.
Also (P6-T01b1 review, optional): the bridge runner's one-sentence rule (`runner._sentence`)
has no test for a first line with trailing spaces (`"bad.  \nmore"` must give "bad"), and for a
traceback whose exception message itself runs onto unindented lines it picks the message's last
line, not the exception line (rare; the full text is in `details`). Add the case and prefer the
last line that looks like `Name(Error|Exception|Warning): ...`.
Also (P6-GATE review, dark theme): a checkbox's outline (the source card's "Export when the
.blend is saved") is hard to see, and disabled buttons look enabled (Cancel build on the build
bar; Save in Project → Blender collections… while Blender is asked, `p6-t02c2-mapping-busy-dark`);
give disabled text and indicators enough contrast in the dark palette. The Blender source card
has no primary action: make the button most users want next (Export now, or Review mapping…
while the mapping was never reviewed) the default-looking one.
Closing flags left set when a stop raises (P6-GATE recheck): `MainWindow.closeEvent` sets
`export_on_save.closing(True)` and `mapping_prompt.closing(True)` and undoes them only when
the welcome or services stop returns False; if a stop raises instead, both stay set and the
window stays open with saves no longer exported. Wrap the stops, clear both flags, re-raise.

### [ ] P13-T07 — Security review
Subprocess argument handling, manifest path traversal, hook script execution consent, download
verification, no secrets in logs/diagnostics.
### [ ] P13-T09 — Remember window size and position? (ask the owner again)
Asked before the release candidate (P13-T08). Owner decision D5 (2026-11-26) was "not for
now", to be asked again once the owner has used CT Studio hands-on. Ask first (remember in
settings.json, clamped onto the screen / in Qt's store / no); build only what is chosen,
with tests for an off-screen or vanished monitor.
### [ ] P13-T08 — Release candidate
Changelog, version bump, docs pass, final HC-lite smoke test request to the human.
### [ ] P13-DEEPCLEAN — Deep Clean #3 (extended checklist)
