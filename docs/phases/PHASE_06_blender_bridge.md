# Phase 6 — Blender bridge

**Goal:** the `.blend` is the source of truth; exports happen automatically and headlessly.
**Exit:** fixture `.blend` → exports for course, KCL, skybox (and minimap source if present) in one
Blender launch, on Linux and Windows CI; errors become actionable Issues.
**Read first:** SPIKES.md §S2, ARCHITECTURE §12.

### [x] P6-T01 — Bridge job runner (T01a–T01d)
**From S2 (P0-T05) and the merged add-on refactor, already proven:** call the add-on's
export *functions* directly — `export_kcl`, `export_collada` and `export_minimap_brres`
(add-on `ffa905f` or later) — passing `KclExportOptions` / `ColladaExportOptions` /
`MinimapExportOptions` and a `report(level, message)` collector. Each returns a result
dictionary (`ok`, `filepath`, `objects`, `triangles`, `skipped_objects`, `error`, plus
KCL `extent`, Collada `method`/`textures`/`texture_conflicts`, minimap `method`), so the
runner reads counts and skipped names from the return value and **must not parse stdout**.
The `bpy.ops` operators (`kcl.export`, `export.autodesk_dae`, `export_scene.objkcl`,
`export.minimap`) remain as wrappers and still work under `-b --factory-startup`; prefer
the functions, and use `export_scene.objkcl` via `bpy.ops` since it has no extracted form.
One thing the runner must still do itself: extend `PATH` with both
`.tools/wiimms-szs-tools/bin` and `.tools/abmatt/bin` before launching, because factory
startup discards add-on preferences. The pre-flight ABMatt and "every mesh has a material"
checks are no longer required — the add-on now returns a typed reason for both — but the
runner should map a failed result onto `error.json` rather than assuming success. The
add-on directory name `blender-mkw-utilities` is not importable: stage/vendor it under a
valid module name.
`blender_bridge/run_job.py` (stdlib + bpy only): parse `job.json` (schema versioned: blend path,
add-on dir, output dir, list of exports with options), register the add-on from `vendor/`, run the
exports using the entry points chosen in S2, write `export_manifest.json` (per export: files, object
names, material → texture mapping, triangle counts, extents in game units, skipped objects + reason,
warnings, timings, Blender version, add-on commit). On failure: write `error.json`
(`{code, message, details}`) and exit non-zero. Also write `preview_mesh.npz` if `numpy` is available
inside Blender (it is bundled with Blender); otherwise a compact binary fallback.
**Acceptance:** integration test on the fixture produces all files; schema documented in
`docs/dev/BRIDGE.md`; job/manifest schema unit tests on the core side.
Split (2026-11-29, more than one session; each sub-task its own tested commit). The field
list in `docs/dev/BRIDGE.md` (T01a) replaces the one above.

#### [x] P6-T01a — Job, manifest and error schemas (core side) (commit e6716ad)
Typed, versioned `job.json` / `export_manifest.json` / `error.json` in `core/bridge/`: write a
job, read a manifest or an error, refuse unknown versions and damaged files with typed errors.
Field list in `docs/dev/BRIDGE.md`. No Blender yet.
**Acceptance:** unit tests for round trips, version refusal and each damaged-file case.

#### [x] P6-T01b — `run_job.py` inside Blender (T01b1 + T01b2)
`blender_bridge/run_job.py` (stdlib, `bpy` and `ctstudio.core.bridge`, itself stdlib-only):
read the job, stage the add-on under an importable name, call `export_kcl` /
`export_collada` / `export_minimap_brres` (and `export_scene.objkcl` through `bpy.ops`) with a
`report` collector, write the manifest from the
returned dictionaries (never stdout), or `error.json` and a non-zero exit.
**Acceptance:** integration test on the fixture `.blend` writes every requested export and a
manifest that the T01a reader accepts; a deliberately failing export writes `error.json`.

Split (2026-11-30): the bridge logic is ordinary Python tested with a stand-in scene; only a
thin layer touches `bpy`.

