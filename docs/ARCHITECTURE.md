# Architecture

When code and this document disagree, fix one of them in the same commit.

## 1. Stack
| Concern | Choice | ADR |
|---|---|---|
| Language | Python 3.12 | 001 |
| GUI | PySide6 (Qt 6.11+), Qt Widgets (not QML) | 001 |
| Env/deps | `uv` + committed `uv.lock` | 010 |
| Lint/format/types | ruff, pyright (strict on `core`) | 010 |
| Tests | pytest, pytest-qt, pytest-timeout, pytest-cov, hypothesis (P13) | 010 |
| Architecture enforcement | import-linter | 002 |
| Code health | vulture, radon/xenon, pylint `duplicate-code` only | 010 |
| Numerics / images | numpy, Pillow | 001 |
| Project file | TOML (`tomllib` read, `tomli-w` write) | 014 |
| File watching | watchfiles | 011 |
| 3D preview | moderngl inside `QOpenGLWidget` (confirmed by spike S6) | 008 |
| BRRES backend | pluggable; `rszst` imports, ABMatt post-processes (spike S3) | 004 |
| Packaging | PyInstaller one-folder (evaluate Nuitka in P13) | 013 |

## 2. Layers and import rules
```
            ┌──────────── gui (PySide6) ────────────┐
            │  views, widgets, viewport, Qt models  │
            └───────────────┬───────────────────────┘
┌──── cli (argparse) ────┐  │
└───────────┬────────────┘  │
            ▼               ▼
┌───────────────────── core (no Qt) ─────────────────────┐
│ project · components · build · pipelines · tools ·     │
│ formats · textures · validation · fsutil · errors      │
└────────────────────────────────────────────────────────┘
blender_bridge/  → runs INSIDE Blender; stdlib, bpy, core.bridge's file modules; JSON files
```
Contracts (import-linter): `core` ↛ `gui`,`cli`,`PySide6`; `blender_bridge` ↛
`gui`,`cli`,`PySide6` and every `core` package but `bridge`, `errors` and `fsutil` (also
indirectly); `cli` ↛ `gui`; application ↛ `spikes`.
The contract includes external packages. An AST test also forbids `spikes` imports in
scripts/tests and any `blender_bridge` import beyond stdlib, `bpy` and `ctstudio.core.bridge`;
a subprocess test checks that importing the runner loads nothing else.
Every GUI feature must be reachable through core APIs, and most through the CLI (`ctstudio build`,
`status`, `doctor`, `open`, `new`, `setup`). This is what lets the agent test without a screen.

## 3. Source tree
Planned packages not written yet are marked.
```
src/ctstudio/
  __main__.py            # `ctstudio` with no args → GUI; with subcommand → CLI
  core/
    errors.py  logging.py  platform.py  fsutil.py
    project/     manifest.py manifest_io.py toml_table.py migrations.py project.py lock.py
                 watch.py slots.py slots.json settings.py (user-level)
                 editor_preferences.py custom_tool_preferences.py wine_preferences.py
    components/  registry.py state.py status.py assign.py edited.py
                 capture.py capture_diff.py capture_report.py   # Keep & capture (P7-T07a/b)
                 forget.py                     # forget kept material edits (P7-T07c1)
    build/       node.py graph.py cache.py runner.py events.py part_state.py build_log.py
                 stage.py assemble.py objects.py validate.py project_build.py event_json.py
                 backups.py object_files.py blender_export.py folder_swap.py
                 course_model_step.py   # stage:course_model in auto mode, backend (P7-T05b1)
                 model_summary.py       # the course model card's counts and notes (P7-T05c)
                 hooks.py hook_trust.py # project hook scripts, which ones are allowed (P7-T06c)
    tools/       spec.py registry.py discovery.py availability.py versions.py doctor.py
                 process.py process_errors.py process_tree.py staging.py commands.py
                 wiimm.py wiimm_kcl.py wiimm_convert.py wiimm_objects.py wiimm_autoadd.py
                 rszst_install.py rszst_setup.py rszst_wine.py wine.py abmatt.py
                 abmatt_edit.py blender.py riistudio.py editors.py custom_editors.py
                 saved_editors.py folders.py             # planned: dolphin.py (Phase 11)
                 abmatt_commands.py import_args.py   # ABMatt command file, import arguments
                 wiimm_brres.py wszst_extra.py wszst_options.py   # wszst/wimgt BRRES, options
    bridge/      files.py job.py result.py inspection.py scene_checks.py   # read in Blender too
                 run.py addon.py issues.py scene_issues.py mapping.py mapping_names.py
                 preview.py                    # Blender bridge (§12, docs/dev/BRIDGE.md)
    formats/     magic.py brres.py   # brres: models/textures for inspect; planned: kcl.py kmp.py
    validation/  issues.py wszst_check.py report.py issue_parts.py   # planned: kmp_rules.py
    pipelines/   brres_backend.py   # BrresBackend interface + choose_backend (ADR-004)
                 backends.py        # which backend a build uses, and its tools (P7-T05b1)
                 rszst_backend.py abmatt_backend.py   # the two backends (P7-T01)
                 texture_formats.py material_settings.py   # how each applies the choices
                 course_pictures.py # the export copy the course model import reads (P7-T05a1)
                 course_textures.py # which course textures are re-encoded, notes (P7-T05a2)
                 course_model.py    # the course model run: import → stage, notes (P7-T05a3)
    textures/    analyze.py recommend.py   # picture analysis, TEX0 format advice (P7-T02)
                 rows.py thumbs.py         # Textures window rows + overrides, thumbnails (P7-T03a)
    materials/   rules.py dae_map.py overrides.py  # effective material settings, DAE material map (P7-T04a), override edits (P7-T04d1)
    (planned: more pipelines/ auto-mode stages)
  cli/           __init__.py (COMMANDS)  new.py status.py open_file.py doctor.py setup.py build.py
                 capture.py forget.py   # Keep & capture and forget, project closed (P7-T07)
  gui/           app.py main_window.py window_dialogs.py settings_window.py services.py
                 crash.py watchdog.py gc_policy.py joined_worker.py offscreen_font.py
                 recent_projects.py appearance.py
                 status_service.py watcher_bridge.py build_controller.py launch_controller.py
                 dashboard_{assign,builds,editors,outside,reconcile}.py   # dashboard controllers
                 build_log_model.py build_settings.py advanced.py editor_settings.py
                 editor_launch.py blender_launch.py folder_reveal.py project_details.py
                 component_modes.py assign_text.py launch_text.py
                 mapping_service.py mapping_text.py mapping_prompt.py project_menu.py
                 export_on_save.py source_text.py textures_service.py textures_model.py
                 materials_service.py materials_model.py material_filters.py
                 hook_question.py   # the "allow these scripts?" question (P7-T06c2)
    views/       welcome_page.py new_project.py new_project_pages.py project_details.py
                 dashboard.py dashboard_page.py dashboard_follow.py dashboard_watch.py
                 header_buttons.py component_card.py card_files.py card_text.py
                 component_mode.py outside_edit_banner.py issues_panel.py path_label.py
                 plain.py wrap_text.py copy_details.py crash_dialog.py editor_choices.py
                 build_controls.py build_log.py build_jobs.py build_page.py
                 tools_page.py machine_choice.py editors_page.py editors_parts.py
                 custom_tool_dialog.py advanced_page.py appearance_section.py
                 wine_prefix_section.py mapping_dialog.py source_card.py card_focus.py
                 textures_dialog.py materials_dialog.py material_editors.py
                 model_details.py   # the course model card's details (P7-T05c)
    (planned: viewport/ for the 3D preview, Phase 9)
  blender_bridge/ runner.py blender_scene.py run_job.py preview_mesh.py scene_checks.py
                 # inside Blender: stdlib, bpy and core/bridge's file modules (§2, BRIDGE.md)
vendor/blender-mkw-utilities/   # git submodule (pinned commit)
tests/  unit/ integration/ gui/ benchmarks/ realdata/ fakes/   (fixtures/ is generated locally)
scripts/ check.py bootstrap_tools.py fixtures/make_fixture_blend.py
spikes/  (Phase 0 throwaway, never imported)
docs/
```

## 4. Core concepts
- **Project** — a folder + `ctstudio.toml`. Loaded into an immutable `Manifest` snapshot; edits
  produce a new snapshot and are written atomically. Unknown TOML keys are preserved.
