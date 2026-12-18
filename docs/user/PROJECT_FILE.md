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
| `[build]` `extra_wszst_args` | Reserved; not passed to Wiimms SZS Tools yet (P7-T06). | a list, such as `["--a", "--b"]` |
| `[blender.collections]` `course`, `kcl`, `skybox`, `minimap` | Which Blender collection holds each part. | collection names (`Course`, `KCL`, `Skybox`, empty minimap = make it from the KCL) |
| `[blender]` `export_on_save` | Export the Blender parts each time you save the `.blend` (the card's "Export when the .blend is saved"). Missing means off; CT Studio writes it only when on. | `false`, `true` |
| `[blender.collections]` `reviewed` | Set when you saved the collections in the mapping window; until then it suggests them from your `.blend`. | `true`, `false` |
| `[components.<part>]` `mode` | Whether CT Studio makes the part, copies it from an original track (`template`), or you supply it. | `auto` or `manual`; skybox: `auto`, `template` or `manual`; KMP: `manual` only; post effects: `template` or `manual` |
| `[components.<part>]` `file` | Your own file, when the mode is `manual`. CT Studio's file assignment (drop on a component card, or its More menu → Choose file…) copies it to `files/` under the name the game uses for that part, such as `files/course.kmp` (post-effects: the `files/posteffect/` folder), after checking its type; a different file already there is backed up to `.ctstudio/backups/` first. With "reference in place" it records your file where it is instead. | a path, such as `files/course.kmp` |
| `[components.course_model]` `backend` | Which tool turns the model into a BRRES. | `default`, `rszst`, `abmatt` |
| `[components.course_model.textures."<name>.png"]` `format`, `mipmaps` | Your choice for one texture, instead of CT Studio's. | `CMPR`, `RGB5A3`, `RGBA32`, `RGB565`, `IA8`, `IA4`, `I8`, `I4`, `C4`, `C8`, `C14X2`; mipmaps `0` to `10` |
| `[components.course_model.materials."<name>"]` `transparency`, `cull` | Your choice for one material. | `auto`, `opaque`, `cutout`, `translucent`; cull `front`, `back`, `none` |
| `[components.course_model.materials."<name>"]` `wrap_u`, `wrap_v` | How the material's textures continue past their edge, across (`u`) and down (`v`): repeated, stretched from the last pixel (`clamp`), or mirrored. Missing means `repeat`. If every material using a texture clamps it in both directions, CT Studio recommends no mipmaps for it (smaller pictures for far away), since it never repeats; your own `mipmaps` choice still wins. | `repeat`, `clamp`, `mirror` |
| `[components.minimap]` `source` | Where the minimap shape comes from. | `kcl`, `blender`, `file` |
| `[components.kmp]` `editor` | Which KMP editor CT Studio opens. | `lorenzi`, `kmp_cloud` |
| `[components.posteffect]` `template_track` | The original track whose lighting and effects to copy. | an original track or arena file name |
| `[components.skybox]` `template_track` | The original track whose sky to copy, in `template` mode. | an original track or arena file name |
| `[hooks]` `post_stage`, `post_build` | Reserved; scripts are not run yet (P7-T06). | a path, or empty for none |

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
