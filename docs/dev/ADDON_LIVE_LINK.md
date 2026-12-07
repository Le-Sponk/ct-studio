# Live link in the Blender add-on — proposal (P6-T07)

Status: **proposal only, waiting for the owner's decision.** Nothing in the add-on or in CT Studio
is changed by it. The add-on lives in `vendor/blender-mkw-utilities` (the owner's fork
`Le-Sponk/Blender-MKW-Utilities` of Gabriela_'s add-on, pinned at `ffa905f`).

## What the user gets

A **CT Studio** tab in Blender's side panel (N panel), shown only when the user turns the link
on in the add-on's preferences:

- the project it belongs to (name and folder), or "Not part of a CT Studio project";
- **Export to project**: saves the `.blend`, then writes the same exports CT Studio's own
  export writes (course model, collision, skybox, minimap, preview mesh, `export_manifest.json`)
  into the project's `.ctstudio/exports/`, without starting a second Blender;
- **Auto-export on save** (a checkbox saved in the `.blend`): the same after every Ctrl+S;
- the result line: "Exported 4 parts in 3.1 s" or the first problem in plain words.

Today the same result needs CT Studio's Export now, or its "Export when the .blend is saved"
(P6-T05b), which starts a headless Blender each time (a few seconds before the export begins).

## How it would work (design A, the one the phase plan asks for)

1. **CT Studio writes a link file**, `.ctstudio/live_link.json`, when a project is opened and
   whenever its Blender settings change: format version, the export requests CT Studio would
   send (`export_requests(manifest)`: kinds, files, collections, options), whether the course
   model wants a preview mesh, the bundled add-on commit, the bridge format version and the
   folder of CT Studio's own bridge code (`ctstudio/blender_bridge`). The add-on reads nothing
   else from the project, so the mapping and options stay decided in one place.
2. **Finding the project.** The panel looks for `ctstudio.toml` in the `.blend`'s folder, then
   its parent folders. A `.blend` kept outside the project gets a "Choose project folder…"
   button; the chosen folder is stored in the `.blend` (a scene property). No project marker
   file is added next to the `.blend`.
3. **Same code path.** The add-on puts CT Studio's bridge folder (from the link file) on
   `sys.path` and calls the bridge runner (`blender_bridge/runner.py`) with the live scene
   instead of a headless one. The manifest has the same format, plus two optional fields:
   `source: "addon"` and `blend_sha256` (the saved file's hash). The export goes to a staging
   folder (`.ctstudio/.exports-live-*`) and is swapped in the way CT Studio's step does it, so a
   failed export leaves the last good one whole.
4. **No races with CT Studio.** Both sides take `.ctstudio/exports.lock` (create-exclusive,
   holding the process id and time; treated as stale after 10 minutes) around "stage, then
   swap". Whoever finds it held does not export: CT Studio's step waits for it (up to its
   timeout); the add-on says "CT Studio is exporting this project; try again in a moment".
5. **CT Studio does not export again.** Its build step accepts an add-on export as its own
   result when the manifest's `blend_sha256`, requests, add-on commit and bridge format match
   what the step would ask for; otherwise the next build exports again (safe, only slower).
   The project watcher (which ignores `.ctstudio/` today) also watches
   `.ctstudio/exports/export_manifest.json`, so the source card shows "Last export: from
   Blender, 14:02" at once.
6. **One auto-export, not two.** The link file carries CT Studio's `[blender] export_on_save`;
   while it is on, the add-on's checkbox is greyed out ("CT Studio already exports on save").
   While the add-on's checkbox is on, the add-on writes `.ctstudio/live_link_state.json`
   (`auto_export: true`, refreshed at each save), and CT Studio's export-on-save (P6-T05b)
   ignores saves while that file says so.

## Files touched in the add-on (one branch in the fork, `ctstudio/live-link`)

| File | Change |
|---|---|
| `ctstudio_link.py` (new, ~200 lines) | the panel, the two operators, the `save_post` handler, project discovery, the lock, loading the bridge from the link file |
| `__init__.py` | about 6 lines: a preference "Enable the CT Studio link" (off by default) and register/unregister of `ctstudio_link` only when it is on |
| `ctstudio_link_test.py` (new) | the add-on's own headless test, in the style of its other `*_test.py` scripts |

Nothing else in the add-on changes; users who never turn the preference on see no difference.
`blender_manifest.toml` already declares file access ("Import and export KMP, KCL and OBJ course
data"); its wording may need "and CT Studio exports".

## Changes in CT Studio (only after approval)

- `core/bridge/live_link.py` (new): write `live_link.json`; read `live_link_state.json`.
- `core/build/blender_export.py`: the shared lock; accept a matching add-on export.
- `core/project/watch.py`: report changes of `.ctstudio/exports/export_manifest.json`.
- `gui/export_on_save.py`: skip while the add-on auto-exports; `gui/source_text.py`: say
  "from Blender" for an add-on export.
- `docs/dev/BRIDGE.md`: the two new manifest fields and the lock.

## Licence and upstream

The add-on is GPL-2.0-or-later (see its `NOTICE.md`); CT Studio is GPL-3.0-or-later. The add-on
loading CT Studio's bridge code at run time makes a combined GPL-3.0 work, which "or later"
allows. Work happens on a branch of the fork; it is merged into the fork only with the owner's
OK (as add-on PR #1 was), and CT Studio's submodule pin moves only after that merge. Nothing is
offered to Gabriela_'s original repository unless the owner decides to.

## Tests

- Add-on side, real Blender 5.2 (and the weekly 4.5 job), on a project made from the generated
  fixture `fixture_track_good.blend`: the operator's exports and manifest equal the headless
  export's (times and `source` aside); the save handler exports once per save and never while
  the preference is off; a held lock refuses with its message; a `.blend` outside the project
  works after choosing the folder; a broken `.blend` (the existing broken fixtures) leaves the
  last export whole. Panels cannot be drawn headless: the panel is only checked as registered.
- CT Studio side: unit tests for the link file, the lock and the accept rule; a pytest-qt test
  that a manifest written from outside updates the source card and starts no export.

## Risks

- **Blender freezes while exporting.** The export runs in the user's session: on a real track
  the collision export (wkclt) can take several seconds, on every save when auto-export is on.
- **Changes to the user's scene.** The runner switches Edit Mode to Object Mode before exporting,
  as it does headless; in a live session the user would see that switch.
- **Version skew.** The add-on the user installed may not be the commit CT Studio bundles; such
  an export is then never accepted (CT Studio exports again) and the panel should say why.
  Moving or updating CT Studio makes the link file's code folder stale until the project is
  opened again.
- **More to maintain.** A second way to export, a lock and a fork that drifts further from the
  original add-on.

## Lighter alternative (design B)

The panel's button only **asks CT Studio to export**: it writes `.ctstudio/requests/export`, and
CT Studio (which must be running with the project open) runs its normal Export now. About 60
lines in the add-on and a small watcher change in CT Studio; no lock, no second exporter, no
frozen Blender. Auto-export on save stays CT Studio's (P6-T05b); the panel only shows whether it
is on. It does not work while CT Studio is closed, and it is not faster.

## The decision

| Choice | What happens in CT Studio |
|---|---|
| **Approve A** | split into P6-T07a (link file, lock, watcher, accept rule in CT Studio), P6-T07b (the add-on module on the fork branch) and P6-T07c (end-to-end tests, pin update after the fork merge) |
| **Approve B** | one leaf: request file + watcher in CT Studio, ~60-line add-on module on the fork branch |
| **Reject** | P6-T07 is closed as not done; Export now and "Export when the .blend is saved" stay the way to export; this file stays as the record |
| **Later** | P6-T07 stays open and non-blocking; P6-GATE goes ahead without it (it is a stretch task) |

Recommendation: **B now, A later if the headless start-up time turns out to matter in practice**
— B gives the button in Blender for little risk, and P6-T05b already covers exporting on save.
