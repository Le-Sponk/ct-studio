# Phase 6 review — Blender bridge

Independent fresh-context review of `8c20a09` plus `docs/reviews/PHASE_06_BRIEF.md`, in a
detached worktree. The reviewer ran `scripts/check.py --all` (6,491 passed, 3 failed: all three
need the vendor submodule a fresh worktree lacks; ruff, pyright, import contracts, complexity,
dead code and file lengths all passed; coverage 97 %, `core/bridge/*`, `runner.py`,
`folder_swap.py`, `object_files.py`, `mapping_dialog.py` and `source_card.py` at 100 %), the
real-tool integration selection read-only from the checkout (159 passed, 23 skipped, none of
them Blender or bridge tests), 13 offscreen screenshots judged by eye, pylint duplicate-code and
radon (nothing worse than B). Scratch mutations: 14/14 caught across 9 modules. No copyright
material entered the repository. Line references are to `8c20a09`.

## Must fix — resolved, independently rechecked

1. `core/build/blender_export.py:123-140`, `core/bridge/issues.py:78,149`: a project whose
   collection mapping was never reviewed exported with the default names (Course, KCL, Skybox),
   and a `.blend` without them failed as `BLENDER_EXPORT_FAILED` "Fix what the message names in
   the .blend…", pointing away from the real fix; the plan's promise to open the review after a
   `.blend` is chosen (P6-T02, T02b, T02c2) was neither delivered nor deferred. Fix: a new Issue
   `BLENDER_COLLECTION_MISSING` for "no collection named …" and "… has no visible meshes" with
   the hint "Choose the right collection in Project → Blender collections… (Review mapping… on
   the Blender source card), then build again." (pinned against the real menu and button texts)
   and, while unreviewed, "CT Studio used the default collection names because the mapping was
   never reviewed."; new `gui/mapping_prompt.py` opens the review once after the new-project
   wizard or Project details binds a `.blend` (writable project, a part made in Blender, never
   reviewed), after the first status check and never while a build or launch runs. Exports
   whose default names match keep working. Opening a project never asks; a project made by
   `ctstudio new --blend` gets the Issue on its first failing export. Tests:
   `test_mapping_prompt.py`, `test_bridge_issues.py`, real Blender
   `test_a_collection_the_blend_lacks_says_where_to_choose_one`.

## Should fix — resolved

1. `views/mapping_dialog.py:198-218`: no Copy details for a failed inspection. Added (message,
   Blender's output, the `blender.log` path when Blender ran); `test_mapping_dialog_details.py`.
2. `gui/export_on_save.py:159-160`: the failure note read "Could not save the choice: Could not
   save…\nNext:". Now built from the error's message and hint; exact texts tested.
3. `core/build/object_files.py:42,139-140`: removing what an earlier build placed was outside
   the error handling (a recorded name now a folder crashed as a bare NodeFailed). Now
   `OBJECTS_COPY_FAILED` naming the item; `test_build_object_files.py`.
4. Docs: ARCHITECTURE §2/§3/§12, `BRIDGE.md` (plan_build, the new Issue, the prompt, exit
   codes), the `run_job.py` docstring and AGENTS.md now match the code. The import contract was
   tightened to match AGENTS.md: `blender_bridge` may import only `core.bridge`'s file
   modules, `core.errors` and `core.fsutil`, indirect imports included.
5. `integration.yml` paths missed `gui/mapping_service.py`. A unit test now follows every
   integration test's imports recursively and requires each module in the push paths; it
   found and added `core/project/**`, `core/components/**`, `core/formats/**`,
   `gui/project_details.py`, `core/platform.py` and three package `__init__.py` files.
6. Dark-theme screenshots of every mapping dialog state plus a "Blender failed" picture
   (`p6-t02c2-mapping-*-dark.png`, `p6-gate-mapping-blender-failed{,-dark}.png`), checked.

## Consider — done, logged or dismissed

- Done: one `KIND_LABELS` (`core/bridge/job.py`), one `BRIDGE_FAILED`/`USAGE`
  (`core/bridge/files.py`), `core/bridge/addon.require_addon()` shared by the export step and
  the mapping service, one mesh-selection loop in `blender_scene.py`, Blender compatibility
  runs on `blender_bridge/**` and `core/bridge/**` changes.
- Logged: bridge files must ship as plain `.py` for Blender (P12-T03); export on save clears
  the last build's log and cards (P7-T05); dark-theme checkbox outline, disabled Cancel build
  and disabled Save looking enabled, no primary action on the source card (P13-T06).
- The exit criterion's minimap: course, KCL and skybox are exported in one launch
  (`test_build_blender_export_blender.py`), the whole-scene minimap source in another
  (`test_bridge_blender.py`); a fixture variant with a Minimap collection is P8-T03's, where
  the minimap is consumed (the only fixture with one is the deliberately broken one).
- No objection to the P13-T04 deferrals listed in the brief.

## Verification reviews

- First recheck: NEEDS_REVISION. With a prompt waiting for a running build, closing the window
  stopped the build, the prompt opened the review mid-close and `closeEvent` raised
  `ProjectError`. Fix: `MappingPrompt.closing()` set and undone exactly like export-on-save's
  (`test_mapping_prompt_close.py`, build and launch); tests for two surviving mutants (a wish
  made moot meanwhile, a cancelled Project details).
- Second recheck: APPROVE; 9/9 of its mutants caught. Its note that both closing flags stay set
  if the services' stop raises instead of refusing (a pattern older than this fix) is logged to
  P13-T06.

## Gate evidence

- Fix commit `def955b`: mutants 40 + 6 assertion-caught; local `check.py` 6,543 passed;
  local integration 161 passed / 23 skipped. CI: Check Windows 151051593095 (6,538 / 15),
  Ubuntu 151051593358 (6,538 / 15); Integration Windows 151051592952 (160 / 21), Ubuntu
  151051593243 (164 / 17); Blender compatibility (4.5.14) Windows 151051593029 and Ubuntu
  151051593363 (32 / 0 each).
- Phase 6 leaves (P6-T01 … P6-T06) were each committed green; P6-T07 (stretch) is a proposal
  awaiting the owner (STATUS "Needs human — non-blocking", "Plan changes" 2026-12-08).
