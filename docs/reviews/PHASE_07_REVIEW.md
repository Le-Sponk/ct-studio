# Phase 7 review — Course model pipeline

Independent fresh-context review of `19ab972` plus `docs/reviews/PHASE_07_BRIEF.md`, in a
detached worktree. The reviewer ran `scripts/check.py --all` (7,603 passed, 21 skipped, 3
failed: the three that need the vendor submodule a fresh worktree lacks; ruff, pyright, import
contracts, complexity, dead code and file lengths all passed; coverage 98 %, Phase 7 modules 98-
100 %), the Phase 7 real-tool integration files read-only from the checkout (13 files, 77
passed, 0 skipped), a fuzz of CT Studio's BRRES reader (20,000 damaged synthetic archives: no
error but `BrresReadError`), 10 scratch mutants (10/10 caught by an assertion; one, the trust
file's folder key, only by a GUI test) and 9 offscreen pictures, light and dark, judged by eye.
No copyright material entered the repository: only `.py .md .toml .json .txt .yml` files were
added since `phase-06-done`. Verdict: PASS (no Must fix). Line references are to `19ab972`.

## Must fix

None.

## Should fix — resolved

1. `gui/dashboard_builds.py:230-236`, `core/build/hook_trust.py:47`: Allow and build could
   crash when the trust file's folder could not be made (a file in its place): `mkdir` raised a
   raw `OSError` past the Build page. `HookTrust.allow` now says "Could not make the folder for
   hook_trust.json, so the scripts were not allowed." with what to check
   (`test_hook_trust.py`; `test_allow_that_cannot_be_saved_says_so[its folder is a file]`, both
   failing on the old code).
2. `components/capture.py:91-98`, `gui/launch_text.py:37-40`, `materials_service.py:98-101`:
   Keep & capture looked only at the project file's backend; with `backend = "default"` a build
   uses ABMatt when RiiStudio CLI only runs through Wine, and the capture then failed with
   advice about saving again. The build now records which tool made its kept copy
   (`.ctstudio/built/course_model.backend`, `built_backend`, `made_by_abmatt`); capture
   refuses an ABMatt-made model with "The last build made the course model with ABMatt,
   because RiiStudio CLI could not run directly, …" and what to do, the Materials window turns
   Keep & capture off with that reason, and the banner does not offer Keep material edits…
   (`test_course_model_step.py`, `test_capture.py`, `test_materials_capture.py`,
   `test_course_model_open_in.py`; 8 planted faults in this path all caught). The banner is
   set when the project is shown, so after a build that fell back to ABMatt it can offer the
   button until then; the window and capture refuse with the reason (P13-T04).
3. `docs/user/PROJECT_NAVIGATION.md:256-257`: the textures section still said builds did not
   use the choices; Course materials… had no section. Corrected, a "Choosing course material
   settings" section added (Escape with unsaved choices, cut-out built as solid), and
   `test_user_guide_menu.py` requires each Project menu item to open a section of its own
   (fails on the old guide).
4. `docs/ARCHITECTURE.md` §3 lacked 23 Phase 7 modules. Added; `test_architecture_tree.py`
   fails when a module under `src/ctstudio` is missing from §3 or §3 names one that is gone.
5. Pictures (checklist §5) of the hook question, Course materials… after Keep & capture with
   kept rows and Forget those, and the Keep material edits… banner: `test_p7_gate_visual.py`
   (`p7-gate-*-{light,dark}.png`, judged by eye). Settings → Advanced's argument problems
   (P7-T06a) were already pictured: `p5-t08e1-advanced-project-*` shows "Builds stop until
   this is changed: "--szs-dir": …".
6. `materials/rules.py:9-11,53`: cut-out materials are built as solid, yet the see-through
   note told users to use cut-out. The note now says cut-out "is built as solid for now"
   (`test_material_rules.py` pins it); the alpha test is new task P8-T09 (measure what each
   backend does, then set it, with real-tool tests); HC2 step 2 says what to expect and asks
   for a Dolphin note on a fence.
7. `views/project_details.py:238-240`: Escape, Cancel or the window's close threw away unsaved
   choices in Course textures… and Course materials…. They now ask "Discard your unsaved
   changes to the course textures and close?" (Cancel is the default and keeps the window and
   its choices); closing the main window meanwhile asks the same and stays open
   (`test_details_unsaved.py`).

## Consider — done, logged or dismissed

- Done: `test_hook_trust.py` checks the folder key directly (letter case, `..`, a relative
  path), so the reviewer's M7 mutant fails a unit test, not only a GUI one.
