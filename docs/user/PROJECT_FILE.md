# The project file: `ctstudio.toml`

Every CT Studio project is a folder with a file called `ctstudio.toml` in it. CT Studio
reads it when you open the project and writes it when you change a project setting.
It is plain text, so you can also open it in a text editor.

To make one from the command line: `ctstudio new FOLDER --slot "Moo Moo Meadows"`; to see
what each part still needs: `ctstudio status FOLDER` (both are described in
[the command-line notes](../dev/CLI.md)).

## Comments are not kept

If you add comments (lines or line endings starting with `#`) and CT Studio later saves the
file, **your comments are gone**. CT Studio rewrites the whole file each time it saves,
and the part that writes TOML files cannot keep comments. Keep notes somewhere else, for
example a `NOTES.txt` in the project folder.

The values themselves are always kept, including any CT Studio does not recognise (for
example, a setting added by a newer CT Studio). CT Studio writes those back as they were and
notes each one in its log.

## What a small file looks like

```toml
schema_version = 1

[project]
name = "Sponk Speedway"
author = "Le-Sponk"
slot = "beginner_course"
blend = "source/track.blend"
```

Only `schema_version` and `[project]` `name` are required. Everything else has a sensible
default, so a missing setting means "use the default".

## The settings

Settings → Build → This project changes the test and release compression, `make_d_variant`
and `auto_add` of the open project without editing this file by hand; it saves on Save, with a
backup. How many build steps may run at once is not in this file: it is a setting of your
computer, the same for every project (Settings → Build → This computer).

