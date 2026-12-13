# Phase 6 review brief — Blender bridge
**Reviewer:** verify independently; this is orientation, not evidence.
Repository `C:\dev\ct-studio`.

## Goal and exit
The `.blend` is the source of truth; exports happen automatically and headlessly. Exit (PHASE_06
header): fixture `.blend` → exports for course, KCL, skybox (and minimap source if present) in
one Blender launch, on Linux and Windows CI; errors become actionable Issues. This gate covers
P6-T01 … P6-T06 (all ticked). P6-T07 (stretch, live link in the add-on) is a written proposal
(`docs/dev/ADDON_LIVE_LINK.md`) awaiting the owner's decision; it stays open and does not block
the gate (STATUS "Plan changes", 2026-12-08).

`git diff --shortstat deepclean-1-done..HEAD`: 168 files, +19k (src 49 files +5.3k; tests 91
files +11.5k; docs 14 files +1.1k; scripts 8 files +0.8k; 3 workflows). New code:
`src/ctstudio/blender_bridge/` (runs inside Blender: `run_job`, `runner`, `blender_scene`,
`preview_mesh`, `scene_checks`), `core/bridge/` (job/result schemas, `run`, `addon`, `files`,
`inspection`, `mapping`, `mapping_names`, `preview`, `issues`, `scene_checks`, `scene_issues`),
`core/build/{blender_export,folder_swap,object_files}.py`, GUI `mapping_service`,
`mapping_text`, `views/mapping_dialog`, `views/source_card`, `source_text`, `export_on_save`,
`project_menu`, `views/card_focus`. CI: `scripts/ci_blender.py`, `.github/workflows/
blender-compat.yml`, `record-linux.yml` job "Record bridge failures". Docs: `docs/dev/BRIDGE.md`.

## Checks to reproduce
On this Windows git-bash host, first
`export PATH="/c/Users/admin/AppData/Local/Microsoft/WinGet/Links:$PATH"; unset PYTHONPATH`.
- `uv run python scripts/check.py --all` (local at `8c20a09`: green, 6,503 passed). Check CI on
  Windows + Ubuntu green at `8c20a09` (6,498 passed / 15 skipped each).
- Integration (real tools incl. Blender 5.2.2 in `.tools/`): `uv run pytest -p no:cacheprovider
  -q -m "integration and not network" tests/integration -rs` (local 159 passed / 23 skipped).
  CI at `f424258`: Integration Windows 158/21, Ubuntu 162/17; Blender compatibility (4.5.14)
  30/0 on both; Record bridge failures artifact reviewed (STATUS platform gaps).
- Blender-only files: `tests/integration/test_*_blender.py` (six files, 30 tests).
- Mutation spot-checks only in a scratch copy (`git worktree add`), never the live tree.

## Known limits to challenge
- Exports feed nothing yet: Export now / export-on-save run only the Blender export until
  P7/P8 consume it; builds do not cancel a waiting save export until P7-T05.
- Deferred to P13-T04: apostrophe paths in the WinError-2 rule, `run_job.py` named in the
  pre-start message, drive-letter mangling in Blender error text, reach-check gaps (kclEncode
  transforms, instancing, objects outside the view layer), the per-vertex loop, the part-card
  banner height on long paths, a silent no-op while a build cannot start, CI scripts outside
  pyright, Wiimm's download site certificate.
- Supported Blender range 4.5 ≤ v < 6.0 is not yet confirmed by the owner.
- Copyright: no game data in the repo; recordings come only from generated test `.blend` files.