##### [x] P6-T01b1 — Bridge runner logic (commit 1a5bb7d)
`blender_bridge/runner.py` (no `bpy`): read the job, check the opened `.blend`, load the
add-on, refuse unknown option names, run each export through a `Scene` interface, turn the
add-on's result dictionaries and reports into the manifest, or stop at the first failure with
`error.json` naming the stage; a preview request is refused until T01d.
**Acceptance:** unit tests with a stand-in scene for success, every stage's failure, an export
that raises, a failed result, unknown options and non-finite extents.

##### [x] P6-T01b2 — Blender scene and entry script (commit e20cddb)
`blender_bridge/blender_scene.py` (the `bpy` side: add-on from `addon_dir`, collection
selection, the three export functions and `export_scene.objkcl`) and `run_job.py`.
**Acceptance:** the integration test above on the fixture `.blend` with real Blender 5.2
(`tests/integration/test_bridge_blender.py`).

#### [x] P6-T01c — Launching a job from core (commit 4715144)
`core/bridge/run.py`: write the job, start headless Blender through `core/tools/blender.py` with
`.tools/wiimms-szs-tools/bin` and `.tools/abmatt/bin` first on `PATH`, return the typed manifest
or the typed error (exit codes and missing files included).
**Acceptance:** unit tests with a fake Blender for success, `error.json`, a crash with no
result file and a damaged manifest; integration test end to end on the fixture.
**Note for the build step that calls it:** `bridge_tool_dirs()` finds Wiimm's tools and
ABMatt as doctor does but does not read CT Studio's tool settings; the caller passes the
configured folders as `tool_dirs`.

#### [x] P6-T01d — Preview mesh (commit b3b4f2d)
`blender_bridge/preview_mesh.py`: `preview_mesh.npz` (positions, normals, uvs, material ids) with
Blender's bundled numpy, or the documented compact binary fallback; listed in the manifest.
**Acceptance:** integration test reads the file back with numpy and checks its shapes against
the manifest's triangle count; unit test for the fallback format.

### [x] P6-T02 — Collection mapping & conventions
Detect on project creation: collections named like Course/KCL/Collision/Skybox/Minimap
(case-insensitive, configurable synonyms); KCL candidates = objects with valid `_F####` suffix
(same rule as the add-on). A lightweight inspection job (`inspect` mode in run_job) returns
collections, object counts and flag-suffix stats in < 5 s for the fixture. Mapping review dialog in
the GUI (choose collection per component; show counts; warn on objects without flags in the KCL
collection).
**Acceptance:** inspection integration test; dialog pytest-qt test with a recorded inspection JSON.
Split (2026-12-04, more than one session; each sub-task its own tested commit):