- Quality of the fixes: three rounds of planted faults over the changed code (21 faults:
  trust folder and key, the ask-first close on both windows and the main window, its
  wording and default button, the see-through note, the ABMatt record and its three users),
  all caught by an assertion; pyright strict on Windows and Linux; complexity within limits
  after `_abmatt_reason` was split out of `_capture_controls`.
- Logged to P13-T04: hook scripts and the trust file are read on the GUI thread (cap or move
  to a worker); hook runner flags (`cmd /c`, `-NoProfile -ExecutionPolicy Bypass -File`,
  `py -3`) belong in `core/tools` and TOOLS.md; one more `hook_trust.json.<time>.bak` per Allow
  with no limit, and a second CT Studio's Allow can be lost; a UTF-16 script shows as
  replacement characters (say "not UTF-8: open it to read it"); a `post_stage` hook rewriting
  `course_model.brres` makes capture say it has no copy of the model it built; notes say
  "Your BrawlCrate edits" for RiiStudio edits; IA8 chosen for a colour picture gives no
  warning; refresh the banner's Keep offer after a build.
- Done: the phase file's `#### P7-T05b` heading now has its checkbox like the other parents.
- No objection to the P13-T04 deferrals or TD-025/026/027.

## Verification reviews

1. Fix commit `2fca379`: NEEDS_FIXES (findings 1, 3, 4, 6 confirmed; 150 targeted tests,
   pyright, ruff, limits; 17 planted faults, 14 caught). Three gaps, fixed in the follow-up:
   - A. The Open in… note still promised Keep material edits… after a build that used
     ABMatt: `edit_note` now takes the project folder and uses `made_by_abmatt`
     (`test_the_course_model_note_is_the_app_s_own` writes the record).
   - B. A choice still open in a Course textures… cell was lost without asking when the
     window was closed from its title bar or the main window closed: `reject` and the main
     window's close first commit it (`finish_edits`; `test_details_unsaved.py`, both ways).
   - C. The banner picture showed its buttons off: the test turns them on as the dashboard
     does and asserts it; the new pictures were looked at again.
   Also taken: `IMPL_VERSION` 2, so projects built before the tool record rebuild the course
   model once and get one; the ARCHITECTURE guard compares package paths (a name in two
   packages, like `status.py`, dropped from one now fails). Logged to P13-T04: continue a
   main-window close after Discard, test or drop `close_now`'s busy guard, and the ABMatt
   capture message after backend was changed since the last build.
2. Follow-up `790c664`: gaps A, B and C confirmed closed and no new defect (both windows ask
   for a choice still open in a cell, also during the question, a save, or with the editor
   already deleted; the tree guard reads all 211 modules and fails when one of two same-named
   modules is dropped; 18 planted faults, 15 caught). NEEDS_FIXES for tests only, added in
   the next commit: the Course materials… half of fix B (a list moved without a click, then
   the window or the main window closed), the dashboard passing the project folder to the
   Open in… note (the record written, the setting still "default"), and the step's version 2
   pinned (`test_the_kept_copy_says_which_tool_made_it`). All three surviving faults are
   now caught (29 planted faults over the gate's fixes, all caught by an assertion).
   `main_window.py` is at 397 of 400 lines: the next change to it splits it first.
3. Tests `f97cac8`: PASS on the tests themselves (each new test fails with an assertion under its fault, five repeat runs all pass, nothing left running; pyright, ruff and limits clean). It corrected one figure here (Integration on Windows is 218 passed, 21 skipped) and asked the Course materials… main-window test to check why the close was refused; both done in the closeout commit, and that test now also catches the main window's missing commit of an open cell.

## Gate evidence

- Local gate on the fixes (scripts/check.py --all through gate.py): 7,639 passed, 12 skipped,
  269 deselected; ruff, pyright strict, import contracts, xenon, vulture and file lengths pass.
- CI on `2fca379`: Check green on Windows (7,634 passed, 17 skipped) and Ubuntu (7,629
  passed, 22 skipped).
- Local gate on the follow-up: 7,641 passed, 12 skipped; 26 planted faults over all the
  gate's fixes, each caught by an assertion.
- CI on `790c664`: Check green on Windows (7,636 passed, 17 skipped) and Ubuntu (7,631
  passed, 22 skipped); Integration green on `2fca379` and `790c664`, each time Windows 218
  passed, 21 skipped and Ubuntu 222 passed, 17 skipped.
- CI on `f97cac8` (tests only): Check green, Windows 7,640 passed, 17 skipped; Ubuntu 7,635 passed, 22 skipped (jobs 158979931877, 158979932349).
- Verdict: Phase 7 passes its gate. Tag `phase-07-done`; next P7-HC2 (owner) and P6-T07.
