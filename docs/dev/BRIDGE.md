# Blender bridge files

Phase 6 runs headless Blender once per build to export everything the build needs
(ARCHITECTURE §12). CT Studio and the script running inside Blender talk only through JSON
files in one output folder (the project's `.ctstudio/exports/`; an inspection uses its own,
see "Inspection"):

| File | Written by | Read by |
|---|---|---|
| `job.json` | CT Studio (`core/bridge/job.py`) | `run_job.py` inside Blender |
| `export_manifest.json` | `run_job.py`, when every export succeeded | CT Studio (`core/bridge/result.py`) |
| `error.json` | `run_job.py`, when the run stopped | CT Studio (`core/bridge/result.py`) |
| `inspection.json` | `run_job.py`, for an inspection job (instead of the manifest) | CT Studio (`core/bridge/inspection.py`) |

A run writes exactly one result file (manifest or inspection, or the error file), and writing
a job first deletes every result file of the previous run, so a crash that writes none is
never mistaken for an old success.
Stdout is never parsed: it is kept only for the log.

## Common rules

- UTF-8 JSON, one object per file, written atomically. NaN, infinity and numbers too large
  for a float (`1e999`, a 400-digit whole number) are refused both when writing and when
  reading.
- Every file starts with `"schema"` (`ctstudio-bridge-job`, `ctstudio-bridge-manifest`,
  `ctstudio-bridge-error`, `ctstudio-bridge-inspection`) and `"version"` (format number, currently **1**). A reader refuses
  another schema and any version it does not know, newer ones included, instead of guessing.
  A new optional field does not need a new version; removing or changing a field does.
  `job.json` is the exception: its writer and `run_job.py` always ship together, so all its
  fields are required (`preview` and `inspect` were added that way).
- Lists may be left out (they read as empty); so may `null` fields marked optional below.
- A damaged file raises `BridgeFileError` naming the file and the first bad field, for
  example `'exports[1].triangles' must be a whole number of 0 or more`.
- File names (exports, textures, the preview) are plain names inside the output folder: no
  folder, drive, control or wildcard characters (`<>"|?*`), not starting with a dot
  (Wiimm's tools skip dot-names) or a space, not ending in a dot or a space (Windows drops a
  trailing one), not a Windows device name (`CON`, `NUL`, `COM1`, `CONIN$`, …); an export's
  name ends in its kind's extension.

## `job.json`

| Field | Type | Meaning |
|---|---|---|
| `blend` | text | absolute path of the `.blend` (Blender opens it from the command line) |
| `out_dir` | text | absolute path of the output folder |
| `addon_dir` | text | absolute path of the pinned add-on (`vendor/blender-mkw-utilities`) |
| `addon_commit` | text, not blank | its commit, copied into the manifest (the add-on's own version number does not change between commits) |
| `preview` | true/false | also write the preview mesh (see "Preview mesh" below) |
| `inspect` | true/false | an inspection job: write `inspection.json` and export nothing (see "Inspection" below); `exports` must then be empty and `preview` false |
| `exports` | list, at least one (none for an inspection job) | the exports, in order |
| `exports[].kind` | `kcl`, `dae`, `obj` or `minimap` | add-on exporter: `export_kcl`, `export_collada`, `export_scene.objkcl`, `export_minimap_brres` |
| `exports[].file` | text | output file name: `.kcl`, `.dae`, `.obj`, `.brres` (any letter case); unique ignoring case |
| `exports[].collection` | text or null | export only this Blender collection's mesh objects; null exports the whole scene |
| `exports[].options` | object | the add-on's own option names and values (true/false, number, text), for example `{"kclExportUnBeanCorner": "LOWER"}` |

The bridge sets the output path and what is exported, so `filepath` and the add-on's
selection and collection switches (`kclExportSelection`, `daeExportSelection`,
`daeExportCollection`, `exportSelection`, `exportCollection`, `use_selection`) are refused in
`options`. `run_job.py` makes a collection export by selecting that collection's mesh
objects and turning on the exporter's selection switch (the KCL exporter has no collection
switch). Other names are not checked by CT Studio: the script inside Blender compares them
with the pinned add-on's option dataclasses (`KclExportOptions`, `ColladaExportOptions`,
`MinimapExportOptions`) or, for `obj`, the properties of the `export_scene.objkcl` operator,
and refuses unknown ones, so the list cannot go stale. Tuple options (`kclEncodeScale`,
`kclEncodeShift`, `kclEncodeRotate`, `kclEncodeTranslate`, `kclSetKCL_MAX`,
`kclSetKCL_MIN`) are not supported in format 1.

`JobError` is raised before anything is written when CT Studio builds a job the bridge would
refuse.

## `export_manifest.json`