#### [x] P6-T02a — Inspection job (commit ca16d4a)
A job with `inspect` true (and no exports or preview) makes `run_job.py` write
`inspection.json` instead of a manifest: Blender and add-on versions, the scene's mesh count
and KCL-flagged count (the add-on's own flag rule, `checkFlagInName001`), and per collection
its parent, its meshes (child collections included), how many are visible, how many have a
KCL flag, and the names of those without one. Core: typed `Inspection`, its reader and
writer, and `run_inspection` beside `run_job`.
**Acceptance:** unit tests for the format, the runner (stand-in scene) and the launcher;
integration test on the fixture in real Blender, the inspection itself under 5 s.

#### [x] P6-T02b — Suggested mapping (commit 912b394)
Core: from an `Inspection`, suggest one collection per component (Course, KCL/Collision,
Skybox, Minimap; names matched case-insensitively, synonyms configurable), with warnings (a
KCL collection holding meshes without a flag, a component without a candidate). T02c's dialog
runs it when a project gets its `.blend`.
**Acceptance:** unit tests over recorded inspections (the fixture's and hand-made ones).

#### [x] P6-T02c — Mapping review (T02c1–T02c2)
GUI: choose the collection per component, show its counts, warn on meshes without a KCL flag
in the KCL collection; the choice is saved with the project. Split in two because the dialog
needs a service that does not exist yet (where the bundled add-on is, running the inspection
for the open project, saving `[blender.collections]`).

##### [x] P6-T02c1 — Mapping service (commit 57264fb)
Blocking service for the dialog, called from its worker: the bundled add-on's folder and
pinned commit (`core/bridge/addon.py`); `load` (refused for a read-only project; cancellable)
reads the project file (Project details' snapshot), inspects the project's `.blend` into
`.ctstudio/inspect/` with the configured Blender and returns the inspection, the suggestion
(with the user's `collection_synonyms`) and the saved mapping (None until one was saved);
`save` writes the chosen collection per part into `[blender.collections]` with
`reviewed = true` through `persist_snapshot` (stale-input checks, backup).
**Acceptance:** unit tests with a fake runner and a recorded inspection (no source, missing
`.blend`, Blender failing, damaged settings, saved mapping round trip, stale project file);
one integration test inspecting the fixture's project through the service.

##### [x] P6-T02c2 — Mapping review dialog (commit e55570d)
The dialog (opened from the project menu; the source panel's "Review mapping" button and the
prompt after choosing a `.blend` come with P6-T05): one choice per part listing the
collections (meshes / selectable / flagged shown beside each), "(none)" for skybox and
minimap, the suggestion preselected while no mapping was saved (a saved name Blender no longer
has is shown as missing), the notes for the current choice, Save through the service. The
inspection and the save run on the dialog's joined worker, one at a time; closing while
inspecting cancels and joins it. Save is off for a read-only project or during a build; a
failed inspection or save (project, Blender, tool not found, settings errors) is shown with
its next step in the dialog; the saved manifest is published on the GUI thread after the
join.
**Acceptance:** pytest-qt test with a recorded inspection JSON; screenshots reviewed.

### [x] P6-T03 — Export node (commit 6902ab4)
Single node `blender_export` producing all requested exports into `.ctstudio/exports/`. Inputs: `.blend`
fingerprint, external images referenced by the previous export manifest, mapping + export options,
bridge version, add-on commit, Blender version. Resource tag `blender`. Downstream nodes depend on
specific files from the manifest.
**Acceptance:** cache test — re-saving the `.blend` without changes still re-exports (content differs;
acceptable) but downstream nodes skip when exported files' hashes are unchanged.

### [x] P6-T04 — Error mapping
Translate add-on/bridge output into Issues: objects without KCL flags; meshes without materials (the
add-on already reports some); missing/unsaved/packed images; extents beyond ±131071; Blender version
unsupported; add-on failed to register; tool not found inside Blender.
**Acceptance:** tests from recorded failure outputs (create them with deliberately broken fixtures).
Split (2026-12-07, more than one reviewable change): T04a maps what the add-on and the bridge
already report; T04b adds the scene checks the add-on does not make, which need new
Blender-side measurements and manifest fields.

#### [x] P6-T04a — Bridge failures and add-on warnings as Issues (commit f94bd56)
`core/bridge/issues.py`, used by `blender_export`: a stopped run becomes the step's
`StepFailed` Issue (tool not found inside Blender, minimap meshes without a material, add-on
failed to register, other export failures, Blender could not open the `.blend` or crashed),
an unsupported Blender version (`error.json`/manifest `blender_version`) is named first, and
a finished run's add-on warnings become warnings on its result. `error.json` gains the
optional `file` and `blender_version`.
**Acceptance:** unit tests over recorded real failures and manifests from deliberately broken
fixtures (`scripts/fixtures/make_broken_blends.py`, `scripts/record_bridge_failures.py`);
integration tests for the main cases in real Blender.

#### [x] P6-T04b — Scene checks as Issues (commit 1f909ac)
The Blender side measures, per export, what the add-on does not report, as optional manifest
fields: meshes in the collision collection without a KCL flag (the KCL export's own skip
list within the selection), images the exported materials use that are missing, unsaved
(generated) or packed, KCL coordinates beyond ±131071 in game units per axis with the objects
reaching them (`kclExportScale` applied), and Collada meshes without a material; core maps
them to Issues (`BLENDER_KCL_UNFLAGGED`, `BLENDER_IMAGE_MISSING`/`_UNSAVED`/`_PACKED`,
`BLENDER_TOO_BIG`, `BLENDER_NO_MATERIAL`); checks that raise inside Blender never fail a good
export (`BLENDER_CHECK_FAILED`, a warning).
**Acceptance:** unit tests over recordings from more broken fixtures; integration tests for
the main cases.

### [x] P6-T05 — Source panel & auto-rebuild
GUI: source card/header shows `.blend`, last export time and summary, "Open in Blender", "Export now",
"Review mapping". Option "Rebuild when .blend is saved" (watch `.blend`, ignore `.blend1`, debounce
2 s, don't start while a build runs — queue one).
**Acceptance:** pytest-qt test simulating a save triggers exactly one build.
Split (2026-12-07, more than one reviewable change): T05a is the card and its actions, T05b
the rebuild on save.

#### [x] P6-T05a — Blender source card and actions (commit 8965ab0)
The dashboard's first card shows the `.blend`, when the last export finished, how long it took
and each exported part's objects and triangles (read with the statuses,
`blender_export.last_export`), with Open in Blender (moved from the header), Export now
(`plan_build(..., only="blender_export")`: just the Blender export, through the dashboard's
build owner) and Review mapping… (Project → Blender collections…); each says why it is off.
**Acceptance:** pytest-qt tests: the card is the grid's first cell; a status result's export
is shown (or why it could not be read); Export now plans only `blender_export`; Review
mapping… opens the dialog; light/dark pictures.

#### [x] P6-T05b — Rebuild when the .blend is saved (commit 6e0f069)
Option "Rebuild when .blend is saved", kept per project: watch the `.blend` (ignore `.blend1`
and `.blend@`), debounce 2 s, never start while a build runs — queue one, nothing while the
option is off.
**Acceptance:** pytest-qt test simulating a save triggers exactly one build.
As built: the card's choice is worded "Export when the .blend is saved" (`[blender]
export_on_save`, written only when on; off in older files): until P7/P8 build from the export, a
save runs the same export-only run as Export now, through the build owner. A run that starts
before any newer save and whose steps include `blender_export` drops the waiting or queued
save export (today Export now; builds join at P7-T05 without a change here, see the note there).

### [x] P6-T06 — Cross-platform integration (commit f424258)
Integration tests on Linux and Windows CI using the fixture; Blender 5.2 LTS required, 4.5 LTS in a
weekly compatibility job.
**Acceptance:** both OS green.

### [ ] P6-T07 — (stretch, needs human approval) Live link in the add-on
Propose a small, isolated change to the add-on repo: a "CT Studio" panel with "Export to project"
and "Auto-export on save", writing the same export manifest into the project's `.ctstudio/exports/`.
Write the proposal in `docs/dev/ADDON_LIVE_LINK.md` and add a non-blocking "Needs human" item. Only
implement (on a branch in the submodule) after approval.
Status (2026-12-08): proposal written (`docs/dev/ADDON_LIVE_LINK.md`: design A in-session export,
lighter design B "ask CT Studio to export", recommendation B) and the STATUS "Needs human —
non-blocking" item added; implementation awaits the owner's decision, so the task stays open.
Approving splits it into parts (see the proposal's decision table); rejecting closes it.
**Owner decision 2026-12-23: approve B** — one leaf after P7-GATE: the panel's "Export to
project" button writes `.ctstudio/requests/export`; CT Studio, running with that project
open, runs its normal Export now (the same rules as a save: the dashboard must be free). The
panel shows whether CT Studio's "Export when the .blend is saved" is on. The add-on module
(~60 lines, off unless enabled in its preferences) goes on the fork branch
`ctstudio/live-link`, merged into the fork and pinned only with the owner's OK.
**Acceptance:** CT Studio: unit and pytest-qt tests that a request file starts one export,
only for the open project and never while it cannot start one; the add-on: a headless
Blender test that the operator writes the request (the panel is only checked as registered).

### [x] P6-GATE — Phase review (commit def955b)
Review revision (docs/reviews/PHASE_06_BRIEF.md): T02's promise is kept by `gui/mapping_prompt.py`.
Choosing a `.blend` (new-project wizard, Project details) while the mapping was never reviewed
opens Project → Blender collections… once the window is free; exports with the default names
still run, and a missing collection is `BLENDER_COLLECTION_MISSING` naming where to choose one.
Opening a project does not ask (a project made by `ctstudio new --blend` is asked by that Issue).
