# Phase 7 review brief — Course model pipeline
**Reviewer:** verify independently; this is orientation, not evidence.
Repository `C:\dev\ct-studio`.

## Goal and exit
Milestone M2: saving in Blender rebuilds `course_model.brres` with sensible texture formats and
material settings, and never loses edits made in BrawlCrate/RiiStudio. Exit (PHASE_07 header):
fixture end-to-end auto build passes `wszst check`; captured edits survive regeneration; HC2
passed (the owner's checkpoint, after this gate). This gate covers P7-T01 … P7-T09, all ticked
(P7-T05d2 release optimise deferred to Phase 13 after the P7-T05d1 measurement).

`git diff --shortstat phase-06-done..HEAD`: 197 files, +27.5k (src 79 files +8.1k; tests 101
files +17.6k; docs 12 files +1.3k; 1 workflow). New code: `core/pipelines/` (BrresBackend,
`rszst_backend`, `abmatt_backend`, `backends`, `course_model`, `course_pictures`,
`course_textures`, `texture_formats`, `material_settings`), `core/formats/brres.py` (reader),
`core/textures/` (analyze, recommend, rows, thumbs), `core/materials/` (rules, overrides,
dae_map), `core/build/{course_model_step,model_summary,hooks,hook_trust}.py`,
`core/components/{capture,capture_diff,capture_report,forget}.py`, `core/tools/{abmatt_commands,
import_args,wiimm_brres,wszst_extra,wszst_options}.py`, CLI `capture`/`forget`, GUI Textures and
Materials windows (`textures_*`, `materials_*`, `material_editors`, `material_filters`,
`model_details`), `hook_question`. Owner decisions 2026-12-23: export-only on save, an export
keeps the last build's log and card results (P7-T05e2), and agent decisions confirmed (STATUS).

## Checks to reproduce
On this Windows git-bash host, first
`export PATH="/c/Users/admin/AppData/Local/Microsoft/WinGet/Links:$PATH"; unset PYTHONPATH`.
- `uv run python scripts/check.py --all` (local gate at `0d8e95d`: 7,615 passed / 12 skipped).
  Check CI at `2c373be`: Windows 7,610/17, Ubuntu 7,605/22.
- Integration (real tools incl. Blender 5.2 in `.tools/`): `uv run pytest -p no:cacheprovider
  -q -m "integration and not network" tests/integration -rs` (local 220 passed / 25 skipped at
  `e2d37b4`). CI at `e2d37b4`: Windows 218/21, Ubuntu 222/17.
- Phase-7 real-tool files: `tests/integration/test_course_model_*real.py`, `test_brres_*`,
  `test_capture_real.py`, `test_material_preservation.py`, `test_skybox_build_real.py`,
  `test_abmatt_*`, `test_build_hooks*`.
- Mutation spot-checks only in a scratch copy (`git worktree add`), never the live tree.

## Known limits to challenge
- Deferred to P13-T04 (PHASE_13 lines ~99-200): BRRES reader shared copies, non-ASCII material
  names, missing layer pictures, Textures "Changed by you" while open, the export record read
  twice, card text for a Blender minimap without ABMatt, release optimise (`rszst optimize`),
  card reads during a build, Keep & capture details, outside-edit visual timeouts in isolated
  copies, hand edits of ctstudio.toml while open, error cards' visible line, two P7-T05e2 notes.
  TD-025/026/027 (P13-T06).
- Unverified until HC2: TEV/indirect/multi-layer/PAT0/CLR0/LightSet capture, a BrawlCrate-saved
  BRRES re-importing into rszst, real material counts and timings, a Blender skybox in Dolphin.
- Copyright: no game data in the repo; recordings come only from generated test files.