- **Component** — a track part (course_model, kcl, minimap, skybox, kmp, posteffect, objects,
  track_info). `core/components/registry.py` describes each once: `COMPONENTS` (dashboard
  order) and `COMPONENT_BY_ID`. A `ComponentSpec` has id, name, one plain sentence, an
  mkwiiki.org page, modes (the manifest's tuples; the first is the default), stage outputs
  (`posteffect/` is a folder; objects and track info have none), `required` (all but
  objects), tool ids per mode, and its `ctstudio.toml` table (`objects`: none, `track_info`:
  `[project]`). Modes are `auto`, `manual` and `template`. The skybox's `template` mode copies
  an original track's skybox (`template_track`, PROJECT_BRIEF §5). Auto mode is built for the
  course model and, from its own collection, the skybox (P7-T09: the course model's step for
  part `skybox`, model `vrcorn`, its own `[components.skybox]` overrides, the course model's
  backend; no collection chosen stops the plan); Phases 7-8 build the others.
- **FileKind** — `core/formats/magic.py` `identify(path)` recognises SZS (Yaz0), U8, BRRES,
  KMP, KCL, the four post-effect files with a magic, PNG, DAE, OBJ and .blend (plain, gzip or
  Zstandard) from contents only; byte layouts in MKW_DOMAIN §11. Size fields must match, so
  cut-off files are not recognised. An unreadable path raises `ProjectError`.
- **ComponentStatus** — `Missing | Stale | Ready | Warning | Error | Manual | EditedExternally`
  plus reasons. Computed from manifest + filesystem fingerprints + `.ctstudio/state.json`.
  `core/components/status.py` `evaluate(project, tools, state=None)` returns every part's
  `ComponentStatus(state, reasons)` in dashboard order:
  - Made parts: no record, or an output gone → Missing. An output changed, or a file added to
    an output folder → EditedExternally (checked before Stale; never treated as needing a
    rebuild). Settings or an input changed or gone → Stale; the settings key is the part's
    table without `file`, plus the `.blend` and Blender collections when Blender makes it.
    Missing/Stale that cannot be made now (tool not found, no `.blend`) → Error, listing
    every blocker.
  - Manual parts: none chosen or not found → Missing; wrong type (`formats.magic` against the
    registry's `kind`) or an empty/non-folder post-effects folder → Error; else Manual.
  - Objects: Warning when auto-add is off or Wiimm is missing. Track info: Warning with no
    author.
  `core/components/state.py` owns `state.json`: `{format: 1, components: {id: {settings,
  outputs, inputs}}}`, each file `{size, mtime_ns, digest}`. Outputs are keyed inside
  `.ctstudio/stage/`; inputs are project-relative or absolute. Missing or damaged → empty
  (logged). An unchanged size+mtime is not hashed; a touched file is hashed once.
- **Node** — a build step with declared inputs (files, params, tool versions), outputs, and an
  `impl_version`. Pure w.r.t. declared inputs so it can be cached.
- **BuildGraph / Runner** — topologically ordered nodes, bounded parallel execution, cancellation,
  structured events.
- **ToolSpec / ToolLocation / Adapter** — static description of an external tool; where it was found
  and how to launch it (direct, wine, flatpak-spawn); a typed Python facade that builds argument
  lists and parses output.
- **Issue** — `{severity, component, code, message, hint, source, file?, wiki?}`. All validators
  produce Issues; the GUI shows one list.
- **Event** — dataclass messages in `core/build/events.py` (`BuildStarted`, `NodeStarted`,
  `LogLine`, `CommandRun`, `NodeSkipped`, `NodeFinished`, `NodeFailed`, `BuildFinished`)
  delivered through a plain callback. GUI adapts them to Qt signals; CLI prints them or JSONL.

## 5. Project folder on disk
```
MyTrack/
  ctstudio.toml
  files/            # user-supplied manual files (course.kmp, vrcorn_model.brres, …)
    objects/        # the user's own object files, copied into the stage by stage:objects
  overrides/        # material/texture overrides, captured edits, ABMatt command files, hooks
  build/            # outputs: <slot>.szs, <slot>_d.szs, release/
  .ctstudio/        # app-managed; safe to delete (rebuilt)
    exports/        # Blender exports (DAE, OBJ, PNG, preview_mesh.npz, export_manifest.json)
    thumbs/         # texture thumbnails, named by picture content hash (P7-T03a)
    stage/          # U8 directory tree → `wszst create` input
    state.json      # last generated output hashes, input fingerprints
    cache.json      # node cache keys
    issues.json  logs/  backups/  lock
```
The `.blend` may live anywhere; the manifest stores its path (relative when inside the project).

`core/project/project.py`:
- `Project.create(dir, name, blend=None, slot="beginner_course", force=False)` makes
  `files/ overrides/ build/ .ctstudio/`, the default manifest and a `.gitignore` (`.ctstudio/`,
  `build/`; an existing one is left alone). It refuses a non-empty folder unless `force`, and
  always refuses a folder that already has a `ctstudio.toml`. A blend inside the project is
  stored relative with `/`, else absolute.
- `Project.open(dir)` loads the manifest and takes the lock; `close()` (or `with`) releases
  it. `read_only` is true without the lock or when `read_only_reason` is set (§10, reconcile
  recovery); `save` is then refused.

`core/project/lock.py` — `.ctstudio/lock` is JSON `{pid, host, token, since}` created with
`O_EXCL`. A lock is stale when it is on this host and the pid is gone (Windows
`OpenProcess`/`GetExitCodeProcess`, POSIX `kill(pid, 0)`), or when it is damaged and older than
30 s. A lock from another host is always respected. A takeover runs under a second `O_EXCL`
file `lock.takeover` and re-checks before deleting, so two openers that see the same stale
lock cannot both win. Release removes the file only while it holds our token.

## 6. Manifest sketch (`ctstudio.toml`)
```toml
schema_version = 1

[project]
name = "Sponk Speedway"
author = "Le-Sponk"
version = "1.0"
slot = "beginner_course"
blend = "source/track.blend"

[build]
test_compression = "fast"        # mapped to verified wszst flags in the adapter
release_compression = "best"
make_d_variant = true
auto_add = true
extra_wszst_args = []

[blender.collections]           # mapping; auto-detected on project creation, user-reviewable
course = "Course"
kcl = "KCL"
skybox = "Skybox"
minimap = ""                     # empty → derive from KCL

[components.course_model]
mode = "auto"                    # auto | manual
backend = "default"              # resolves to the ADR-004 choice
extra_import_args = []
post_import_commands = ""        # optional ABMatt command file under overrides/

[components.course_model.textures."road.png"]    # only stored when overriding a recommendation
format = "CMPR"
mipmaps = 4

[components.course_model.materials."fence"]
transparency = "cutout"          # auto | opaque | cutout | translucent
cull = "none"                    # front (default) | back | none

[components.kcl]
mode = "auto"
unbean = "lower"                 # passed through to the Blender add-on exporter

[components.minimap]
mode = "auto"
source = "kcl"                   # kcl | blender | file
include_kcl_types = ["road", "slippery_road", "boost_panel", "boost_ramp", "jump_pad"]  # names from flag table

[components.kmp]
mode = "manual"
file = "files/course.kmp"
editor = "lorenzi"

[components.skybox]
mode = "manual"
file = "files/vrcorn_model.brres"

[components.posteffect]
mode = "template"
template_track = "beginner_course"

[hooks]                           # optional power-user scripts, run with documented env vars
post_stage = ""
post_build = ""
```

**Manifest code.** `core/project/manifest.py` holds frozen dataclasses (edit with
`dataclasses.replace`). `manifest_io.py` `load`/`save`: `tomllib` reads, `tomli-w` writes, the
write is atomic, `load` never writes. `toml_table.py` gives errors that name the full key
path. `migrations.py` holds `(from_version, fn)` steps (only v1 exists). `slots.py` lists the
42 original tracks and arenas from the generated `slots.json` (file name, Wiimm's English
name and abbreviation, race/arena, cup, position); `find()` accepts any of the three names, and
`slot` and `template_track` must be one of the file names.

Differences from the sketch:
- Every component may also have `file`, the user's file in `manual` mode;
  `components/assign.py` writes it (§7).
- An optional value is left out of the file, never written as `""`.
- Texture and material override tables hold only what is overridden.
- `[components.kmp]` `mode` is `manual` only; `[components.posteffect]` `mode` is
  `template | manual`.
- Keys this version does not know stay in each table's `extra`, are written back, and are
  logged once each.
- Comments are lost on save (tomli-w); `docs/user/PROJECT_FILE.md` says so.
- `[hooks]` scripts run in full builds once the user allowed them (`hook:post_stage` before
  `assemble`, `hook:post_build` after `validate`; P7-T06c1, trust in the user's
  `hook_trust.json`). `extra_import_args` go to the
  course model's import, checked for the build's tool first (P7-T06b2). The ABMatt
  command file (`post_import_commands`, else `overrides/course_model.abmatt`) runs after the
  material settings (P7-T06b1).
  `[build] extra_wszst_args` go to `wszst create` after `core/tools/wszst_extra.py` checked
  them (P7-T06a); Settings → Advanced shows them read-only with any problem.

**Machine settings.** Machine-specific settings live in `settings.json` under
`platformdirs.user_config_dir("ctstudio")`, never in the project. `core/project/settings.py`
`UserSettings` holds `{format: 1, tools: {tool id: path}, ...other keys}`. The file is the
user's: a damaged or newer file raises `SettingsError` and is never overwritten by a load; a
recognised bad value refuses both load and save, before any write or backup; unknown keys
survive a save, also inside records; every save keeps a backup (`replace_with_backup`).
`with_*` methods return a new value. Keys (absent = the default given):
- `tools` — tool paths set in CT Studio (Settings → Tools); they win over discovery (§9).
- `auto_add_library` — folder built by `wszst autoadd` from the user's disc (§7, Objects).
- `recent_projects` — absolute folder paths, newest 10 (Welcome page).
- `build_jobs` — build steps at once, whole number 1-64 (`MAX_BUILD_JOBS`); absent =
  automatic, the runner's `min(4, CPUs)`. `build_jobs()` / `with_build_jobs(n or None)`.
  Settings → Build → This computer.
- `colour_scheme` — `"light"` or `"dark"`; absent = follow the system. `colour_scheme()` /
  `with_colour_scheme(name or None)`. Settings → Appearance (§10, Shell).
- `show_tool_commands` — true/false; absent = shown. The build controller reads it fresh per
  build; when off, `CommandRun` events are kept from the GUI, while the disk build log still
  writes them. Settings → Advanced → This computer.
- `build_logs_kept` — whole number 1-1000; absent = 20. GUI builds and `ctstudio build` read it
  fresh; the runner prunes the project's build logs after the build. A damaged file keeps 20.
- `developer_mode` — true/false; absent = off. `gui/watchdog.dev_watchdog` reads it once at
  start and runs the stall watchdog when it is on or `CTSTUDIO_DEV=1`. A damaged file counts as
  off (logged). The app log then says "Developer mode: the stall watchdog is on".
- `collection_synonyms` — `{part: [names]}` (`kcl`, `course`, `skybox`, `minimap`), the
  user's own Blender collection names, tried before `core/bridge/mapping_names.DEFAULT_SYNONYMS`
  when suggesting the collection mapping (P6-T02b); `collection_synonyms()`. No page yet.
- `editor_preferences` — `{file kind: built-in tool id}` (`editor_preferences.py`, a pure
  catalogue that never discovers or launches). `editor_order(kind)` returns an immutable
  ordered tuple; `with_editor(kind, id)`, with `id=None` resetting a known kind.
- `custom_tools` — `{id: {name, exe, args_template, ...}}` (`custom_tool_preferences.py`).
  `custom_tools()` returns `CustomTool` copies; `with_custom_tool(id, tool or None)`. Ids are
  exact lowercase slugs. Name and argv text are UTF-8 encodable and NUL-free. Argv uses only the
  literal `{file}`, `{dir}`, `{project}` placeholders, keeping escaped braces and token
  boundaries; `{file:}`-style empty format specs equal the plain ones; non-empty specs,
  conversions and indexed/attribute fields are refused. A saved executable is metadata, not
  proof of installation; reading settings checks or launches nothing.
- `wine_prefixes` — `{editor id: {prefix: text, ...}}` (`wine_preferences.py`).
  `wine_prefixes()` returns Paths; `with_wine_prefix(id, path or None)`. Ids are exact
  lowercase slugs for built-in, custom or future editors. Prefix text is non-blank, NUL-free
  and UTF-8 encodable; a relative or missing prefix is allowed (the Wine adapter checks it at
  launch, §9).
- Planned: the game files folder (Phase 11).

## 7. Build graph
```
.blend ──► [blender_export] ──► DAE+PNG ──► [course_model] ──┐
                   │         ──► KCL ─────► [kcl_stage] ──────┼──► [minimap] ─┐
                   │         ──► skybox DAE ► [skybox] ───────┤               │
files/course.kmp ─────────────────────────► [kmp_stage] ─────┤               │
template/manual ──────────────────────────► [posteffect] ────┤               │
                                                              ▼               ▼
                                                        [assemble: wszst create (+auto-add)]
                                                                      │
                                                              [validate: wszst check + own rules]
```
Built today: a stage step per manual part, assemble and validate. The Blender export step
exists (below) but joins builds with the auto stages that read its files (Phases 7-8).

- **Nodes** (`build/node.py`): a `Node` declares `inputs` (absolute paths; a folder means every
  file in it), `outputs` (at least one, inside the project), `params` (plain JSON, copied and
  read-only), `tools` (registry ids), `resources`, `impl_version` (>= 1) and, for a step that
  makes a track part, `component` (one step per part). Two nodes are equal when all but `run`
  is. A badly made node raises `ValueError` naming it.
- **Edges** (`build/graph.py`): `BuildGraph` draws no edges by hand. A step waits for every
  step whose output equals, contains or sits inside one of its inputs (paths compared after
  `resolve()`). The same step given twice is kept once (one Blender export shared by several
  parts). Two different steps with one id, or two steps writing overlapping paths, are
  refused. Each step comes after those it waits for and otherwise keeps the given order, so a
  project always builds the same way. A loop raises `BuildGraphError` naming one loop
  (`stage:kmp → assemble → stage:kmp`). `subgraph(ids)` is "rebuild just this": the ids plus
  everything they need, with did-you-mean for a typo. `from_manifest(root, manifest,
  make_part, finish)` asks `make_part(spec, mode)` for the steps of every part with outputs, in
  dashboard order; `None` (mode not buildable yet) becomes a plain error naming other modes.
- **Cache key** = blake2b over: canonical JSON of node params, each input's path and
  fingerprint (content hash; fast path skips hashing when `(size, mtime_ns)` matches the
  cached record), tool versions, `impl_version`. A new slot with identical bytes is a miss.
  Unchanged key + outputs present with recorded hashes ⇒ skip.
- **Cache** (`build/cache.py`, ADR-006, thread-safe): `.ctstudio/cache.json` `{format: 1,
  nodes: {id: {key, inputs, outputs, issues}}}`, files keyed like state.json; missing or damaged
  → empty (logged). `check(node, tool_versions)` → `Lookup(node_id, key, fresh, inputs, issues,
  edited)`. The key takes only the node's own tools (a version, or `None` when unknown), a
  folder input as `[path, {name: digest}]` and a missing one as `[path, null]`. Fresh = same
  key and exactly the recorded output files, unchanged; a hit records new mtimes. Skipped steps
  re-report their stored issues (`NodeSkipped.issues`, log "found before").
  `edited` lists outputs changed by hand since CT Studio wrote them, even on a forced rebuild;
  the runner first backs them up to `.ctstudio/backups/<UTC time>/<project-relative path>`
  (`build/backups.py`), and a failed copy stops the step. `store` (an unwritten declared output
  → `BuildError`, step forgotten), `invalidate(id)` (key only), `clear()`, `save()` (atomic,
  only when changed). Paths are resolved once per cache: `Path.resolve` is slow on Windows.
- **Runner** (`build/runner.py`): `run_build(graph, cache, request, on_event, *, cancel, jobs,
  keep_logs)` → `BuildSummary(outcome, ran, skipped, failed, cancelled, not_run, issues,
  duration, log)`.
  - The calling thread schedules and delivers events one at a time; steps run in a
    `ThreadPoolExecutor` of `jobs` threads (default `min(4, CPUs)`), closed before return. A
    step starts when every step it needs ran or was skipped and none of its `resources` is
    held; a waiting step does not hold up later ready ones. Fresh → `NodeSkipped`. Outputs are
    stored after each run; the cache is saved at the end, also on error.
  - First failure or a cancel: nothing new starts, running steps finish (`ctx.cancel` is the
    build's `CancelToken`). `Cancelled` counts as cancelled only when the user cancelled. A
    non-CT Studio exception from a step is logged and shown as `BuildError`.
  - If the event receiver raises, the exception propagates (TD-012): nothing new starts and no
    more callbacks run, but submitted workers finish and their results are drained after the
    pool joins, before cache and part state are saved; other results and independent saves
    are still attempted. Secondary failures during that cleanup are logged; the original
    exception wins. No success event is made up.
- **Part state** (`build/part_state.py`): after a part's step runs (or is skipped while
  state.json has no record of the part), the build records the part in `state.json`: settings
  key, outputs (folders expanded) and the user's files it was made from (inputs of the step
  and every step it needs, minus files some step writes: the `.blend`, not the export). Saved
  once at the end, merged over the newest file. Failed or cancelled steps record nothing, so
  status stays Missing/Stale.
- **Manual stage** (`build/stage.py`): `manual_parts(root, manifest)` gives `from_manifest` a
  step `stage:<part>` per manual part. It checks the file with the dashboard's own type check
  (`components.status.type_problem`), then copies it under its game name into
  `.ctstudio/stage/` (`course.kcl`; post-effects as a whole folder, swapped in so removed files
  go). A file is copied to a temporary name and replaced; a folder is copied beside the old
  one, which is put back if the swap fails. No file chosen, not found, wrong type, inside
  `.ctstudio/`, or a failed copy each fail the step with one `Issue` (`STAGE_*` code, hint,
  file, wiki), raised as `node.StepFailed` and carried in `NodeFailed.issues` and
  `BuildSummary.issues`. Hard links are not used.
- **Assigning a supplied file** (`components/assign.py`): `assign_file(project, part, source,
  *, reference=False)` → `Assigned(manifest, file, backup, manifest_backup)`; blocking, and the
  caller publishes the manifest. Before anything changes it refuses (`ProjectError` + hint): a
  read-only project; ctstudio.toml no longer matching the open project; a part without its own
  manual mode; a missing or unreadable source; a source inside or containing `.ctstudio/`, or
  overlapping the target; the wrong type (`status.type_problem`). By default the file or
  post-effects folder is copied to `files/<game name>`; `reference=True` records the source
  (project-relative with `/` when inside) and copies nothing. An identical copy (byte- and
  entry-compared) is left alone. Otherwise the copy is staged beside the target and checked
  again; a different existing copy is backed up (`backups.save_copies` →
  `.ctstudio/backups/<UTC time>/files/…`) and set aside; the copy moves in; ctstudio.toml is
  saved with `replace_with_backup(..., expected=raw)`. If that save fails, the previous copy
  is put back; one that cannot be put back is kept and named, never deleted.
- **Assemble** (`build/assemble.py`): `assemble_step(root, manifest, profile, library=None)`
  reads the whole `.ctstudio/stage/` (so it waits for every stage step) and writes
  `build/<slot>.szs`, plus the identical `build/<slot>_d.szs` when `make_d_variant`.
  `wszst create` uses the profile's compression into a temporary folder in `build/`; `wszst
  list` must show every staged file except dot-names (wszst skips them); only then are the
  outputs replaced, so a failure keeps the last good SZS. Nothing staged, a file missing from
  the archive, or a locked SZS → `StepFailed` Issue (`ASSEMBLE_*`).
- **Objects** (`build/objects.py`): with auto-add on and `auto_add_library` set, the library is
  checked with `wszst autoadd -vv` every assemble and passed as `--auto-add` only when usable;
  the library folder is a step input. `wkmpt` lists the objects the staged KMP places and
  Wiimm's files for each. One error (`OBJECTS_FILES_MISSING`) per object whose files are in
  neither the stage nor the usable library (the game crashes loading such a track, HC1); a
  warning per unknown id and for an unusable library. They are also written to
  `.ctstudio/object_issues.json` (an assemble output, a validate input) for the report.
- **Own object files** (`build/object_files.py`): `stage:objects` copies every file in
  `files/objects/` (sub-folders kept, dot-names skipped) into the stage and records what it
  placed in `stage/.objects.json`, so a file the user removes leaves the stage too. A part's
  own file there (`course.kcl`, `posteffect/...`) fails the step (`OBJECTS_PART_FILE`).
- **Validate** (`build/validate.py`): `validate_step(root, manifest, profile, strict=None)`
  reads `build/<slot>.szs` and writes `.ctstudio/issues.json` (`format`, `track`, `issues`;
  project files stored relative). One error (`VALIDATE_PART_MISSING`, with the part's wiki
  link) per required part whose `sha1_*` is empty in `wszst analyze --json`, then `wszst
  check`'s findings without its duplicate "Missing file" lines for those parts. The
  assemble step's object findings join the file (not the step's own result: the build already
  listed them), replacing check's "Missing file" lines for the object files they name. Every
  build fails on objects whose files the track lacks (the game would crash;
  `VALIDATE_OBJECTS_MISSING`). Strict (release by default, or the caller's choice) fails on any
  error with `VALIDATE_STRICT`, reporting every finding (`StepFailed(issue, also=...)`).
- **Issue report** (`validation/report.py`, `validation/issue_parts.py`; runs no tool):
  `load_report(root)` reads `issues.json` (None before the first check; damaged, unreadable,
  absurdly nested, non-UTF-8 text or a NUL in a path → `ProjectError`). `part_of(issue, root)`
  names the card: the part id; a model a check section names (`vrcorn_model`,
  `course_d_model`); one of the part's files or folder, judged only inside the project; or,
  for a whole-SZS finding only, the part its measured wording names (`issue_parts.py`). The
  rest goes under "Whole track", last. Parts follow dashboard order; within one, errors,
  warnings, hints, notes. `counts_text` ("1 error, 5 warnings and 2 notes") and `report_text`
  ("Copy report" Markdown, per part with help page, hint and file as a code span); text is
  escaped and folded to one line so it cannot add headings or lists.
- **Build a project** (`build/project_build.py`, shared by CLI and GUI): `plan_build(root,
  manifest, profile, only=, configured=, library=)` gives the steps (stage steps,
  `stage:objects`, then assemble and validate; `only=PART` = that part's steps, no packing)
  and finds every tool they use as doctor does (a path set in CT Studio wins; then PATH, usual
  folders, a checkout's `.tools/`; only programs started directly). A missing tool raises
  `ToolNotFound` before anything runs. Cache versions come from the version cache/probe (None
  when unknown). `build_project(plan, on_event, cancel=, force=, jobs=, keep_logs=)`; `force`
  forgets the plan's steps only. `check_buildable` refuses a read-only project.
- **`ctstudio build`** (`cli/build.py`): takes the project lock, reads tool paths, the auto-add
  library, `build_jobs` and `build_logs_kept` from user settings, and runs `build_project` on a
  thread named `ctstudio-build` while the main thread waits in short joins, so Ctrl+C sets the
  cancel token (even before the thread starts). Text output holds each step's log lines until
  it ends. `--json-events` prints `event_json.event_to_json` lines; the schema is the JSON
  block in `docs/dev/CLI.md` (tests check it with `tests/unit/json_schema_check.py`). Exit
  0/1/2/3.
- **Build log** (`build/build_log.py`): `.ctstudio/logs/build-<UTC time>.log`, one UTC-stamped
  plain line per event and one `command:` line per tool run, flushed as it goes. Afterwards only
  the newest `build-*.log` are kept: 20 (`KEEP`) or the caller's `keep_logs`. A log that
  cannot be written is reported in the app log, never fails the build; `BuildSummary.log` is
  then `None`.
- **Outputs** are written to a temp path then atomically replaced.
- **One Blender launch** exports everything the build needs (Blender start-up costs seconds).
  `build/blender_export.py` (P6-T03; docs/dev/BRIDGE.md "The build step"):
  `blender_export_step(root, manifest)` is the one `blender_export` step (resource `blender`)
  for every part in auto mode made from the `.blend`, writing into `.ctstudio/exports/`
  through a new folder swapped in after Blender succeeded. Its key holds the `.blend`, the
  image files the last export's manifest listed, the export requests and options, the bridge
  format, `ADDON_COMMIT` and the Blender/wkclt/ABMatt versions. A step that uses a part's
  export must declare all of `export_files(root, part)` (the file plus the textures the
  last export wrote beside it) and is skipped while those come out the same.
- **Parallelism**: default `min(4, os.cpu_count())`; nodes that call Blender or write the same
  stage file are serialised via resource tags.
- **Profiles**: *test* (fast compression, skip optional optimisation) vs *release* (best
  compression, strict validation). Both write the `_d` copy when `make_d_variant` is on.

## 8. External edits (reconciliation)
```
generated file hash == state.json hash ? → normal
                 else → status EditedExternally → user chooses:
   1 Keep & capture  → capture material state into overrides/captured/<component>/  → reapplied after every regenerate
   2 Lock as manual  → copy file to files/, component.mode = manual
   3 Discard         → backup to .ctstudio/backups/<timestamp>/, regenerate
```
The capture/reapply mechanism is **`rszst dump-presets` → `import-brres --preset-path`**,
chosen by **spike S4** (ADR-012; ABMatt copy/paste rejected because its autofix deletes
orphaned textures and cannot be disabled). Presets match on **material name**, and an
unmatched preset is skipped silently, so the regenerate step must diff captured preset
names against the regenerated material list and warn the user about orphans — no tool
reports this. Before any overwrite of a file whose hash differs from what the app last
wrote, a timestamped backup is made — no exceptions.

Choices 2 and 3 are core functions in `core/components/edited.py`; the GUI offers them on
the card's banner (§10). Choice 1 is `core/components/capture.py` (P7-T07a; Keep & capture in
Project → Course materials…, P7-T07c2, which the course model card's banner opens with Keep
material edits…, P7-T08), for the course model only:
- Each run of the course model step keeps a copy of the model it made in
  `.ctstudio/built/course_model.brres`. `capture_edit(project, rszst, *, materials=())`
  refuses unless that copy is the model the last build recorded (state.json digest), so
  the comparison is with what was really edited.
- It compares the two through rszst `brres-to-json` (`capture_diff.changed_materials`,
  material by material by name, animations counted for the material they move), dumps
  the edited model's presets and keeps those of the changed materials in
  `overrides/captured/course_model/`, with `captured.json` (each material's changed
  fields) and `CAPTURED.txt` (the same in words). Replaced files are backed up beside them.
- A material whose only change is its lighting colours (`chanData`) is left out unless
  named: ABMatt rewrites them in every material on save (TOOLS.md). Materials only in the
  edit are named: no build can apply edits to them.
- The edited model is left in place; the next build backs it up and replaces it.
  Refusals use `edited.checked_edit` (as Lock and Discard), and also an ABMatt-only
  project (it cannot reapply presets).
- `forget.forget_captured(project, materials)` (P7-T07b, `ctstudio forget`) moves each named
  preset aside as a backup (`<name>.rspreset.<time>.<id>.bak`, which no build reads) and
  makes the record list exactly the presets still kept, so material rules apply to those
  materials again from the next build. Every name is checked first (a name with no kept
  edits refuses, changing nothing); a failure partway says what was forgotten. The build's
  `material_kept` note names the user's settings it skipped and the forget command, and the
  `material_orphan` note names the command too; both name the window's Forget as well
  (P7-T07c1).
- `edited_files(project, part)` lists the outputs changed, or added to an output folder, since
  they were made (`status.output_changes`, the comparison the status uses). A gone output is
  not an edit.
- `lock_as_manual(project, part) → Assigned` (choice 2) type-checks the edited output, then
  copies it to `files/<game name>` and saves ctstudio.toml with `assign.copy_into_files`. An
  identical copy already there is kept; a different one is backed up first.
- `discard_edit(project, part) → Path` (choice 3) moves the edited output, in one rename, to
  `.ctstudio/backups/<UTC time>/.ctstudio/stage/<game name>` (`backups.new_backup_folder`). The
  part then reports Missing and the next build makes it again without a second backup.
  Nothing is deleted. If the move fails, only the empty folders discard made are removed.
- Both refuse with a `ProjectError`, changing nothing, unless the project is editable, the
  part is one CT Studio makes and is set to be made, ctstudio.toml is unchanged on disk
  (`assign.unchanged_manifest`) and `edited_files` is not empty. Every refusal or failure
  says what was not done ("…, so the Collision was not discarded."), including a failed save
  during Lock (`copy_into_files(…, not_done)`), an edited file another program still holds,
  and an unreadable state.json.
- Both block: the GUI runs them on a worker thread, never during a build.

## 9. Running external tools
- `core/tools/process.py` is the only place that spawns processes. Arguments are lists. Output is
  streamed line-by-line by reader threads (no pipe deadlocks), decoded UTF-8 with replacement,
  tails kept for error messages, full output to the build log.
  - `run()`: absolute argv only, inherited env plus additions, 50-line tails, optional
    appended UTF-8 log, typed `ToolNotFound`/`ToolFailed`/`ToolTimedOut`/`Cancelled`.
    Callbacks run on the caller's thread in arrival order. `launch_detached(watch=)` starts
    GUI programs and can watch for an early exit. `process_errors.py` turns an `OSError` at
    start into words a user can act on.
  - `run(..., sensitive=[...])` replaces each listed value with `<redacted>` (one pass, longest
    first) in every shown argv (command report, tool log, `ToolFailed`/`ToolTimedOut`) and in
    output lines (callback, log, tails). The tool gets the real argv. Executable path, working
    folder and environment are not covered.
  - Command reporting (`core/tools/commands.py`): after a successful start, `run` reports the
    shown argv to the reporter that `reporting()` installed on the same thread. The runner
    installs one around each step, making `CommandRun` events: redacted argv plus
    `command_text` (Microsoft C runtime quoting on Windows, not cmd.exe escaping; `shlex.join`
    elsewhere; round-trip tested through the real OS parser). Tool output and step log text
    never become commands; runs outside a step or on other threads report nothing.
- Cancellation/timeout kills the whole process tree (POSIX sessions + `killpg`; Windows
  kill-on-close job objects, assigned while the tool is suspended — ADR-024;
  `process_tree.py`). Helpers left behind after a clean exit are also stopped.
- Windows: `CREATE_NO_WINDOW` for CLI tools; GUI editors launched detached.
- Linux: Windows-only GUI tools (BrawlCrate, KMP Cloud) run via a configured Wine prefix; paths
  converted with `winepath`. `core/tools/wine.py`: the PE header decides the prefix
  architecture and a mismatch is refused before launch; the launch is watched for 3 s because
  Wine reports a wrong prefix or missing .NET by exiting at once. Sandboxed installs
  (Flatpak/Snap) follow the Blender add-on's lessons: desktop launches don't inherit shell
  PATH; sandboxed apps can't see host paths. In a sandbox, host `/usr`/`/opt` are not
  treated as reachable installs.
- Discovery order: explicit user setting → PATH → standard install locations → Flatpak
  (Blender only) → managed copies (`ctstudio setup`, e.g. rszst) → `.tools/` (developer
  fallback, only in a source checkout: `pyproject.toml` beside `src/`).
  Results cached with invalidation; "Re-check" always available.
  - `discovery.py` is filesystem-only: executable validation and launch metadata on both OS
    branches, Wiimm/Blender standard locations, exported Flatpak Blender (`path` = the
    `flatpak` executable, `app_id` = `org.blender.Blender`), opt-in `.tools/`. It never
    launches a tool or claims a version.
  - `versions.py` (ADR-023) runs only a spec's documented `version_args` + `version_regex`, up
    to 8 at once with a 10 s timeout each. Wine locations and GUI editors are never started
    for a version. Results persist in `<user config>/tool-versions.json`, keyed by tool id +
    resolved path + size + mtime (Flatpak: launcher + app id). Failures and timeouts are
    reported, never cached; `force=True` re-checks.
  - `availability.py` gives the ids of tools that are there (discovery only); status uses it.
- Adapters own all flag knowledge. Flags are verified and recorded in `docs/reference/TOOLS.md`.
  `staging.py` runs rszst/ABMatt on staged copies; a user file is replaced only after checks.
- **rszst setup** (`rszst_setup.py` pins and preflight, reads only; `rszst_install.py`
  downloads or builds through `process.run`) backs `ctstudio setup rszst`. Always
  user-initiated; RiiStudio is never bundled (ADR-004). Windows downloads the pinned official
  release (size and SHA-256 checked); Linux builds the pinned source or runs the Windows build
  through Wine (`rszst_wine.py`). Discovery reports these as the `managed` source.
- **GUI editor launches are launch-only (ADR-017).** `editors.open_in` takes exactly one filesystem
  path and starts one detached process; there is no "did it open" query, because S7/S8 showed no
  editor offers a trustworthy signal (liveness, title and stdout all fail on at least one tool).
  Wine prefix architecture is dictated by the executable: **win32 + dotnet48 + win10** for
  BrawlCrate and KMP Cloud, **win64** for RiiStudio and Lorenzi's Windows build.
- **Custom editors** (`custom_editors.py`): `open_custom(id, tool, document, *, project,
  wine_prefix=None, wine_executable=None)` freshly checks document, executable and project,
  expands argv with `CustomTool.argv` and calls `process.launch_detached` (cwd: the document's
  folder). Only a canonical Linux `.exe` takes the Wine branch, which needs both Wine values
  (no discovery or default); only referenced, unescaped path values go through
  `wine.windows_path`, then `wine.launch_argv`, and the checks run again afterwards.
  `wine.validate_runtime` needs a readable prefix registry; x86 may use win32 or win64, x64
  needs win64. Errors are typed and keep their cause. It returns `Launched` without built-in
  options; a custom id equal to a built-in id never borrows its contract.
- **Saved editor choices** (`saved_editors.py`): `EditorChoice` names a `builtin` or `custom`
  editor (separate namespaces). `open_saved` reloads machine settings on every request, passes
  the saved executable, configured Wine and per-editor prefix to `editors` or
  `custom_editors`, and returns that receipt unchanged. A missing custom choice or damaged
  settings is an error, never a fallback or a write.
- **Folders** (`folders.py`): `open_folder` sends an existing absolute folder to the desktop
  through the detached runner (Windows Explorer; Linux `xdg-open` with an early-error watch).
  The receipt proves dispatch, not that a window appeared.
- **Doctor** (`doctor.py`): the tool report, with each tool's `route`; no subprocess of its own.
  `ctstudio doctor` exits 1 only when a required tool (`wszst`) is not ready.
- **Dolphin (Phase 11, ADR-018).** `core/tools/dolphin.py` will drive it. Launch target is
  `<extracted game>/sys/main.dol`, never the folder; `dolphin-emu-nogui` is used whenever the app
  must observe an outcome, since `dolphin-emu --batch` blocks on a modal panic dialog; a boot is
  confirmed by the `Booting from disc:` log line, not an exit code.

## 10. GUI integration & threading
**Threading rules**
- The GUI thread only renders and reacts. Disk access beyond trivial reads, hashing, parsing,
  subprocesses and image analysis run in a worker. Results return via queued signals.
- Each background owner runs one job at a time on a named thread and delivers on the GUI
  thread only after joining it; a window never deletes or waits on a running thread. Shared
  helper `gui/joined_worker.py`: a failed thread start is delivered at once (the owner is never
  left busy); a per-start serial lets `shutdown` drop a late result and the worker restart.
  A dropped result that holds an opened `Project` is closed, so no lock is left (Welcome
  shutdown, a refused adopt).
  `QThreadPool` pages share its `guarded` job body; build and launch controllers its start
  checks.
- Relays are parentless `QObject`s, so a late emit cannot touch a deleted owner. Per-run
  generation numbers drop signals from runs that `shutdown` already waited for.
- Thread start: `threading.enumerate()` (read before `ident`) shows a thread still in native
  bootstrap. An interrupted pending start stays owned and shutdown returns False; shutdown
  rechecks ownership after idle callbacks, so a callback-started worker is never reported
  stopped or unlocked.
- Blocking services (`blender_launch`, `folder_reveal`, `editor_launch`, `component_modes`,
  `project_details`, `recent_projects`, `build_settings`, `editor_settings`, `advanced`,
  `appearance`) start no threads; their caller owns the project and worker lifetime.
- Workers never set `Project.manifest`: the owner publishes the returned snapshot on the GUI
  thread after the join, then rebinds and rechecks statuses.
- Eligibility comes from explicit app/project/path state, never a widget's effective enabled
  state (a disabled ancestor changes it).
- Garbage collection runs only on the GUI thread (`gui/gc_policy.py`, TD-017): automatic
  collection is off and a GUI-thread timer uses Python's thresholds, so a worker never frees
  GUI-thread Qt objects mid-connect. A worker dropping the last reference to one is not covered.
- Dev mode (`CTSTUDIO_DEV=1`, or Settings → Advanced → Developer mode from the next start)
  runs a watchdog that logs UI-thread stalls > 100 ms with a stack (a 25 ms UI-thread timer;
  `ctstudio-watchdog` logs `sys._current_frames` once per stall).
- `gui/crash.py`: exceptions nothing handled (`sys.excepthook`, `threading.excepthook`) are
  always logged and shown in one Copy details dialog at a time; CT Studio keeps running.
  Expected problems are `CTStudioError`s shown inline (`views/copy_details.py`).

**Thread owners**
| Thread | Owner | Runs |
|---|---|---|
| `ctstudio-build` | `BuildController` | settings read, `plan_build`, `build_project` |
| `ctstudio-status` | `StatusService` | settings, `available_tools`, `evaluate`, issues |
| `ctstudio-launch` | `LaunchController` | Blender, folders, assign, reconcile, editors |
| `ctstudio-welcome` | `WelcomePage` | recent-project checks, opens, history writes |
| `ctstudio-new-project` | `NewProjectWizard` | `Project.create` |
| `ctstudio-project-details` | project details dialog | details load/save |
| `ctstudio-component-mode` | `ComponentModeDialog` | mode load/save |
| `ctstudio-build-settings` | Settings → Build | project build settings |
| `ctstudio-watch(-outside)` | `ProjectWatcher` (§11) | file watching |
| `ctstudio-watchdog` | `StallWatchdog` | dev-mode stall reports |

Other settings pages use a `QThreadPool` or a `JoinedWorker`.

**Application services.** `gui/services.py` `AppServices` owns the current `Project`, the
`ToolsService`, `BuildController`, `StatusService`, `LaunchController` and `WatcherBridge`.
Views get what they need by injection, not globals.
- The current project is opened (so locked) by this app. Opening the same folder keeps it;
  opening another closes the first only once the new one opened. `adopt` takes the wizard's new
  project; when refused, the new project is closed so no lock is left. An already-current
  project is reused, not reopened read-only.
- Switching, adopting and closing are refused while a build runs, project details or a mode
  editor is open (`editing`), or a launch is busy. `shutdown` cancels, waits, then closes the
  project; if work did not stop in time it keeps the project (locked) and the window refuses
  to close.
- Statuses are requested when a project opens, after every build (finished or failed), and on
  a watched change to the current root unless a build runs (its own refresh follows).
- Every `start_*` refuses from memory only, with an actionable `ProjectError`, in this order:
  no project; `editing`; a build running; the launch owner busy; read-only (where it matters);
  statuses being checked. The worker checks the disk.
  - `start_build(release=, force=, only=)`: read-only refused.
  - `start_launch(None)` (Blender): read-only, then no `.blend`, refused after the status
    check. `start_launch(part)` (folder): read-only allowed; unknown part refused.
  - `start_assign(part, source, reference=)`: read-only and unknown parts refused.
  - `start_reconcile(part, action)`: read-only, parts CT Studio does not make, parts already
    manual, and actions other than `lock`/`discard` refused.
  - `start_prepare_editors(document)`: read-only allowed (it only reads).
  - `start_open_editor(prepared, choice)`: read-only refused.

**Build controller and status service**
- `BuildController` (`gui/build_controller.py`) runs one build at a time on `ctstudio-build`.
  Signals: `build_event`, then `finished` (summary) or `failed` (exception); `notice` for a
  damaged settings file; `running_changed`. Completion joins the worker before releasing its
  running owner. Deleting the controller cancels the build.
- `StatusService.request(project)` (`gui/status_service.py`) restarts a 300 ms single-shot
  timer, so a burst gives one run; a request during a run gives exactly one more run for the
  newest project. `updated` carries a `StatusResult` (root, statuses, settings problem,
  `issues`, `issues_problem`), `failed` the exception. `clear` drops a result still to come.

**Launch controller.** `LaunchController` owns the joined `ctstudio-launch` worker, so its
jobs never overlap: `start` (Blender with `component_id` None, or a folder reveal), `assign`,
`reconcile`, `prepare_editors`, `open_editor`. It captures project, root and manifest at start;
`busy` stays true until the UI-thread delivery joins the worker. Errors, crashes and
interrupts arrive as one `LaunchResult`; `edit_action`, `editor_action` (with `document`,
`choice`) and `source` tell results apart, and receipts are the exact core values. A timed-out
`shutdown` keeps ownership.
- Blender (`blender_launch.py`): the live `.blend` and freshly loaded tool settings; refuses
  read-only or closed projects, no source, and changes during preparation; damaged settings
  fail closed (no discovery fallback). `editors.open_in`'s receipt and warnings pass through.
  It writes nothing and installs no add-on (the add-on is the pinned Le-Sponk fork).
- Folders (`folder_reveal.py`): a file output opens its folder, even before it is built;
  folder parts open themselves. A missing folder or no single location is an error; nothing
  is created and no unrelated parent opened. Read-only projects are allowed; root/manifest
  changes are refused.
- Editors (`editor_launch.py`): `prepare` reads current settings and returns frozen
  `PreparedEditors`: compatible built-ins in order, then custom choices in saved order, each
  available, missing (with guidance) or ineligible (e.g. an exact sibling course.kcl). It is
  advisory: `dispatch` calls `open_saved`, which re-reads settings. Only the latest delivered
  successful preparation authorises `open_editor`, for the same Project object, root, manifest
  object and an offered choice; otherwise `ProjectError` and nothing starts (False only while
  busy). A new or failed preparation, or a shutdown, retires it.
- Reconcile: each Lock/Discard ends by reading `ProjectDetailsService.load` on the worker:
  `saved` (the saved `DetailsSnapshot`, never the captured input), `recovery_error` (a separate
  read fault, never replacing the original error) and `recovery_root` (the requested root
  resolved on the worker). A failed action may already have written files; nothing is rolled
  back.

**Dashboard and windows** (views only show results and emit requests)
- `views/dashboard.py` shows `StatusService` results; cards scroll with the build bar pinned
  below (`dashboard_page.py`). Refresh is off while checking or building; errors keep the last
  good statuses; stale-root results are ignored. View → Recent projects (Ctrl+H) / Project
  dashboard (Ctrl+D) keep the lock. Cards (`component_card.py`) show shared status words and
  full reasons in tooltips; path copying is lexical; `path_label.py` shortens paths in the
  middle; `plain.py` labels never render HTML.
- Blender source card (`views/source_card.py`, P6-T05a): the grid's first cell shows the
  `.blend` and the last export (`blender_export.last_export`, read on the status thread with
  the statuses: when the manifest was written, Blender's time, each part's objects and
  triangles; "Last export not checked yet." until a status result; an unreadable manifest is
  said with the card's own next step, "Export now writes it again."; a file time no date can
  hold reads "the export time could not be read"), with Open in Blender, Export now and Review
  mapping… (signals; `gui/source_text.py` gives each tooltip, or why it is off). Export now is
  `DashboardBuilds.start(export=True)`: `start_build(only="blender_export")`, which
  `plan_build` turns into just the export step (until P7/P8 put it into the full build); the
  build bar then speaks of the export (`BuildControls.begin(export=True)`), and an export the
  cache skipped reads "Export is up to date (nothing changed in Blender).".
- Export on save (`gui/export_on_save.py`, P6-T05b): `ExportOnSave` restarts a 2 s
  single-shot timer on each `blend_saved` of the shown project when
  `source_text.exports_on_save` (chosen in `[blender] export_on_save`, writable, a `.blend`,
  a part made in Blender); then one export is queued and started by `Dashboard.sync` as soon as
  no newer save's timer runs and `DashboardBuilds.ready()` (no build, check, edit or launch,
  and the window is not closing), as `start(export=True, saved=True)` (the bar begins "The
  .blend was saved."). More saves meanwhile add nothing; `bind` (another project shown) and
  `closing(True)` (`MainWindow.closeEvent`, before the services stop; undone when closing is
  refused) drop the timer and the queue. A page run that started (`run_started`) before any
  newer save and whose `BuildStarted` steps (`run_planned`) include `blender_export` drops
  them too: Export now today, builds once P7-T05 adds the step. The card's checkbox saves the
  choice through `persist_snapshot` (`what="export settings"`) on a joined worker owning
  `services.editing`, then publishes the manifest and binds the outside-edit offers and the
  cards to it again, and checks statuses (as `DashboardAssign.completed`). The choice is not
  in `settings_key`, so it makes nothing stale, and it is written only when on
  (`OMIT_DEFAULT`), so an older CT Studio reads the file as before.
- Blender collections (Project → Blender collections…, `gui/project_menu.py`, enabled like
  Project details): `views/mapping_dialog.py` is a `ProjectDetailsDialog` whose load is
  `MappingService.load` (inspecting the `.blend` in Blender) and whose save is
  `MappingService.save`. One choice per part lists every inspected collection with its counts
  (`gui/mapping_text.py`), "(none)" only for skybox and minimap; the saved mapping is
  preselected (a name the `.blend` lost is shown as missing and cannot be saved), else the
  suggestion. The notes follow the current choice (`core/bridge/mapping.review`). Cancel or
  closing during the inspection cancels its `CancelToken`; the dialog closes once the worker
  has joined. Closing while saving is refused; the manifest is published after the join.
- Modes: `gui/component_modes.py` changes only the chosen part's mode, keeping inactive
  settings and unknown keys, never moving files; it shares `persist_snapshot` with project
  details, so the same refusals apply, also to a no-op change. Assigning: parts with a
  manual mode and their own table take one dropped file or
  folder (always a copy) or Choose file… / Reference file in place…;
  `gui/dashboard_assign.py` publishes `Assigned.manifest` only for a fresh successful result.
- Launches and editors: launch notices are never overwritten by status checks; wording
  (`launch_text.py`, `assign_text.py`) never claims a file opened ("<label> was started
  (process N) with <file>" + "cannot tell whether <label> finished opening the file"). Open in…
  prepares choices (`dashboard_editors.py`) and offers them in `views/editor_choices.py`,
  kept only while the shown Project object, root and manifest object are unchanged.
- Outside edits: generated, non-manual parts in EditedExternally show the signal-only
  `views/outside_edit_banner.py` (`lock` / `discard`). Discard asks first (default, Escape and
  close mean Cancel); a generation check after the modal loop rejects stale approval; `clear()`
  on rebind resets it. `dashboard_outside.py` puts the outcome on the card.
  `dashboard_reconcile.py` publishes only the worker's saved snapshot and never claims a
  rollback. Stale captured memory, an unreadable saved state, or `saved.root` differing from
  `recovery_root` keeps the live manifest and sets `read_only_reason` (reopen to edit).
- Builds: `views/build_controls.py` is signal-only (`build_requested(bool)`,
  `cancel_requested()`; Ctrl+B test, Ctrl+Shift+B release, Esc cancel). Only the joined owner's
  summary or error shows a result, never `BuildFinished` alone. `dashboard_builds.py` requests
  only through `start_build` with a project/root/manifest snapshot and shows events only while
  it matches; `stage:<part>` card overlays never overwrite the checked status.
- Build log (`build_log_model.py`, `views/build_log.py`): newest 20,000 rows within 2,000,000
  characters; messages cut at 4,096 and step ids at 128 characters (marked); CRLF/CR → LF;
  evictions counted; no I/O. A `CommandRun` is a bold "Ran:" row whose `LogRole.Command` holds
  the exact command (none when cut or over budget); Ctrl+Shift+C copies it, Ctrl+C the shown
  line. Output stays literal. The view and `dashboard_follow.py` follow the end unless the
  reader scrolls back.
- Issues panel (`views/issues_panel.py`): shows the report the status thread read; Enter or a
  click emits `part_requested` and `views/card_focus.focus_card` focuses that card. Help links must be
  HTTPS `mkwiiki.org/wiki/` without credentials or nonstandard port, else the registry page.
- Welcome (Ctrl+O; `recent_projects.py`: newest 10, missing entries kept until removed). New
  project wizard (Ctrl+N): name and folder, optional .blend, track, summary; `folder_name`
  makes a Windows-safe name; page checks look at one path, so they stay on the UI thread.
- Project details (`gui/project_details.py`): `DetailsSnapshot` keeps exact bytes and the
  parsed manifest; save refuses a stale file, live manifest, other project or lost lock, keeps
  unknown values, writes with `replace_with_backup(expected=)` (optimistic, not cross-process
  compare-and-swap). While open the dialog owns `AppServices.editing`.
- Course textures (`gui/textures_service.py`, P7-T03a; window P7-T03c): blocking `load` lists
  the pictures the course model's last export wrote, analyses them and makes thumbnails;
  `save` writes `[components.course_model.textures]` through `persist_snapshot`. Rows and
  override edits are Qt-free (`core/textures/rows.py`): only values that differ from the
  recommendation are stored. `gui/textures_model.py` (P7-T03b) is the window's table: a Qt
  model holding the unsaved override table (edits for one or several rows, reset) and a
  filter (all / changed / with notes). `views/textures_dialog.py` (P7-T03c, Project → Course
  textures…) follows the Project details lifecycle: load and save on its joined worker.
- Course materials (`gui/materials_service.py`, P7-T04d1; table P7-T04d2, window P7-T04d3):
  blocking `load` lists the materials of the last export's DAE with the alpha class of each
  picture, so `MaterialsSnapshot.rules(overrides)` gives the effective settings of saved or
  unsaved overrides; `save` writes `[components.course_model.materials]` through
  `persist_snapshot`. Override edits are Qt-free (`core/materials/overrides.py`): "auto"
  clears a setting and an override left empty is dropped; unknown keys stay.
  `gui/materials_model.py` (P7-T04d2) is the window's table: a Qt model over the rules with
  the unsaved override table (edits and resets for one or several rows), notes (hints,
  shared names, hidden older choices), an editor choices role and an `edited` signal.
  `gui/views/materials_dialog.py` (P7-T04d3, Project → Course materials…) is the window over
  both, on the project details lifecycle like the Textures window. Kept BrawlCrate edits
  (P7-T07c1): `load` reads `forget.kept_materials` into `MaterialsSnapshot.captured` (matched
  under the backend's naming; `unused` lists those no material has), so their rows are
  marked read-only; `forget` runs `forget_captured` and loads again (`ForgetResult`, a
  refusal in `problem`). The window's Forget runs it on the same worker, keeps the selection
  and is off while there are unsaved choices (a forget reloads the table). Keep & capture
  (P7-T07c2): `edited` (`edited.edited_files`) turns it on; `capture` runs `capture_edit`
  with RiiStudio CLI (`capture_report.find_rszst`, Settings → Tools) and loads again
  (`CaptureResult`: `capture_report.report`'s summary, or the refusal). The table's cell
  editors are `gui/views/material_editors.py`.
- Material rules (`core/materials/rules.py`, P7-T04a): each course-model material's
  transparency and cull from its override, else from the alpha classes of the pictures it uses
  (the exported DAE's material → picture map, `dae_map.py`), else opaque / cull front (ABMatt
  `inside`); `changes` gives only the `MaterialSettings` the imported model lacks, so a model
  that already follows the rules needs no tool, and reports rules whose material is absent,
  materials ABMatt cannot name and non-ASCII names that stop ABMatt opening the model. It
  matches by the backend's naming (`NAMING`: rszst keeps Blender's names, ABMatt uses the
  DAE id; TOOLS.md). Captured materials keep their edits. Effective wrap (P7-T04c1): the
  override's `wrap_u`/`wrap_v`, else repeat; `picture_tiling` gives the Textures window which
  pictures some material repeats or mirrors (mipmaps only for those). `changes` also sets
  the wrap of every layer that differs (P7-T04c2), applied with ABMatt `set layer` and
  confirmed with the reader, since ABMatt's info cannot show wrap.
- Settings (`settings_window.py`, one window): Tools (doctor report, tool paths, Re-check),
  Editors (built-in order, own programs, Wine prefixes), Build (project `[build]` choices;
  This computer: `build_jobs`), Appearance (`colour_scheme`), Advanced (`show_tool_commands`,
  `build_logs_kept`, `developer_mode`; project `extra_wszst_args` read-only). Machine choices
  share `views/machine_choice.py`. A damaged settings file is shown, never overwritten.

**Shell**
- `ctstudio` with no arguments opens the welcome. Help → About shows version,
  GPL-3.0-or-later and a third-party-notices placeholder. Widgets keep Qt's native palette (no
  stylesheet). The colour scheme (`gui/appearance.py`) goes through
  `QStyleHints.setColorScheme` (Qt 6.8+; `Unknown` follows the system), applied by `run_gui`
  before the main window exists and by the page after a save (read back via `colorScheme()`);
  a damaged settings file is logged and the system scheme kept.
  The offscreen platform ignores it; Linux desktop behaviour is not measured.
- `ctstudio --offscreen-smoke <png>` forces offscreen before importing Qt, renders a PNG,
  exits without the event loop and refuses an existing destination. `--version`/`--help` stay
  Qt-free. `gui/offscreen_font.py` loads Segoe UI (Linux: DejaVu Sans) when the offscreen
  plugin lists no fonts; no font is bundled. Screenshots are reviewed from
  `tests/artifacts/screens/` in light/dark and at 150%.

## 11. File watching
watchfiles in a background thread watches the project folder, the `.blend`, and referenced
external files. Events are debounced (≈500 ms), coalesced, and turned into status re-evaluation.
Blender's `.blend1` backups and temp files are ignored. Atomic-save patterns (write temp + rename)
must be handled — watch directories, not individual inodes.

- `core/project/watch.py` `watch_plan(root, manifest)`: the project folder (recursive) and
  each outside folder holding the `.blend` or a supplied file (flat, those names only; a
  supplied outside post-effects folder is watched itself).
  `ProjectWatcher` runs `ctstudio-watch` and, when needed, `ctstudio-watch-outside`, with a
  `ChangeFilter` ignoring `.ctstudio/` (except `stage/`), `build/`, `.git/` and
  `.blendN`/`.blend@`. A burst arrives once (`DEBOUNCE_MS` 500); stop is checked every
  `STEP_MS` 50 ms and the system call wakes every `TICK_MS` 250 ms, so `stop()` takes < 1 s.
- An unwatchable folder, a vanished project folder, an unasked end or a crash is a
  `ProjectError` via `on_error` and stops the whole watcher (`intact` False; Refresh starts a
  new one). A missing outside folder is not an error: the outside thread checks presence
  each tick, reports a folder leaving or returning as a change, and rewatches.
- Accepted trade-offs: an outside-folder failure also stops project watching; a hanging
  network path can delay the outside thread's stop past `STOP_GRACE_S` (threads are daemons).
  Measured (Windows 11, watchfiles 1.3.0): watching does not lock the folder; a deleted outside
  folder silently stops reporting (hence the presence check); an edit reaches the dashboard
  in about 0.6–0.8 s.
- `gui/watcher_bridge.py` `WatcherBridge` re-emits `changed(root)` / `failed(error)` on the UI
  thread and drops news from a replaced or stopped watcher by generation. After `changed`,
  `blend_saved(root)` (P6-T05b) says the changes include the plan's `.blend` itself
  (`WatchPlan.blend`; one `watch.BlendMatch` per watcher, asked on the watcher's thread,
  compares names first and resolves only a path named like the `.blend` (or a Windows short
  name with `~`), the `.blend` itself once; it needs the file on disk, so a `.blend1`/`.blend@`
  or a deleted `.blend` is no save). It runs with the option off too: the choice lives in the
  manifest, which changes without a new watcher, and the name check keeps it cheap. The same plan keeps
  an `intact` watcher; a changed plan or a failed watcher starts a new one.
  `shutdown(timeout)` waits at least `STOP_GRACE_S` (0.6 s); no-wait close tests rely on it.
- `AppServices` follows the plan on open/adopt and stops on close. `views/dashboard_watch.py`
  shows the check as running and a separate notice when watching stopped; Refresh statuses
  re-follows. `Dashboard.recheck()` drops a pending check and checks again (a published
  assignment uses it, so its own file copy cannot leave the dashboard waiting).

## 12. Blender bridge
Phase 6. `blender -b <file.blend> --factory-startup --python run_job.py -- <job.json>` (pattern
already used by the add-on's own tests). `run_job.py` registers the add-on from `vendor/`,
performs the requested exports, writes `export_manifest.json` (files, objects, materials,
textures, counts, extents, skipped objects, warnings, timings, Blender + add-on versions) and
exits non-zero with a structured error JSON on failure. It also writes `preview_mesh.npz`
(positions, normals, uvs, material ids; a documented binary when numpy is missing; read by
`core/bridge/preview.py`) so the preview never needs a COLLADA parser. An inspection job
writes `inspection.json` instead (collections, mesh counts, KCL-flag counts by the add-on's
own rule; `run_inspection`) for choosing the collections (P6-T02); `core/bridge/mapping.py`
suggests one collection per part from it (name rules in `mapping_names.py`), with notes on what
an export would leave out or add; `gui/mapping_service.py` inspects the open project's `.blend`
and saves the chosen collections, with the bundled add-on from `core/bridge/addon.py`. Entry
points confirmed by **spike S2**: the operators `kcl.export`, `export.autodesk_dae`,
`export_scene.objkcl` and `export.minimap` all work headlessly; tools reach the add-on through
`PATH` (see TOOLS.md / SPIKES.md §S2). The bridge's entry points are the add-on's export
functions instead: `blender_scene.py` registers the add-on and calls `export_kcl`,
`export_collada` and `export_minimap_brres` with their options classes (only the OBJ export
still goes through its operator, `export_scene.objkcl`). Optional, awaiting the owner's approval
(P6-T07, `docs/dev/ADDON_LIVE_LINK.md`): a live link panel in the add-on ("Export to
project", auto-export on save). The files and their fields are in
`docs/dev/BRIDGE.md` (`core/bridge/`: typed, versioned, damaged files refused with
`BridgeFileError`). `core/bridge/run.py` launches a job: `run_job` returns the
`ExportManifest` or raises `BridgeRunError` (with the `BridgeFailure` when `error.json` was
written) or the adapter's own errors. `core/tools/blender.py` is the typed adapter for
headless scripts. The GUI opens the `.blend` in Blender, inspects it for the collection review
(Project → Blender collections…, opened by itself after a `.blend` is chosen while the mapping
was never reviewed: `gui/mapping_prompt.py`), exports on Export now and, when chosen, after
each save of the `.blend` (`gui/export_on_save.py`; §10). The build step that
runs the export is `build/blender_export.py` (§7); `core/bridge/issues.py` turns a failed run
into the step's `StepFailed` Issue (`BLENDER_*` codes: tool missing, mesh without material,
add-on not loaded, unsupported Blender, ...) and a finished run's add-on warnings into
warnings on its result (P6-T04a; BRIDGE.md "Problems as Issues"). Each export also carries
the bridge's own scene checks (`exports[].checks`, measured by `blender_bridge/scene_checks.py`:
unflagged collision meshes, collision beyond ±131071, Collada meshes without a material,
missing/unsaved/packed images); `core/bridge/scene_issues.py` maps them; only a missing image
fails the step, the rest warn, and checks that raise in Blender never fail a good export
(P6-T04b).

## 13. Preview
Phase 9. `QOpenGLWidget` + moderngl. Layers: collision (colour by KCL base type, per-type
toggles, hover labels via GPU ID buffer), source geometry (textured, from `preview_mesh.npz`),
minimap (top-down orthographic), KMP overlay (points, routes, checkpoint pairs, objects). No
BRRES decoding in v1. GL resources created lazily and released on project close. `paintGL`
only draws.

## 14. Diagnostics
Structured logging (JSON lines) to the user log dir; one log file per build in `.ctstudio/logs/`;
`ctstudio doctor [--json]`. Planned: "Copy diagnostics" in Help (versions, tool table, last
build log tail, no personal paths beyond what the user approves).
- **App log** (`core/logging.py`): `configure_logging()` sets up the package logger once at
  startup: `platformdirs.user_log_dir("ctstudio")/ctstudio.log`, UTF-8 JSON lines, 5 MB with 3
  backups by default; modules use `logging.getLogger(__name__)`, so their records go to it.
  CLI startup may add a readable
  stderr handler. Reconfiguration closes only CT Studio-owned handlers. Fields: UTC
  `timestamp`, `level`, `logger`, `message`, optional `exception`; multiline messages are
  escaped to one line.
- **Build logs** under `.ctstudio/logs/` are plain text written by the build itself
  (`core/build/build_log.py`, §7), not by this logger.
- **Errors** (`core/errors.py`): `user_message` and an actionable `hint` are separate from
  `details` (argv, stderr tail, paths); `str(error)` shows the first two, never raw
  diagnostics. Typed subclasses carry tool argv/exit/log path, manifest key or build node id.
- **CLI** (`cli/__init__.py`): `COMMANDS` maps each subcommand to its module (`add_parser`,
  `run`); `__main__` dispatches through it without importing Qt. `new` wraps `Project.create`
  and closes at once; `status` loads the manifest without the lock and renders `evaluate`
  (table or JSON, schema in `docs/dev/CLI.md`); `open` picks an installed editor by file type
  (`EDITOR_DOCUMENTS` order) and calls `editors.open_in`; `doctor`, `setup rszst` (§9) and
  `build` (§7).

## 15. Performance budgets (checked by benchmarks / tests)
| Metric | Budget |
|---|---|
| Packaged cold start → dashboard interactive | < 2.0 s |
| Open project + status evaluation (typical) | < 300 ms |
| No-change rebuild | < 1 s (P4-T08: 41–48 ms; as a process ~0.5 s) |
| UI thread stall (dev watchdog) | never > 100 ms |
| KCL parse, 500k triangles | < 0.5 s |
| Preview: 200k tris load / frame | < 1 s / ≥ 60 fps on integrated GPU |
| Idle memory with project open | < 250 MB |
| Test build excl. Blender export, typical track | < 10 s (P4-T08: a real track's parts 1.1 s) |
Budgets may be revised with evidence (log in DECISIONS.md); they may not be silently ignored.

## 16. Platform matrix
| | Windows 10/11 | Linux (Mint/Ubuntu, x86_64) | macOS |
|---|---|---|---|
| App | ✔ | ✔ | best-effort |
| Wiimms SZS Tools | ✔ (Cygwin build) | ✔ | ✔ |
| Blender + add-on | ✔ | ✔ | untested |
| RiiStudio CLI | ✔ prebuilt | build from source, or Windows build via Wine | ✔ prebuilt |
| ABMatt | ✔ release | ✔ release | via pip |
| BrawlCrate | ✔ | via Wine (+ .NET 4.8) | ✘ |
| Lorenzi's KMP Editor | ✔ | ✔ | ✔ |
| Dolphin | ✔ | ✔ | ✔ |

## 17. Safety
No `shell=True`; manifest paths validated to stay inside the project unless explicitly external;
downloads only from official URLs, with checksum verification where published; user consent before
touching game files; backups before overwrites.

Filesystem policy (`core/fsutil.py`):
- `ensure_inside(root, path)` resolves symlinks and checks containment for existing or
  prospective project paths. Callers must separately guard a symlink swap between check and use.
- `atomic_write_bytes/text` stages and fsyncs a temporary file in the destination folder before
  `os.replace`, and is **only for app-managed files**.
- User-editable files must use `replace_with_backup(path, data, *, expected=None)`: an existing
  regular file is copied to a uniquely named adjacent `.bak` before atomic replacement; a new
  file returns no backup. `expected` opts into a final check that the file still holds those
  bytes.
- A process-local lock serialises replacements (Windows rename/open-handle behaviour), not
  external processes. The target is kept on failed staging, backup or replacement; if
  replacement fails, a completed backup may remain. Both write helpers take bytes, not streams.
- `hash_file` streams BLAKE2b in 1 MiB chunks. `Fingerprint.from_path` captures size and
  nanosecond mtime; its `digest` hashes lazily and uses a 256-entry in-memory LRU keyed by
  resolved path, size and mtime. An unchanged size+mtime after an external edit can give a
  stale cache hit; no cryptographic claim is made for the fast path. These operations belong
  off the GUI thread.
- `core/platform.py` detects the running process's OS/sandbox and exposes platformdirs
  config/data/cache/log paths. Blender's own sandbox must be diagnosed in its process, not
  inferred from the app's process.