| Setting | What it means | Allowed values (default first) |
|---|---|---|
| `schema_version` | The version of this file's layout. Do not change it. | `1` |
| `[project]` `name` | The track's name. | any text, not empty |
| `[project]` `author`, `version` | Shown with the track. | any text (`""`, `"1.0"`) |
| `[project]` `slot` | The original track your track replaces. | an original track or arena file name, such as `beginner_course`, `old_mario_gc` or `block_battle` |
| `[project]` `blend` | Your Blender file. | a path, relative to the project folder when inside it; leave it out for none |
| `[build]` `test_compression`, `release_compression` | How hard to compress the built track. | `best`, `fast`, `none` (test: `fast`, release: `best`) |
| `[build]` `make_d_variant` | Also build the `_d` copy of the track. | `true`, `false` |
| `[build]` `auto_add` | Let Wiimms SZS Tools add missing object files. | `true`, `false` |
| `[build]` `extra_wszst_args` | More options for `wszst create`, the Wiimms SZS Tools command that makes the track file (see [Extra wszst arguments](#extra-wszst-arguments)). | a list, such as `["--rm-aiparam", "--align-u8=32"]` (default `[]`) |
| `[blender.collections]` `course`, `kcl`, `skybox`, `minimap` | Which Blender collection holds each part. | collection names (`Course`, `KCL`, `Skybox`, empty minimap = make it from the KCL) |
| `[blender]` `export_on_save` | Export the Blender parts each time you save the `.blend` (the card's "Export when the .blend is saved"). Missing means off; CT Studio writes it only when on. | `false`, `true` |
| `[blender.collections]` `reviewed` | Set when you saved the collections in the mapping window; until then it suggests them from your `.blend`. | `true`, `false` |
| `[components.<part>]` `mode` | Whether CT Studio makes the part, copies it from an original track (`template`), or you supply it. | `auto` or `manual`; skybox: `auto`, `template` or `manual`; KMP: `manual` only; post effects: `template` or `manual` |
| `[components.<part>]` `file` | Your own file, when the mode is `manual`. CT Studio's file assignment (drop on a component card, or its More menu → Choose file…) copies it to `files/` under the name the game uses for that part, such as `files/course.kmp` (post-effects: the `files/posteffect/` folder), after checking its type; a different file already there is backed up to `.ctstudio/backups/` first. With "reference in place" it records your file where it is instead. | a path, such as `files/course.kmp` |
| `[components.course_model]` `backend` | Which tool turns the model into a BRRES. | `default`, `rszst`, `abmatt` |
| `[components.course_model]` `extra_import_args` | Your own options for the tool that makes the course model (see [Extra import arguments](#extra-import-arguments)). | a list of strings; empty by default |
| `[components.course_model]` `post_import_commands` | Your own ABMatt command file, run on the course model after CT Studio's material settings (see [Your own ABMatt commands](#your-own-abmatt-commands)). | a path, relative to the project folder when inside it; empty (the default) means `overrides/course_model.abmatt` when that file is there |
| `[components.course_model.textures."<name>.png"]` `format`, `mipmaps` | Your choice for one texture, instead of CT Studio's. | `CMPR`, `RGB5A3`, `RGBA32`, `RGB565`, `IA8`, `IA4`, `I8`, `I4`, `C4`, `C8`, `C14X2`; mipmaps `0` to `10` |
| `[components.course_model.materials."<name>"]` `transparency`, `cull` | Your choice for one material. | `auto`, `opaque`, `cutout`, `translucent`; cull `front`, `back`, `none` |
| `[components.course_model.materials."<name>"]` `wrap_u`, `wrap_v` | How the material's textures continue past their edge, across (`u`) and down (`v`): repeated, stretched from the last pixel (`clamp`), or mirrored. Missing means `repeat`. If every material using a texture clamps it in both directions, CT Studio recommends no mipmaps for it (smaller pictures for far away), since it never repeats; your own `mipmaps` choice still wins. | `repeat`, `clamp`, `mirror` |
| `[components.minimap]` `source` | Where the minimap shape comes from. | `kcl`, `blender`, `file` |
| `[components.kmp]` `editor` | Which KMP editor CT Studio opens. | `lorenzi`, `kmp_cloud` |
| `[components.posteffect]` `template_track` | The original track whose lighting and effects to copy. | an original track or arena file name |
| `[components.skybox]` `template_track` | The original track whose sky to copy, in `template` mode. | an original track or arena file name |
| `[components.skybox.textures."<name>.png"]`, `[components.skybox.materials."<name>"]` | In `auto` mode the skybox is made from its Blender collection like the course model (a model named `vrcorn`, by the course model's `backend`), with its own choices for its textures and materials: the same keys and values as the course model's. The Textures and Materials windows show the course model only; set these here. | as for the course model |
| `[hooks]` `post_stage`, `post_build` | Your own scripts, run during full builds once you allow them (see [Hook scripts](#hook-scripts)). | a path, relative to the project folder when inside it, or empty for none |

## Hook scripts

`[hooks] post_stage` names a script that runs once every part is staged, before the track
file is packed, so it can change the staged files. `post_build` names one that runs once the
track file is made and checked, for example to copy it somewhere. They run on every full
build (not when you build one part).

- A script can do anything on your computer, so CT Studio runs a project's scripts only
  after you allow them, and asks again when a script changes. On the Build page, CT Studio
  shows each script (what it is for, where it is, its text) and asks once: **Allow and
  build** remembers them and builds; **Don't build** (the default, also for Enter and
  Escape) builds nothing. A script longer than 20,000 characters shows only its start and
  says so: open the file and read it all before you allow it. On the
  command line, read the scripts and build with `ctstudio build --allow-hooks`; until then
  the build stops and says which scripts are waiting.
- Each runs in the project folder with `TS_PROJECT` (the project folder), `TS_STAGE` (the
  staged files), `TS_PROFILE` (`test` or `release`) and, for `post_build`, `TS_OUTPUT` (the
  track file).
- How it starts goes by its ending: `.py` with Python (`py -3` or `python` on Windows,
  `python3` on Linux), `.bat` or `.cmd` with cmd (Windows), `.ps1` with PowerShell, `.sh`
  with sh; anything else is started itself.
- If a script exits with anything but 0, the build stops and shows its last output lines;
  they are also kept in `.ctstudio/hooks/post_stage.log` or `post_build.log`. A script has
  ten minutes.
- A `post_stage` script may change the staged files: each build makes those parts again
  from your files first, so the script always starts from the same place.
- CT Studio checks the named script itself, again just before it starts, not what it starts
  or reads. A script inside `.ctstudio` or `build` is refused (the build writes there), and
  on Windows a `.bat` or `.cmd` whose path cmd would split or change (keep its folders
  to letters, digits, spaces, dots, dashes and underscores). Files a `.py` script imports
  from beside it are not checked either.
- Python, sh and PowerShell are taken from the PATH, never from the project folder.
- A `post_build` script that changes the track file makes CT Studio pack it again on the
  next build; CT Studio's check covers the track as it was before the script ran.

## Extra import arguments

`[components.course_model] extra_import_args` passes your own options to the tool that
turns the exported model into a BRRES. They go to the tool this build uses, so set
`backend` to `rszst` or `abmatt` when you use them: if the tool changes, the build stops
and says which arguments that tool cannot take. They are checked before anything is built.

- RiiStudio CLI (`rszst import-brres --help`): write each option's whole name, with a value
  after `=`, for example `extra_import_args = ["--tint=#FF8800", "--no-tristrip"]`. Taken:
  `--tint`, `--auto-transparency`, `--bake-uvs`, `--cull-degenerates`, `--cull-invalid`,
  `--recompute-normals`, `--fuse-vertices`, `--no-tristrip`, `--verbose`.
- ABMatt (`abmatt --help`, the convert words): `no-normals`, `no-colors`, `single-bone`,
  `no-uvs`, and `include` or `exclude` followed by the names of the model's parts (the
  Blender object names as exported, such as `course_water`; material names match nothing),
  for example `extra_import_args = ["no-uvs", "exclude", "course_water,course_fence"]`.
- Refused, with the reason: the model name, mipmaps and captured edits (CT Studio sets
  them), `--scale` and `--brawlbox-scale` (the collision and positions keep Blender's size,
  so scale the course in Blender), `--merge-mats` and `--moonview` (they change the material
  names CT Studio's material settings use), `patch`, `--ai-json` and `--help`, and any
  option given twice.
- Changing them makes the next build make the course model again.

## Your own ABMatt commands

For material changes CT Studio has no setting for, write ABMatt commands in a text file,
`overrides/course_model.abmatt` in the project folder (or name another file with
`post_import_commands`). Each build of the course model runs it with ABMatt after CT
Studio's own material settings, so your lines win. For example:

```text
# make the water see-through and draw both sides of the fence
set material xlu:true for water
set material cullmode:none for fence
```

- One ABMatt command per line, written as on ABMatt's own command line, for the course
  model's materials by name; `#` lines and blank lines are skipped. Saving from Notepad is
  fine.
- If a line fails (a material name that matches nothing, a command ABMatt does not know),
  nothing in the file is applied and the build stops with ABMatt's own sentence about that
  line. A file that changes nothing is fine.
- ABMatt and Wiimms Image Tool must be set up (Settings → Tools), even when RiiStudio CLI
  makes the model: without them the build stops rather than leave your commands out.
- If `post_import_commands` names a file that is missing, or is not UTF-8 text, the build
  stops and says so. Changing the file makes the next build make the course model again.
- Lines that work with another file are refused before anything runs: `save`, `convert`,
  `load`, a line starting with `-` (such as `-b other.brres`) and `... in file ...`. CT
  Studio opens and saves the course model itself; put all your commands in this one file.
- A file a command reads, such as a picture for `add tex0:`, needs its full path with the
  drive letter (`C:/Tracks/road.png`); other paths are looked for in CT Studio's work folder.
- ABMatt's selectors match any part of a name (`for oad` also changes `road`); write
  `^road$` to mean exactly `road`.

## Extra wszst arguments

`[build] extra_wszst_args` adds options to the `wszst create` command that packs your track
file, for options CT Studio has no setting for. For example:

```toml
[build]
extra_wszst_args = ["--rm-aiparam", "--align-u8=32"]
```

CT Studio checks them before a build starts; if one cannot be used, nothing is built and
the build says which and why (Settings → Advanced → This project says it too). The rules:

- Write each option's whole name with two dashes: `--rm-aiparam`, not `--rm` or `-r`
  (`wszst` accepts the start of a name, so a short form could mean an option CT Studio sets).
- An option that takes a value is written with `=`: `--align-u8=32`. A separate `32` would
  be read as one more folder to pack.
- The options must be ones `wszst create` (version 2.42a) knows; `wszst help create` lists
  them.
- Some are CT Studio's to set, so they are refused with the setting to use instead: where
  the file goes (`--dest`, `--DEST`, `--overwrite`, `--update`, `--remove-dest`, `--chdir`),
  `--test`, the compression (`--fast`, `--compr`, `--no-compress`: use Build settings), the
  archive type (`--u8`, `--lzma` and the like: the track file is an SZS), auto-add
  (`--auto-add`, `--autoadd-path`: use Build settings), and options that only print
  information (`--help`, `--version`, `--json` and the like).

- Options CT Studio also refuses: `--esc` and `--number` (they change the file's name),
  `--zero` (it hides wszst's errors), and `--cache`, `--cname`, `--log-cache` (they write
  files outside the build). An argument may not hold a line break or other control character.
- Give an option that names a file its **full path**, such as
  `--tform-script=C:/tracks/scale.txt`: wszst runs in a temporary folder, so a relative path
  would not be found.

Changing the arguments makes the next build pack the track again; a release build uses them
too. Editing a file an option names does not: after changing it,
build with `ctstudio build --force`, or change the arguments. The build log lists the arguments each time they are used.

## When CT Studio cannot read the file

CT Studio leaves the file alone and tells you what is wrong, for example:

> Invalid ctstudio.toml value at 'build.test_compression': expected one of "best", "fast",
> "none"; found "fastest".

Fix that line in a text editor and open the project again.

- **A file from a newer CT Studio** (a higher `schema_version`) opens only in that newer
  version. CT Studio says so instead of guessing.
- **A file from an older CT Studio** is upgraded when it is opened. The file on disk is not
  changed until CT Studio next saves it.

## The project folder

A new project folder contains:

- `ctstudio.toml` — this file.
- `files/` — files you supply yourself, such as `course.kmp`.
- `files/objects/` — files for the objects your course data places (trees, cannons, ...),
  when they are not added from an auto-add library: copy them from the track they come
  from, keeping their folders (`tree_cannon.brres`, `brasd/tree_cannon/tree_cannon.brasd`,
  `effect/tree_cannon/...`). Every build puts them into the track. A part's own file
  (`course.kcl`, `posteffect/...`) does not belong here and stops the build. If the course
  places an object whose files are in neither place, the build lists it as an error: the
  game crashes when it loads such a track.
- `overrides/` — your changes to what CT Studio makes (materials, textures, scripts).
- `build/` — the finished track files.
- `.ctstudio/` — CT Studio's own working files. It is safe to delete; CT Studio makes it
  again.
- `.gitignore` — if you use git, it keeps `build/` and `.ctstudio/` out of it.

CT Studio only creates a project in an empty or new folder. To add a project to a folder
that already has your files in it, use `--force`; your files are left alone. CT Studio never
replaces an existing `ctstudio.toml`.

## Opening a project twice

While CT Studio has a project open, it keeps a small file `.ctstudio/lock` saying so. If
you open the same project in a second CT Studio, the second one opens it **read-only**: it
cannot save and tells you which CT Studio has it open. Close the project in the first one
and open it again.

If CT Studio crashed, the next time you open the project it notices that the CT Studio that
had it open is no longer running and opens it normally. A project on a shared or network
folder that is open on another computer stays read-only until that computer closes it.
If CT Studio insists a project is open somewhere and you are sure it is not, close every
CT Studio and delete `.ctstudio/lock`.
