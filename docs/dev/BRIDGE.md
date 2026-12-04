# Blender bridge files

Phase 6 runs headless Blender once per build to export everything the build needs
(ARCHITECTURE §12). CT Studio and the script running inside Blender talk only through three
JSON files in one output folder (the project's `.ctstudio/exports/`):

| File | Written by | Read by |
|---|---|---|
| `job.json` | CT Studio (`core/bridge/job.py`) | `run_job.py` inside Blender |
| `export_manifest.json` | `run_job.py`, when every export succeeded | CT Studio (`core/bridge/result.py`) |
| `error.json` | `run_job.py`, when the run stopped | CT Studio (`core/bridge/result.py`) |

A run writes exactly one of the last two, and writing a job first deletes both result files
of the previous run, so a crash that writes neither is never mistaken for an old success.
Stdout is never parsed: it is kept only for the log.

## Common rules

- UTF-8 JSON, one object per file, written atomically. NaN, infinity and numbers too large
  for a float (`1e999`, a 400-digit whole number) are refused both when writing and when
  reading.
- Every file starts with `"schema"` (`ctstudio-bridge-job`, `ctstudio-bridge-manifest`,
  `ctstudio-bridge-error`) and `"version"` (format number, currently **1**). A reader refuses
  another schema and any version it does not know, newer ones included, instead of guessing.
  A new optional field does not need a new version; removing or changing a field does.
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
| `exports` | list, at least one | the exports, in order |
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
| `exports` | list | one entry per finished export, in job order |
| `exports[].kind`, `exports[].file` | as in the job | |
| `exports[].objects`, `exports[].triangles` | whole numbers ≥ 0 | from the add-on's result; for `obj` (an operator with no result dictionary), counted by `run_job.py` |
| `exports[].seconds` | number ≥ 0 | that export alone |
| `exports[].skipped_objects` | list of text | objects the exporter left out |
| `exports[].textures` | list of plain file names | texture files written next to a `.dae` |
| `exports[].extent` | three numbers or null | size of the exported objects' bounding box per axis, in game units (`kclExportScale` applied; KCL only). The add-on can give a value that is not finite (no bounding box, or a zero or negative scale); `run_job.py` writes null |
| `exports[].method` | text or null | how the file was written: `builtin` or `fbx_converter` (Collada and minimap) |
| `exports[].warnings` | list of text | the add-on's warning reports for that export |

The fields mirror the add-on's result dictionaries (`_normalise_export_result`), so
`run_job.py` copies them rather than reading Blender's report text. Not in format 1:
materials, object names and skip reasons (ARCHITECTURE §12 lists them; the add-on does not
return them). They can be added later as optional lists without a new format version.

## `error.json`

| Field | Type | Meaning |
|---|---|---|
| `stage` | `job`, `addon`, `blend`, `export` or `preview` | where the run stopped: reading the job, registering the add-on, opening the `.blend`, one export, writing the preview |
| `kind` | export kind or null | which export failed; given exactly when `stage` is `export` |
| `message` | text | one plain sentence |
| `details` | text, optional | traceback or tool output, for "Copy details" |
| `reports` | list of text | the add-on's own error reports |

Translating a failure into Issues for the user is P6-T04.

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
   versions go into the manifest.
4. `export`, per export in order: option names the add-on does not have are refused; the
   export must return a result with `ok` exactly true and must have written its file. Counts
   must be whole numbers ≥ 0, `textures` and `skipped_objects` lists of text, and texture
   names plain file names; an `extent` that is not three finite numbers becomes null;
   reports at level `WARNING` become the export's warnings, `ERROR…` reports go into
   `error.json`'s `reports` when the result is not ok. The add-on's own reason, or an
   exception's text, becomes one sentence: its first line, or for a Blender traceback the
   exception's line. An add-on reason of several lines is kept whole in `details`; for an
   exception, `details` holds its traceback. An exception from the add-on is a failure of
   that export; its reports so far are not kept.
5. `preview`, when the job asks: the preview mesh is gathered and written (next section).
   Anything raised, or inconsistent data, stops the run here with no preview file.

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

Exit code 0 with the manifest; 3 with `error.json`; 2 when the script was not given exactly
one path to a file named `job.json` (nothing written). Any other exit (Blender could
not open the `.blend`, the script crashed before writing) leaves neither file, which
is why writing a job deletes both first.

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