| Field | Type | Meaning |
|---|---|---|
| `blender_version` | text | for example `5.2.2` |
| `addon_version` | text | from the add-on's `bl_info` |
| `addon_commit` | text | copied from the job |
| `preview` | plain file name or null | the preview mesh, `preview_mesh.npz` or `preview_mesh.bin`, when the job asked for it |
| `seconds` | number ≥ 0 | the whole run inside Blender |
| `warnings` | list of text | warnings not tied to one export |
| `images` | list of absolute paths | the image files the `.blend` uses from disk (packed images left out), resolved the way Blender does (`//` is the `.blend`'s folder), sorted, each once; a path Blender cannot make absolute is left out. The build step re-exports when one of them changes (see "The build step") |
| `exports` | list | one entry per finished export, in job order |
| `exports[].kind`, `exports[].file` | as in the job | |
| `exports[].objects`, `exports[].triangles` | whole numbers ≥ 0 | from the add-on's result; for `obj` (an operator with no result dictionary), counted by `run_job.py` |
| `exports[].seconds` | number ≥ 0 | that export alone |
| `exports[].skipped_objects` | list of text | objects the exporter left out |
| `exports[].textures` | list of plain file names | texture files written next to a `.dae` |
| `exports[].extent` | three numbers or null | size of the exported objects' bounding box per axis, in game units (`kclExportScale` applied; KCL only). The add-on can give a value that is not finite (no bounding box, or a zero or negative scale); `run_job.py` writes null |
| `exports[].method` | text or null | how the file was written: `builtin` or `fbx_converter` (Collada and minimap) |
| `exports[].warnings` | list of text | the add-on's warning reports for that export |
| `exports[].texture_sha256` | object: texture file name → SHA-256 (64 lowercase hex) | each texture file of `textures` as this export left it, read by `run_job.py` right after the export (a texture the add-on listed but did not write has none; missing means none). A later export writing the same name with other bytes is told apart by it (see "The build step") |
| `exports[].checks` | object, optional (P6-T04b; missing means nothing found, so older manifests still read) | what the bridge measured in the exported part of the scene (`blender_bridge/scene_checks.py`, `core/bridge/scene_checks.py`); each list optional, empty for other kinds |
| `exports[].checks.unflagged` | list of text | KCL: meshes of the export's collection it left out for lacking a KCL flag (the add-on's own `skipped_objects` within the collection; without a collection none) |
| `exports[].checks.far` | list of `{object, axis, reach}` | KCL: exported objects reaching beyond ±131071 game units from the centre on a Blender axis (`x`/`y`/`z`), one entry per axis. The evaluated bounding box (modifiers applied) picks candidates; their evaluated vertices × `matrix_world` give `reach` (in game units with `kclExportScale` applied), so a turned object whose box reaches far but whose vertices do not, and a mesh without vertices, are not listed. Not reflected (known gap, P13-T04): wkclt's encode transforms (`kclEncode*`), instanced geometry (VERTS/FACES) and objects outside the view layer |
| `exports[].checks.no_material` | list of text | Collada: meshes with a face on an empty or out-of-range material slot (the add-on writes its `_MISSING_MATERIAL` placeholder for those); meshes without faces are not listed |
| `exports[].checks.images_missing` / `images_unsaved` / `images_packed` | lists of text | Collada: image names of the materials the exported faces use (slot indices of the evaluated mesh's polygons; unused slots do not count), found with the add-on's `material_image`, that are a file not found on disk / generated in Blender and never saved / packed into the `.blend` while a file of the same name is on disk (`filepath_from_user()`, the stale-copy risk); UDIM and sequence images are not checked for files |

The fields mirror the add-on's result dictionaries (`_normalise_export_result`), so
`run_job.py` copies them rather than reading Blender's report text. Not in format 1:
materials, object names and skip reasons (ARCHITECTURE §12 lists them; the add-on does not
return them). They can be added later as optional lists without a new format version.

## `error.json`

| Field | Type | Meaning |
|---|---|---|
| `stage` | `job`, `addon`, `blend`, `export`, `preview` or `inspect` | where the run stopped: reading the job, registering the add-on, opening the `.blend`, one export, writing the preview, inspecting the `.blend` |
| `kind` | export kind or null | which export failed; given exactly when `stage` is `export` |
| `message` | text | one plain sentence |
| `details` | text, optional | traceback or tool output, for "Copy details" |
| `reports` | list of text | the add-on's own error reports |
| `file` | plain file name or null, optional | the failed export's file; only with `stage` `export`, and with that kind's extension |
| `blender_version` | text or null, optional | Blender's version (`bpy.app.version_string`, for example `5.2.2 LTS`), on every failure after it was read (from the `addon` stage on), so CT Studio can tell an unsupported Blender (see "Problems as Issues") |

`file` and `blender_version` were added in P6-T04a as optional fields (format 1 still): an
older `error.json` without them reads as before. What CT Studio tells the user about a
failure is in "Problems as Issues".

## Inside Blender (`blender_bridge/`)

`blender -b <blend> --factory-startup --python-exit-code 113 --python run_job.py --
<out_dir>/job.json`, through
core's Blender adapter, which puts the Wiimm and ABMatt folders first on `PATH` (factory
startup ignores the add-on's own tool settings). `run_job.py` puts CT Studio's source folder
first on `sys.path` and writes no `__pycache__`. `runner.py` holds the logic and imports no
`bpy`; `blender_scene.py` is the Blender side. The runner stops at the first problem and
writes `error.json`; it never writes a partial manifest.

1. `job`: the job file is read with the T01a reader; its `out_dir` must be the folder the job
   file is in.
2. `blend`: the `.blend` Blender opened must be the job's `blend`.
3. `addon`: Blender's version is read and the add-on is registered from `addon_dir`; both
   versions go into the manifest. From here on `error.json` carries Blender's version.
4. `export`, per export in order: option names the add-on does not have are refused; the
   export must return a result with `ok` exactly true and must have written its file. Counts
   must be whole numbers ≥ 0, `textures` and `skipped_objects` lists of text, and texture
   names plain file names (a failure names the export's `file`); an `extent` that is not three finite numbers becomes null;
   reports at level `WARNING` become the export's warnings, `ERROR…` reports go into
   `error.json`'s `reports` when the result is not ok. The add-on's own reason, or an
   exception's text, becomes one sentence: its first line, or for a Blender traceback the
   exception's line. An add-on reason of several lines is kept whole in `details`; for an
   exception, `details` holds its traceback. An exception from the add-on is a failure of
   that export; its reports so far are not kept.
   Then the image files the `.blend` uses are listed for the manifest's `images`; anything
   raised stops the run at `blend` ("The image files of the .blend could not be listed").
5. `preview`, when the job asks: the preview mesh is gathered and written (next section).
   Anything raised, or inconsistent data, stops the run here with no preview file.

An inspection job runs steps 1–3, then `inspect` instead of 4 and 5: the scene is read and
`inspection.json` written (see "Inspection"); anything raised, or counts that do not add up,
stop the run at `inspect`.

The Blender side (`blender_scene.py`):

- The add-on is imported straight from `addon_dir` under the module name
  `ctstudio_mkw_utilities` (the folder's own name has hyphens) and registered; its version
  is `bl_info["version"]`.
- `kcl`, `dae` and `minimap` call the add-on's `export_kcl`, `export_collada` and
  `export_minimap_brres` with its options classes; their field names are the allowed
  options. `obj` runs `bpy.ops.export_scene.objkcl` (its properties are the allowed options).
  The bridge sets `filepath` and the selection-only option itself, so neither is allowed.
  `objkcl` returns only FINISHED, so the bridge counts its objects and triangles itself
  (before modifiers, a polygon of n corners as n - 2 triangles); it also writes a `.mtl`
  beside the `.obj`.
- A `collection` selects that collection's meshes that are visible in the view layer, its
  child collections included (hidden meshes, meshes with selection disabled and excluded
  collections are left out), and
  turns on the export's selection-only option; an unknown name, or one with no visible
  meshes, fails the export. Without a collection the add-on's own choice applies (KCL: every
  mesh object in the `.blend`, only those with a KCL flag in their name unless
  `kclExportFlagOnly` is false, hidden or outside the scene included; the others: every mesh
  in the scene). The KCL export's `skipped_objects` and
  its "no KCL flag" warning list every other mesh in the `.blend`, including those simply
  outside the collection (the add-on's wording).
- A `.blend` saved in Edit Mode is switched to Object Mode before each export.
- Blender's report levels (a set) become one report per level.
- `images`: every `bpy.data.images` entry read from a file (`source` `FILE`, not packed, with
  a path), as `image.filepath_from_user()` gives it (falling back to `bpy.path.abspath`
  with the image's library when that is not absolute), with `bpy.path.native_pathsep`
  and `os.path.normpath` applied. Measured on Windows (5.2.2): `filepath_from_user`
  resolves `//` against the `.blend`, gives backslashes and drops `.\`, while
  `bpy.path.abspath` only joins text (`...\textures/road.png`). The fixture `.blend`,
  made on Windows, stores `//textures\road.png`; `native_pathsep` turns those backslashes
  into `/` on Linux in case `filepath_from_user` keeps them there (not measured on Linux;
  the integration test `test_windows_style_image_paths_are_listed_as_the_real_files`
  checks it on Linux CI).

Exit code 0 with the manifest (or `inspection.json`); 3 with `error.json`; 2 when the script
was not given exactly one path to a file named `job.json` (nothing written). Both codes are
`core/bridge/files.py`'s `BRIDGE_FAILED` and `USAGE`, which the runner and `run.py` share, as
they share `job.KIND_LABELS`, the export names in the bridge's sentences ("The KCL export
failed: …"). Any other exit
(Blender could not open the `.blend`, the script crashed before writing) leaves no result
file, which is why writing a job deletes every result file first.

## Preview mesh

What CT Studio's 3D preview (Phase 9) draws for the course model, so it never parses Collada.
`blender_scene.py` gathers it with the add-on's own Collada code (`export_dae._gather` and its
texture naming), so it is the same geometry as the course model: the job's first `dae`
export's collection and `daeExportScale` (default 100), or with no `dae` export, every mesh
in the scene at scale 100, objects taken in the Collada export's own order
(`dae_source_objects`) so materials are numbered as in the `.dae`. Modifiers are applied and polygons triangulated; coordinates are
game units with Y up, as in the `.dae`.

Every triangle has its own three corners (no shared vertices), each with a normal and a UV
(Blender's UV, V upward; (0, 0) for a mesh without UVs). Materials are numbered in order of
first use; each names its texture file as the Collada export copies it ("" for none). A
writing job deletes any earlier `preview_mesh.*` result first.

**`preview_mesh.npz`** (numpy, which Blender ships; members stored, not compressed), arrays,
all little-endian:

| Array | dtype, shape | Meaning |
|---|---|---|
| `version` | uint32, (1,) | format, currently **1** |
| `positions` | float32, (3T, 3) | corner positions, three per triangle |
| `normals` | float32, (3T, 3) | corner normals |
| `uvs` | float32, (3T, 2) | corner UVs |
| `material_ids` | uint16, (T,) | each triangle's material |
| `materials` | text, (M,) | material names |
| `textures` | text, (M,) | each material's texture file name, or "" |

**`preview_mesh.bin`** when Blender's Python has no numpy, all little-endian: `CTPM`, u32
version, u32 T, u32 M; float32 positions (9T), normals (9T), UVs (6T); u16 material ids (T),
zero-padded to a multiple of 4 bytes (the padding must be zero); u32 N, then N bytes of UTF-8
JSON `[[name, texture], ...]` with M entries, and nothing after it.

`core/bridge/preview.py` `read_preview(path)` reads either into a `PreviewMesh` of numpy
arrays (shapes as in the table). It reads only the seven `.npy` members, each header checked
before its data (numpy's own `np.load` would set aside whatever shape a header claims, and
hands back a member not named `.npy` as bytes), never unpickles, and refuses a missing,
damaged, compressed, big-endian or inconsistent file, or another format version, with
`BridgeFileError` naming the problem, for example `'uvs' must have 588 rows of 2 for 196
triangles`.

The preview is the add-on's built-in Collada writer's geometry. The pinned add-on ships no
`bin/FbxConverter.exe`, so `daeExportMethod` `AUTO` always uses that writer (the manifest's
`method` is `builtin`); a future add-on that ships the converter would write the `.dae` through
FBX, and the preview could then differ from it.

## Inspection

An inspection job reports what the `.blend` holds so CT Studio can suggest which collection is
the course, the collision, the skybox and the minimap (P6-T02). It runs no export and starts
no other tool. It uses its own output folder (`.ctstudio/inspect/`): writing a job clears
the folder's results, which would delete the last export's manifest and preview.
`inspection.json` (schema `ctstudio-bridge-inspection`):

| Field | Type | Meaning |
|---|---|---|
| `blender_version`, `addon_version`, `addon_commit`, `seconds` | as in the manifest | |
| `meshes` | whole number | mesh objects in the scene (in any collection, hidden or excluded too); a KCL export without a collection also takes meshes outside the scene (in another scene, or in no collection the scene links), which are not counted |
| `flagged` | whole number ≤ `meshes` | of those, how many have a KCL flag in their name |
| `collections` | list | every collection under the scene's own, depth first in outliner order (a parent before its children); one linked under two parents is listed once, under the first |
| `collections[].name` | text, unique | the collection's name |
| `collections[].parent` | text or null | its parent, listed before it; null directly under the scene |
| `collections[].meshes` | whole number | its mesh objects, child collections included (what a collection export starts from) |
| `collections[].visible` | ≤ `meshes` | of those, how many an export of the collection selects: in the view layer and selectable (not hidden, selection not disabled on the object or its collections, not only in an excluded collection) |
| `collections[].flagged` | ≤ `meshes` | of those, how many have a KCL flag |
| `collections[].unflagged` | list of text | the names of the others; exactly `meshes - flagged` of them |

"Has a KCL flag" is the add-on's own test, `checkFlagInName001(name, full=False, hex=…)` with
the KCL export's default for legacy flags (`kclHEXOther` false; a project that turns legacy
flags on sees other counts): the rule its "Only objects with KCL Flag" option applies. Names
with Blender's copy suffix (`road_F0000.001`) are tested without it. The reader refuses
counts that do not add up: more flagged or visible meshes than meshes, a collection with
more meshes or flagged meshes than the scene or than its parent, `unflagged` of the wrong
length.

`core/bridge/mapping.py` turns an inspection into the suggested collection per part (P6-T02b).
Names (`mapping_names.py`) are compared without letter case, separators, camel case or `.001`
(originals before copies): first an exact synonym (the user's own `collection_synonyms` setting
first), then a name containing one part's synonym only; `map`, `sky`, `col`, `model` and
`background` match only a whole name. Each collection serves one part, and a parent or child of
a chosen one only when nothing else fits at that step (exact names before contained ones).
Collision falls back to the collection with the most flagged meshes (fewest unflagged on a tie)
among those not named like any part. A collection an export could select nothing from is never
suggested. Its notes (`MAPPING_*`) say what an export would leave out or add: hidden meshes,
meshes without a KCL flag in the collision collection, flagged meshes outside it, a chosen
collection containing another (`MAPPING_OVERLAP`), a missing part. Recorded real inspections
for tests are in `tests/fakes/recordings/blender/5.2.2/inspection-*.json`.

`gui/mapping_service.py` (P6-T02c1, blocking, run from the dialog's worker) puts these
together for the open project: it reads the project file like Project details, inspects the
project's `.blend` with the configured Blender into `.ctstudio/inspect/`, suggests a mapping
with the user's `collection_synonyms`, and saves the chosen collections into
`[blender.collections]` through `persist_snapshot` (empty name: none). The bundled add-on is
`core/bridge/addon.py`: `addon_dir()` (the `vendor/blender-mkw-utilities` submodule in a
checkout) and `ADDON_COMMIT`, the submodule pin copied into every job (a unit test checks it);
`require_addon(folder)` refuses a folder without the add-on with one sentence for both the
review and the export step ("The Blender add-on that comes with CT Studio is missing.").

The review dialog (`gui/views/mapping_dialog.py`, P6-T02c2; Project → Blender collections…)
runs both on its joined worker, one at a time. It preselects the saved mapping, else the
suggestion, and shows `mapping.review(scene, chosen)` for the current choice: the same notes
as `suggest` about each chosen collection and their overlaps, plus `MAPPING_GONE` (a saved
name the `.blend` no longer has), `MAPPING_EMPTY` (a collection without meshes) and a note per
part without a collection. Cancel or closing while Blender inspects cancels the run's
`CancelToken`; the dialog closes after the worker has joined. When the inspection fails, a
"Copy details" button (`views/copy_details.py`) copies the problem with Blender's output and,
when Blender ran, the path of `.ctstudio/inspect/blender.log` (`inspection_log(root)`).

Until the mapping is reviewed (saved once in this dialog), exports use the default collection
names and are not refused. After the user chooses a `.blend` (the new-project wizard, or
Project details saving another one) and the project needs a review (`mapping_prompt.
needs_review`: writable, a `.blend`, a part made in Blender, never reviewed), the window opens
this dialog by itself as soon as it may (`gui/mapping_prompt.py`: after the project's first
status check; dropped when another project or `.blend` is shown). Opening a project does not:
a project made with `ctstudio new --blend` is asked only when the export names a missing
collection (`BLENDER_COLLECTION_MISSING`, below).

## Launching a job from core (`core/bridge/run.py`)

`run_job(job, executable=, tool_dirs=, timeout=600, cancel=, log_path=, on_line=)` writes
`job.json`, runs `run_job.py` on the job's `.blend` through `core/tools/blender.py`, and reads
the result:

| Run | Result |
|---|---|
| exit 0, readable manifest | the `ExportManifest` |
| exit 0, manifest missing or damaged | `BridgeRunError` (`failure` None, `exit_code` 0) |
| exit 3, readable `error.json` | `BridgeRunError` with `failure` = the `BridgeFailure`; its message is the failure's own sentence, its hint depends on the stage, `details` holds its traceback and the add-on's reports |
| exit 3, `error.json` missing or damaged | `BridgeRunError` (`failure` None, `exit_code` 3) |
| any other exit | the adapter's `BlenderError` (could not open the `.blend`, crash, script not given a job) |

`ToolNotFound`, `ToolTimedOut` and `Cancelled` pass through from the adapter, and a job that
cannot run raises `JobError` before Blender starts (`ProjectError` when the previous run's
result file cannot be removed). `tool_dirs` None means
`bridge_tool_dirs()`: the folders where Wiimm's tools (`wszst`) and ABMatt are found, as doctor
finds them (a CT Studio setting is not read here; the caller passes its folders). A tool that
is not found, or not started directly, is left out, and the add-on then names the export
that needed it.

`run_inspection(job, executable=, timeout=120, cancel=, log_path=)` runs an inspection job the
same way (no tool folders) and returns the `Inspection`; a missing or damaged
`inspection.json` after exit 0 is a `BridgeRunError` (`failure` None, `exit_code` 0), and every
other outcome is as in the table. A job without `inspect` is refused with `ValueError` before
anything is written.

## The build step (`core/build/blender_export.py`, P6-T03)

`blender_export_step(root, manifest, addon=None)` gives one build step, `blender_export`, for
every part made in Blender, or None when there is none. `export_requests(manifest)` lists
the exports, in dashboard order, with the collections from `[blender.collections]`:

| Part (mode `auto`) | Export | File in `.ctstudio/exports/` |
|---|---|---|
| course model | `dae`, collection `course` | `course.dae` |
| collision | `kcl`, collection `kcl`, `kclExportUnBeanCorner` = `[components.kcl] unbean` in capitals | `course.kcl` |
| skybox (only with a `skybox` collection) | `dae`, collection `skybox` | `vrcorn_model.dae` |
| minimap with `source = "blender"` (only with a `minimap` collection) | `minimap`, collection `minimap` | `map_model.brres` |

An empty `course` or `kcl` collection name means "not chosen" (as everywhere in the
manifest): the request is planned with collection null and the run fails with
`EXPORT_NO_COLLECTION` ("The course model is made in Blender but has no collection
chosen.", hint: choose it in Project → Blender collections… (Review mapping… on the Blender
source card), or set the part to manual mode) instead of exporting the whole scene.

The preview mesh is asked for when the course model is exported. **A step that uses a
part's export must declare every file of `export_files(root, part)` as inputs**: the main
file (`export_file(root, part)`) plus the textures the last export's manifest lists for it
(`exports[].textures`, written beside a `.dae` that names them). A repainted texture
re-exports with the `.dae` byte for byte the same, so a step reading only the main file
would never see it. The graph makes the step wait for `blender_export`, and the cache
skips it while those files come out the same (the real Collada and KCL exports are byte
for byte the same for an unchanged scene;
`tests/integration/test_build_blender_export_blender.py`). Like the image list, a texture
the `.blend` starts using is listed only after the export that writes it, so the step
using it runs once more on the next build.

The course model and the skybox share `exports/`. When two exports write a texture file of
the same name with different bytes (`exports[].texture_sha256`), the later one replaced
the earlier, so the run fails with `EXPORT_TEXTURE_CLASH` ("course.dae and
vrcorn_model.dae both use a texture file named road.png, but the images differ ...";
hint: rename one of the two image files) before the new export is swapped in. One image
used by both is fine.

The step holds the `blender` resource (two Blender runs never overlap) and starts Blender plus
the tools the add-on starts: `wkclt` for a KCL export, `abmatt` for a minimap; their folders,
as found for the build (a CT Studio setting wins), go first on Blender's `PATH`. Its cache key
holds the `.blend`'s content, the `images` the last export's manifest listed (minus the `.blend`
itself, folders, and paths inside `exports/` or holding it: a
listed `//`, the project folder, would make the step read what it writes, which the
graph refuses as a cycle), the export requests and their options, the preview
switch, `BRIDGE_VERSION`, `ADDON_COMMIT` and the versions of Blender and those tools.
Consequences: saving the `.blend` again, even unchanged, exports again (its bytes differ);
the image list is known only after an export, so the build after the first export (or after
the `.blend` starts using another image) exports once more.

A run checks first: no `.blend` chosen (`EXPORT_NO_BLEND`), the `.blend` missing
(`EXPORT_BLEND_MISSING`), the bundled add-on missing (`EXPORT_NO_ADDON`), each a `StepFailed`
Issue with a next step, and Blender not found (`ToolNotFound`). It then runs the job into a
new folder `.ctstudio/.exports-*` (`core/build/folder_swap.py`; the `job.json` kept in
`exports/` still names it) and swaps it in for `exports/` only after Blender succeeded, so
a failed or cancelled run (the build's `CancelToken`) leaves the last good export whole.
Before that, when `exports/` is missing and a `.exports-*.old` exists (a crash between the
swap's two renames), the newest one is renamed back to `exports/`; then the other
leftover `.exports-*` folders are removed. Each rename is tried again on
`PermissionError` (a virus scanner or indexer holding a file), 5 tries 0.2 s apart; a swap
that still fails puts the old folder back (`EXPORT_WRITE_FAILED`). Blender's output goes to `.ctstudio/logs/blender_export.log`, and the
build log gets one line per export ("Exported course.kcl: 5 objects, 292 triangles."). A
failed Blender run fails the step with a `BLENDER_*` Issue and a finished one reports the
add-on's warnings (next section); a cancel or timeout passes through as itself.
`plan_build` uses the step only when asked for it alone (`only="blender_export"`: Export now
and export on save); it joins the full build with the parts that read its files (P7-T05
course model, P8-T02 collision, P8-T03/P7-T09 minimap and skybox), each giving the same step
through `from_manifest`.

Known gaps (P13-T04): files of linked libraries (`bpy.data.libraries`) and the frames of
UDIM or image-sequence textures are not in the cache key (only the path
`filepath_from_user` gives for the image's first frame), so changing only those does not
export again; build with `--force` (or change the `.blend`) after editing them.

## Problems as Issues (`core/bridge/issues.py`, P6-T04)

`failure_issues(error, parts=, source=, blend=, reviewed=)` turns a run that stopped (`BridgeRunError`,
or the adapter's `BlenderError` when Blender left no result file) into the step's main Issue
and the others reported with it; `run_issues(manifest, parts=, source=)` gives a finished
run's warnings. `parts` maps an export's file to its track part (the Issue's component, so
it shows on that part's card); anything else is about the whole step (`blender_export`). The
build step raises `StepFailed(main, also=others)` with the error's details (traceback, the
add-on's reports; the error's own sentence when it has none) and returns the warnings with
its result, which the cache keeps with it; a later failure of the step (textures clashing,
the exports folder not swapped in) still reports them. Hints in a build say "build again";
`run.py`'s own hints, also used by the mapping dialog's inspection, say "try again".

| Code | Severity | When (where the fact comes from) | Next step given |
|---|---|---|---|
| `BLENDER_TOOL_MISSING` | error | a KCL export failed with "[WinError 2] …" naming no file (Windows names none when it cannot start a program; a "[WinError 2] …: 'C:\…\course.kcl1733.obj'" about a missing temporary or input file is `BLENDER_EXPORT_FAILED`) or "[Errno 2] <text in the system's language>: '…/wkclt'" (Linux), or a minimap export with "ABMatt was not found" (`error.json` text; the add-on starts `wkclt`/`abmatt` by name) | the add-on looks for a program named `wkclt`/`abmatt` in the folder set on the Tools page; check it is there (`plan_build` already stops when the tool is not set at all) |
| `BLENDER_NO_MATERIAL` | error | the minimap export refused meshes without a material (the add-on's report "… Missing on: a, b", names shown; "..." after five) | give each a material |
| `BLENDER_COLLECTION_MISSING` | error | an export stopped on the runner's "the .blend has no collection named 'X'" or "the collection 'X' has no visible meshes" (`blender_scene._select`; recording `error-collection-missing.json`): "The collision export needs the collection 'Collision', which the .blend does not have." / "The collection 'X' of the course model has no mesh an export can use: …"; when the mapping was never reviewed (`reviewed=False`, from `[blender.collections] reviewed`) it adds "CT Studio used the default collection names because the mapping was never reviewed." | choose the right collection in Project → Blender collections… (Review mapping… on the Blender source card), then build again (`issues.CHOOSE_COLLECTIONS`, pinned against the window's texts by `tests/gui/test_mapping_prompt.py`) |
| `BLENDER_EXPORT_FAILED` | error | any other export failure, in the bridge's own sentence ("The KCL export failed: wkclt reported an error.") | fix what it names |
| `BLENDER_ADDON_FAILED` | error | `stage` `addon`: the add-on could not be loaded | complete the add-on folder; Blender 4.5 or newer |
| `BLENDER_RUN_FAILED` | error | everything else: the `.blend` would not open (the adapter's exit 1 "could not open"; the Issue names the `.blend`), the adapter refusing the `.blend` before starting Blender (no exit code: "course.blend1 is not a .blend file", "… not found"; the adapter's sentence is kept and the Issue names the `.blend`), a crash, a missing or damaged result file, a `job`/`blend`/`preview` stage | choose the `.blend` in Project details; open it in Blender or use its `.blend1`; build again |
| `BLENDER_VERSION_UNSUPPORTED` | error when the run stopped, warning when it finished | Blender older than 4.5 or 6.0 and newer (`error.json` or the manifest's `blender_version`). On a stopped run it is the main error with the failure reported with it, except when the failure has a cause no version explains (`BLENDER_TOOL_MISSING`, `BLENDER_NO_MATERIAL`, `BLENDER_COLLECTION_MISSING`): then that stays the main error and the version comes with it | install Blender 5.2 LTS |
| `BLENDER_ADDON_WARNING` | warning | each non-blank `WARNING` report of a finished export (`exports[].warnings`) and each run warning, except the KCL export's "N object(s) skipped - no KCL flag in name", which counts every mesh outside the exported collection too (`BLENDER_KCL_UNFLAGGED` names the collection's own) | check what it names if the result looks wrong |

Recorded real outputs for the tests are in `tests/fakes/recordings/blender/5.2.2/`
(`error-*.json`, `manifest-*.json`, `blender-error-*.json`), made by
`scripts/record_bridge_failures.py` from the broken fixtures of
`scripts/fixtures/make_broken_blends.py` (built by `make_fixtures.py`); each case checks the
outcome it expects (stage, or the exact scene checks) before writing.

### Scene checks (`core/bridge/scene_issues.py`, P6-T04b)

A finished run's `exports[].checks` become Issues about that export's part, after its add-on
warnings. Only a missing image is an error: it fails the step (`StepFailed` with the first
error, the rest with it) before the new exports are swapped in, in every build profile, as
the next step could not build from it. Everything else warns: test builds stop only on
crashes, and none of these crash the game. Warnings come with the step's result. Five names
are listed, the rest counted. The step's `impl_version` is 2, so results cached before the
checks run again.

The checks never fail a good export: when measuring them raises inside Blender, the
traceback goes to the Blender log and the export's `checks.unchecked` holds the exception's
sentence (`runner.guarded_checks`), which becomes the warning `BLENDER_CHECK_FAILED`.

| Code | Severity | When | Why this severity | Next step given (in Blender) |
|---|---|---|---|---|
| `BLENDER_KCL_UNFLAGGED` | warning | `checks.unflagged` | the collision still exports; the mesh may be meant to be left out | add a KCL flag to the name (like `_F0000`), or move it out of the collision collection |
| `BLENDER_TOO_BIG` | warning | `checks.far`, naming object, reach (rounded up) and Blender axis | items may misbehave past ±131071 (MKW_DOMAIN §4), but the game does not crash, and boundary planes often reach that far | move the objects closer to the centre, or scale the track down |
| `BLENDER_NO_MATERIAL` | warning (the minimap's refusal stays an error, P6-T04a) | `checks.no_material` (Collada) | those faces export plain and untextured | select those faces in Edit Mode and assign a material with an image texture |
| `BLENDER_IMAGE_MISSING` | error | `checks.images_missing` | the Collada file still references it (`<init_from>grass.png</init_from>`) though the add-on copies no texture, so building the course model (ABMatt) fails on the missing texture | Find Missing Files, or Image > Replace; save the `.blend` |
| `BLENDER_IMAGE_UNSAVED` | warning | `checks.images_unsaved` | the export gets Blender's plain generated image (measured: `painted.png` written); paint is lost on reopening. Edited-but-unsaved file images are not checked (in a headless run they are practically never dirty) | Image > Save As next to the `.blend` |
| `BLENDER_IMAGE_PACKED` | warning | `checks.images_packed` (only while a file of the same name is on disk) | it exports, but the add-on copies that file from disk, not the packed image, and it may be older | File > External Data > Unpack Resources, write to the current folder |
| `BLENDER_CHECK_FAILED` | warning | `checks.unchecked` | the export itself finished; only the checks are missing | nothing in Blender; report it with the Blender log if it repeats |

## Blender versions on CI (P6-T06)

The pinned builds are in `scripts/tool_catalogue.py`: `REQUIRED_BLENDER` (5.2.2 LTS) and
`COMPAT_BLENDER` (4.5.14 LTS, the oldest Blender `issues.py` accepts, `OLDEST_BLENDER`; a unit
test keeps the two in step, so a change of the supported range is made in `issues.py` and the
catalogue only). Both come from download.blender.org with the publisher's SHA-256, for Linux
and Windows, cached in `.tools/_downloads`. The integration tests run the Blender named by
`CTSTUDIO_BLENDER_TOOL` (a catalogue name; unset: `blender`) through `tool_paths.BLENDER`, and
compare `blender_version` with `tool_paths.BLENDER_SERIES` (`?` for a name that is no catalogue
tool, so no version matches by accident).

- Integration (`integration.yml`, both OSes): 5.2 LTS. `scripts/ci_blender.py check` runs
  before the tests and turns a missing or wrong Blender, a missing add-on or missing fixtures
  into a red step that names it, instead of skipped Blender tests.
- Blender compatibility (`blender-compat.yml`, weekly, both OSes): the six
  `tests/integration/test_*_blender.py` files with 4.5 LTS, on fixtures generated by that
  Blender; no skip allowed. Measured locally on Windows with 4.5.14: 30 passed
  before P6-GATE added `test_a_collection_the_blend_lacks_says_where_to_choose_one` (2 cases),
  so 32 are expected.
- Linux recordings (`record-linux.yml`, job `bridge`): `record_bridge_failures.py` with Linux
  Blender 5.2.2; the artifact `linux-bridge-recordings` holds the files and their difference
  to the committed Windows-made ones (`bridge-linux.diff`) for a person to compare (named
  `linux-bridge-recordings-incomplete` when the recording stopped early). The recorder writes
  to `blender/<REQUIRED_BLENDER.version>/` and stops at once when `CTSTUDIO_BLENDER_TOOL`
  chooses another Blender.
- The Linux wording of a tool Blender cannot start (`[Errno 2] ...: '.../wkclt'`) is asserted
  on the step's details by
  `test_bridge_issues_blender.py::test_wiimms_tools_left_out_of_blenders_path_are_named`,
  which Integration runs on Ubuntu (Windows: `[WinError 2]`).
