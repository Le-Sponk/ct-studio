# Creating and opening projects

CT Studio is under development. Project navigation, dashboard build controls and GUI file
assignment are available for projects with supplied parts. Automatic generation is not ready
yet; supply the required parts using the cards as described below. The command-line build also
remains available.

## New project

Choose New project on the welcome screen, or File → New project… (Ctrl+N).
The wizard asks for a track name and location, an optional Blender file, the original track
or arena to replace, then shows a summary. It shows the project folder before creating it.
A folder with another project or existing files is refused. Finish creates and opens the
project; failures appear on the summary page so you can go back or try again.

## Open a project

Choose Open project on the welcome screen, or File → Open project… (Ctrl+O).
Select the project folder containing `ctstudio.toml`, not the Blender file or a build folder.
Opening and folder checks run in the background. Navigation is disabled until they finish.
If the folder cannot be opened, the explanation appears below the recent list and the project
already open stays open. A project held by another CT Studio opens read-only, marked in the
heading; close it in the other copy before reopening if you need to change it.

## Project overview

Creating or opening a project shows its dashboard: name, project folder and the original track
file it replaces; a read-only project also says why it is
read-only (a writable project needs no line for it).
The first card, Blender source, shows the Blender file (or that none is chosen yet), when the
last export finished and how long Blender took, and each exported part's objects and
triangles ("Not exported yet." before the first export; "Last export not checked yet." until
the status check has read it). If the export record cannot be read, the card says so: Export
now writes it again. Its buttons: Open in Blender starts Blender with the file; Export now
exports every part made in Blender from the saved `.blend` file into the project
(`.ctstudio/exports/`) without building the track — changes not yet saved in Blender are not
included — shown in the build bar like a build ("Export is up to date (nothing changed in
Blender)." when nothing changed since the last export);
Review mapping… opens Project → Blender collections…. A button that is off says why when
you hover it (no project, no Blender file, nothing made in Blender, read-only, or other
work running).

Tick **Export when the .blend is saved** on the same card to export each time you save the
Blender file: 2 seconds after the last save (saving several times in a row exports once),
CT Studio runs the same export as Export now (only the export, never a whole build; Build
test is one click away), and the build bar starts with "The .blend was saved.". A save while a build, an export, a status check, Project details or an "Open in"
runs waits for it and then exports once. Clicking Export now meanwhile exports your saves, so
the waiting export is dropped; a save made after that click is exported again afterwards. Blender's backup copy (`.blend1`) and its temporary save file do not count.
The choice is saved in this project's file (`[blender] export_on_save`), so each project has
its own (it is written only when ticked); it is off in projects made before it existed, and it cannot be changed while other
work runs or in a read-only project (a read-only project never exports on save). It exports
only: it does not build the track, as building from the export comes later.
The eight part cards show each part's mode, status icon and text, and a short explanation. Hover a
card to read all its reasons; these are also available to screen readers. Statuses are checked
in the background; a line above the buttons shows while checking and stays only when there
is something to say, such as a part that could not be checked. Refresh statuses checks again
without changing project files. An error
keeps the last checked statuses visible, so they may be out of date until a refresh succeeds.
During a build the last checked statuses stay visible and refresh is disabled until it ends.

CT Studio notices when files of an open project change outside it, for example a made part
edited in BrawlCrate or the Blender file saved: the statuses are checked again on their own
within about two seconds, and a part CT Studio made that was changed elsewhere shows "edited
outside CT Studio". CT Studio's own working files, finished tracks and Blender's backup copies
(`.blend1`) do not trigger a check. A Blender file or supplied file kept outside the project
folder is watched too, and if its drive is unplugged and plugged back in, the statuses are
checked each time and watching carries on. Changes made during a build show when the build's
own check runs. If changes can no longer be noticed (for example the project folder was
deleted or moved), a message under the status line says so; press Refresh statuses after
changing files, which also tries watching again.

Copy project folder and each card's More (…) → Copy path copy a path without opening or
changing it. An automatically generated part's path is its planned output and may not exist
until built. A supplied part uses the chosen file. Objects has no single file to copy; Track
info copies the project manifest path. Copying remains available in read-only projects.

View → Recent projects (Ctrl+H) returns to the welcome list without closing the current project.
View → Project dashboard (Ctrl+D) returns to it. Tab reaches the available mode, copy and More controls; the
dashboard scrolls to focused controls in a small window. The three project actions sit on one
row when the window is wide enough and move to two rows when it is not (a narrow window or
larger desktop fonts), so their labels are never cut. Component mode text
and its Change mode button also use separate rows to keep complete labels within each card.
File → New/Open remain available while idle.
Navigation errors and history-save problems stay visible on the welcome screen; a project that
opened successfully remains open, and its dashboard is still available from View.

Project details can edit the slot and source; component cards can change supported modes as
described below. Open in Blender, Open folder, building and using your own file for a part are
described below; Open in… for a part's file is described in
[Opening part files in editors](OPEN_IN.md). Every setting is described in
[Settings](SETTINGS.md). Automatic generation is still under development.

## Long paths

A folder or file path that is too long for its line (the dashboard's Project folder and
Blender source, the new-project wizard's folder) is shortened in the middle, for example
`C:\Users\…\course.kcl`. Hover over it to see the whole path, or right-click it and choose
Copy path.

## Building from the dashboard

In the build bar pinned along the bottom of a writable project's dashboard (it stays on screen
while the cards scroll), choose Build test (Ctrl+B) or Build release
(Ctrl+Shift+B). Release builds fail on validation errors. Every build stops when the track
places objects whose files it lacks, because the game would crash on it; the Issues panel
names the files. `build/<slot>.szs` is still written so you can look inside it; do not play
it. A successful test build is still not proof that a track is playable. The existing
manual-mode builder still needs the project's supplied files and required tools. Missing inputs
or tools produce an explanation and a next step.

The progress bar starts with planning, then counts processed steps; unchanged/skipped steps
count too. A full bar is not a success message: the last result appears only after the build
worker has finished. Each part's separate Build label reports working, done, unchanged, failed,
cancelled or not run. Its checked status and explanation remain visible during the build;
"done" describes that build step, not a new status check. Statuses are checked again afterwards.

Cancel build (Esc while on the dashboard) requests cancellation. Wait for it to stop; pressing
Cancel does not release the project lock or make another build safe to start. Starting another
build, editing, opening a different project and launching Blender/folders are disabled while
it runs. Read-only projects and projects being checked or edited cannot start builds.

Build warnings/errors are separate from status-check and launch notices. The last result shows
the actual outcome and duration. When the track was made but the check found errors, it says
"Build finished" with the number of errors and points to Issues instead of "Build succeeded":
the game may not load that track yet. Hover the result for the full build-log path, or an
explanation when no log was written. Screen readers receive these details too. When a failed
build has technical details (a tool's own output, or what went wrong inside CT Studio), Copy
details under the message copies the message and those details together, ready to paste into a
bug report; the details are not shown on screen. After correcting a problem, wait for the status
check to finish and choose Build again. A new build clears the previous run's messages and
transient card progress; it keeps your choice to show or hide the live log.

You may view the recent-project list and return with View → Project dashboard without losing
the running build. If closing must wait for a build, the dashboard stays visible with a stopping
message; wait and close again. The project remains locked until its worker has stopped.

## Reading live build output

Show build log, just above the build buttons, reveals the current build's messages. The panel
starts collapsed and keeps collecting while hidden; hiding it never stops a build. Tab reaches
the toggle, Space opens/closes it, and the next Tab reaches the populated output list. Use the
arrow keys, Home and End to read the list; Tab continues to the available build/cancel buttons.
The dashboard scrolls to keyboard-focused controls in a small window. While a build runs, a
small window also scrolls the dashboard down to keep the newest output, the build bar and the
final result in view. Scroll the dashboard up to read the cards without being pulled back;
scroll back to the bottom (or start another build) to follow again.

An export alone (Export now, or a save of the `.blend`) keeps the last build's messages in
the log and its results on the cards ("Build: failed" stays on a card until the next build),
so a save right after a failed build does not hide the failure. After a build, the first
export adds a line saying the build's output above is kept; the exports' own messages follow. Build test or Build release starts
the log and the cards' build results afresh.

New output follows the bottom only while you are at the end. Scroll upwards to read older
messages without being pulled back; return to the end to follow again. The view retains at
most the newest 20,000 physical lines and 2,000,000 message characters. Messages are capped at
4,096 characters and step names at 128, with an ellipsis marking shortened text. The caption
reports earlier lines omitted from this view. Scroll horizontally inside the list for wide
retained lines; the dashboard itself does not widen. The existing full on-disk log is unchanged
and its location remains in the build result's details (or the result explains why none exists).

Finishing, failing, cancelling or returning from Recent projects keeps the output available.
An accepted new build starts a fresh log but keeps your expanded/collapsed choice; a changed
project binding clears and collapses it. Messages from an old or mismatched run are ignored.
Output is literal text, not a terminal or a source of executable commands.

Each tool a build step starts gets its own bold "Ran:" line, written by CT Studio when it
starts the tool (never read from the tool's output). With that line selected in the log list,
Copy command copies the exact command: press Ctrl+Shift+C while the list has keyboard focus
(click the list or Tab to it first), or right-click the line → Copy command. Ctrl+C still copies
the line as shown. If newer output pushes the line you right-clicked out of the log while the
menu is open, Copy command turns off rather than copying a different command.
Ordinary output never offers Copy command, even when it looks like a command. On Windows the
copied text is a command line for PowerShell (type `& ` before pasting) or for programs that
start tools directly; it is not escaped for the old Command Prompt (cmd.exe), where `%` and
unquoted `& ^ | < >` change its meaning. On Linux and macOS it is POSIX shell quoting. Values a
step marks sensitive read `<redacted>`. A command too long for the list cannot be copied there;
its tooltip points to the full build log on disk.

## Editing project details

On a writable project's dashboard, choose Project details… after the status check finishes.
Select the original track or arena to replace, and type or choose the full path of an existing
`.blend` file. Clear source removes the reference, not the file. You can leave it empty when
supplying track parts manually. Save applies both choices; Cancel or Escape discards the draft.

Reading, checking and saving run in the background. While work is in progress, fields and
Save/Cancel are disabled; wait for it to finish before closing. Other project navigation is
blocked while details are open, keeping the project's write lock. Read-only projects and a
running build cannot edit details. A save failure keeps the dialog open and the old project
settings in use, so you can correct the source or cancel.

Before saving, CT Studio checks that the project file and its in-memory settings still match
what the dialog loaded. If another editor changed the file, it refuses to replace it: cancel,
close/reopen the project, then try again. Each changed save keeps the original exact file beside
`ctstudio.toml` as a timestamped `.bak` and writes the new file atomically. Unknown settings are
preserved, but TOML comments/formatting are not; the backup retains them. Saving unchanged
choices does not rewrite or back up the file. The dashboard then updates and checks statuses again.

The file is checked again after the replacement has been prepared. If an external edit is found
then, saving stops and leaves that edit in place. Other editors do not obey CT Studio's lock:
there is still a very small gap between this final check and replacement that cannot be locked
across unrelated apps. Avoid editing `ctstudio.toml` elsewhere while pressing Save.

## Choosing the Blender collections

Choose Project → Blender collections… to say which collection in your `.blend` holds each
part of the track: the collision, the course model, the skybox and the minimap. It is
available when Project details is (a writable project, statuses checked, no build running) and
needs a Blender source chosen in Project details.

CT Studio first asks Blender what is in the `.blend` ("Asking Blender what is in the .blend…");
this uses the Blender path from Settings → Tools when one is set and can take a few seconds.
Cancel or Escape stops Blender; the window closes as soon as it has stopped. Then each part
lists every collection with its counts, for example "KCL — 5 meshes, 5 selectable, 5 flagged":
selectable meshes are the ones an export takes (not hidden, selection not turned off), and
flagged meshes have a KCL flag in their name and go into the collision. Counts include child
collections, written "Props (in Course)". A collection with nothing selectable is marked
"(nothing an export can select)". The skybox and minimap can be "(none)": the minimap is then
made from the collision.

Until you have saved a choice, CT Studio's suggestion is selected; afterwards, your saved
choice is. A saved collection the `.blend` no longer has is shown as "Name (not in the .blend)"
and must be replaced before saving. Under the choices, notes for the current choice explain
what an export would leave out or add ("Warning: …" or "Note: …"), for example meshes without
a KCL flag in the collision collection, or a chosen collection that contains another one.

Save writes the choice into the project file, with the same backup and outside-edit checks as
project details. While saving, the window cannot be closed. Save is off for a read-only
project and while a build runs. If Blender, the settings file or the project cannot be read,
the window says what went wrong and what to do next; close it, fix that, and open it again.

## Choosing course texture formats

Choose Project → Course textures… to see every picture the course model's last Blender export
wrote, with CT Studio's recommendation for each: a texture format (how the Wii stores it;
CMPR is the smallest for colour pictures, RGBA32 keeps every colour but is 8 times larger)
and a mipmap count (smaller copies the Wii shows from far away). It is available when
Project details is. Before the first export, or when the course model is your own file
(manual mode), the window says so and lists nothing.

Each row shows a small picture, the size, the transparency (None, Cut-out or See-through),
the recommendation, the format and mipmaps that will be used, the estimated size in the track
file, and any note (a picture that is not a power of two or larger than 1024 pixels, one that
cannot be read, or a format CT Studio cannot make). Double-click a format or mipmap count to
change it; the format list shows each format's estimated size. To change several textures at
once, select their rows, choose a format and/or a mipmap count under the table ("Keep" leaves
that value as it is) and press Apply (or Enter in those boxes). Reset to recommended forgets your choices for the
selected rows. Your own choices are shown in bold. Show lists all textures, only the ones you
changed, or only those with a note. Under the table, the total estimated size warns when the
textures together are very large.

Save writes only your own choices into the project file
(`[components.course_model.textures]`), with the same backup and outside-edit checks as
project details; Save is off until something changed, and Enter never saves (press Save).
Cancel, Escape or closing the window with changes you have not saved asks first: Discard
forgets them, Cancel keeps the window open with them. The next build of the course model
(auto mode) uses your choices.

## Choosing course material settings

Project → Course materials… lists each material of the course model's last Blender export
and how it is drawn. It is available when Project details is. Before the first export, or
when the course model is your own file (manual mode), the window says so and lists nothing.

Each row shows the material's name, its pictures, and four settings you can change:
See-through (Solid, Cut-out or See-through), Sides drawn (Front, Back or Both), and Wrap
across and Wrap down (what its pictures do past their edges: Repeat, Mirror or Stretch
edge). "Auto" is CT Studio's choice, and the list says what it gives; for See-through it
follows the material's pictures. Double-click a setting to choose from its list. Filter and
LOD bias are read from the last build and cannot be changed here. Notes say what to watch
for, for example that see-through materials can show through each other in the wrong order.
Cut-out is built as solid for now: its clear pixels are not clear in the game yet. Your own
choices are shown in bold; Reset to auto forgets them for the selected rows. Hover a value
to see where it comes from.

Save writes only your own choices into the project file
(`[components.course_model.materials]`), with the same backup and outside-edit checks as
project details; Save is off until something changed, and Enter never saves. Settings
saved for materials the export no longer has are kept and listed under the table. Closing
with changes you have not saved asks first, as in the Textures window. The next build of
the course model uses your choices. Materials whose BrawlCrate or RiiStudio edits are kept
show as kept; see [Keeping or discarding an outside edit](#keeping-or-discarding-an-outside-edit)
for Keep & capture and Forget kept edits.

## Opening Blender and component folders

Open in Blender starts Blender with the project's source file. It needs a writable project
with a Blender source chosen in Project details, and uses the Blender path from Settings →
Tools when one is set. CT Studio only knows that Blender was started (it shows the process
number and any warning); it cannot tell whether Blender finished opening the file.

Each card's More (…) menu → Open folder asks your system's file manager to show that part's
folder. A generated part opens the folder it will be built into, even before the file exists;
the folder itself must already exist, and CT Studio never creates it. Objects has no single
folder. Open folder also works in read-only projects.

Both run in the background. While one is starting, the dashboard shows a progress bar, other
launch, edit and refresh controls are disabled, and switching or closing the project waits
until it finishes; copying paths still works. The result, or an explanation with a next step,
stays below the project details until the next launch, even after statuses are rechecked.
If no window appears, open the folder shown in the message yourself.

## Changing a component mode

After statuses finish checking, choose Change mode… on a component card, or use its More (…)
menu → Mode → the mode you want. The menu selects a draft, not a saved change. Only modes
supported by that component are listed. Parts with only one mode have no mode control.

The dialog explains the available choices: auto asks CT Studio to make the part from project
sources/settings, manual uses a supplied file or folder, and template uses the configured
original-track template. Save applies the choice; Cancel or Escape leaves it unchanged.
The mode checkmark and card stay at the last saved choice until Save succeeds.

Changing a mode never chooses, copies or deletes a file, nor clears inactive settings. Existing
manual references and template choices are retained when switching away and back. Switching to
manual without a supplied file will show that the part is missing until you give it one (see
"Using your own file for a part").

Loading and saving run in the background with the same backups and external-edit protection
as project details. Read-only, checking and building projects cannot change modes. While a
mode dialog is open, project navigation is blocked; while its worker is active, Save, Cancel
and closing are disabled/refused. Wait for it to finish. A failure keeps the old project and
card statuses visible with an explanation. A successful save refreshes modes, paths and statuses.

More → Copy path is a card's one way to copy its path (hover it for the path it copies): it
does not open or validate the target, which may not exist yet, and remains available in
read-only projects.

## Using your own file for a part

Course model, Collision, Minimap, Skybox, Course data and Post-effects can use a file you
supply (a folder for Post-effects). Drag one file or folder from your file manager onto the
part's card, or use the card's More (…) menu:

- Choose file… (Choose folder… for Post-effects) copies it into the project's `files` folder
  under the name the game uses (such as `files/course.kcl`) and uses that copy.
- Reference file in place… uses it where it is and copies nothing, so keep it there.

The card's status then says which file the part uses ("using files/course.kcl"; for a file
outside the project its name comes first, then its folder: "using mine.kcl in D:\Tracks"),
and a note below it says only what was just done: "Copied from mine.kcl.", "Kept where it is (not
copied)." or, for a file outside the project, "Kept where it is, outside the project (not
copied)." (hover it for the full path).

A drop is always a copy: holding Shift (move) in your file manager does not move or delete the
original. CT Studio first checks that it is the right kind of file for that part; a wrong file is
refused with an explanation on the card and nothing changes. A different copy already in `files`
is backed up to `.ctstudio/backups/` first; the card names that backup (hover for the full path,
and the note's text can be selected and copied). An identical copy is left alone.
The part's mode becomes manual and ctstudio.toml is saved with its usual backup; statuses are
then checked again. Dropping several files, a web link or anything that is not a file on this
computer is explained on the card and does nothing.

It runs in the background like Open folder: while it runs the card says so, other edit, launch,
refresh and build controls wait, and switching or closing the project waits until it finishes.
It is not available in read-only projects or while statuses are checked, a build runs, or a
dialog is open. The note stays on that card while other cards change, and goes when that
card's own part changes (another file, another mode) or a project is opened, the same one
again included.

## Keeping or discarding an outside edit

When a generated part's file changes in another program, its card shows "Edited outside
CT Studio" with Lock as manual and Discard… choices. This normally appears within about two
seconds while the project is open and its folders can be watched; wait for the status check
to finish before choosing. These choices are for generated outputs, not for parts already
using manual mode. If watching reports a problem, press Refresh statuses after changing files;
this checks the cards and tries watching again. Automatic generation is still not ready yet:
these controls handle existing generated outputs, not a promise that generators are available.

To keep the change, choose Lock as manual. CT Studio makes an exact copy of the changed file
(or folder) in `files/` under the game's filename, switches this part to manual and saves
`ctstudio.toml`. Later builds use that supplied copy rather than regenerating the part.
A different copy already in `files/` is backed up in `.ctstudio/backups/` before replacement;
an identical copy is kept. The manifest save has its usual timestamped backup too.
The card reports "Locked as manual (Collision): your edited file is kept as it is." (with that
part's name) plus any previous-copy backup; its status names the file now used.

To stop using the outside edit, choose Discard…. A native confirmation titled "Discard outside
edit?" asks whether to move the changed file or folder to a backup. Cancel is the default;
confirm with Discard only if you want the next build to remake the part. CT Studio moves the
changed output into `.ctstudio/backups/<UTC time>/`, keeping its project-relative path, and
removes it from `.ctstudio/stage/`. The backup keeps your edit; the card then reports the
missing output. Discard does not start a build or regenerate anything immediately. The next
build will remake the output when its generator is available and its inputs are ready.
Cancel changes nothing: no file is moved, no backup is made and no setting changes.

Use Tab to reach Lock as manual or Discard… and Space to activate the focused button.
In the Discard confirmation, Escape chooses Cancel; Enter also keeps the default Cancel
unless you explicitly select Discard. The dashboard scrolls to keyboard-focused controls.
For the course model there is a third way: keep only the material edits, so the model is
still made from your Blender export and the edits are put back on every build. Choose Keep
material edits… on the Course model card (or open Project → Course materials…) and choose
Keep & capture (it is on once the built course model
was changed outside CT Studio; save or cancel your choices there first), or run
`ctstudio capture` in the project folder while CT Studio is closed. It lists the materials it
kept and what changed in each (for example "road: which faces are drawn"), and saves them in
`overrides/captured/course_model/` (`CAPTURED.txt` lists them). Both need RiiStudio CLI
(Settings → Tools). A material whose only change is its lighting colours is left out,
because saving in ABMatt rewrites those in every material; name it with
`--material NAME` (the command only) to keep it. Build again to use the kept edits; material
rules leave those materials alone, and the build's notes say which of your settings were skipped. Project → Course materials… shows
those materials as kept (their settings cannot be changed there). To let your material
settings apply to one again, select it and choose Forget kept edits, or run
`ctstudio forget --material NAME` while CT Studio is closed: its kept edit is moved aside as
a backup and taken off the list, and the next build uses your settings. Kept edits for a
material your export no longer has are listed under the table, with Forget those. Forget is
off while you have unsaved choices in the window: save or cancel them first.

The choices are disabled in a read-only project, while statuses are being checked, during a
build, while an edit dialog is open, or while another launch or file request is running.
During your request the card says "Locking as manual…" or "Backing up outside edit…" and
shows progress; other edit, launch, refresh and build controls are disabled. Switching or
closing the project must wait. CT Studio keeps the project lock until the worker has
finished and been joined, not merely until a button returns or an error appears.
Each card has its own activity and outcome; a result for one part is not a result for another.
The outcome stays visible after the edited warning disappears. Hover it for the full text
and backup paths; screen readers receive those details too.

An action or startup failure does not mean rollback: the request may already have changed
files. CT Studio reloads the actual saved project after the worker finishes, rather than
assuming the old settings are still correct. If it reports "Saved project reloaded; changes
may have finished", check this card before trying again. If the file or project changed
before the choice could run, the request can be refused; refresh, or reopen as instructed.
Choices approved for an old project or an out-of-date card are not applied to a new one.

If "The saved project could not be read" appears, or changed project settings cannot safely
be shown, CT Studio protects the project as read-only while keeping its lock. Do not keep
retrying writes from this view. Follow "Close CT Studio and reopen this project before
editing" to load fresh saved state; check its cards and any backup before trying again.
Closing may still ask you to wait if background work has not stopped.

Linux desktop appearance is not verified; automated checks and local Windows screenshots
do not establish how these controls look on a Linux desktop.

## Finding and fixing issues

Every build checks the finished track (Wiimm's `wszst check`, plus CT Studio's own checks) and
keeps the results in `.ctstudio/issues.json`. The Issues panel below the cards shows the last
check's results whenever the project opens, after Refresh and after every build. Findings are
grouped by the part they are about, in card order, with "Whole track" last for anything about
the track as a whole; each group says how many errors, warnings, hints and notes it has, and
within it errors come first.

Select a finding to see, below the list, its next step, the file it is about and which part it
belongs to. "Open help page" opens that part's page on the Custom Mario Kart wiki in your
browser. Saved links are limited to HTTPS pages on `mkwiiki.org`; an invalid link falls back
to the part's known help page, or disables the button if there is none. Click a finding, or
press Enter on it, to scroll to that part's card and put the keyboard focus on it. "Copy
report" copies every finding, with next steps, files and help
pages, as text you can paste into a forum post or bug report.

Before the first build the panel says the track has not been checked yet. If the saved results
cannot be read it says so; build again to check the track afresh. If a status check fails, the
last results stay on screen.

## Recent projects

Successfully created or opened folders are saved in this computer's `settings.json`, newest
first, up to ten distinct folders. The list survives restarting CT Studio.
Select an entry and choose Open selected (or activate it with Enter/double-click).
Missing folders are marked Missing folder and cannot be opened from the list. They are not
silently removed: reconnect the drive and restart, or use Open to select the folder again.
Remove from list forgets only the entry; it never deletes the project or its files.

Settings saves preserve other settings and keep a backup of the previous file. If the settings
file or recent list is damaged or from a newer version, CT Studio reports it and will not
replace it. New and Open still work, but history cannot be saved until you fix that file.

Closing the app releases its project lock. If background work has not stopped yet, the window
stays open and asks you to wait and close again, rather than abandoning that work.

## Unexpected errors

Problems CT Studio expects (a tool that fails, a file it cannot read) are explained where
they happen, with Copy details when there is more to know. If something goes wrong that CT
Studio did not expect, it writes the error to its log (`ctstudio.log`) and shows one
"Unexpected error" window with the technical details and Copy details; close it and carry on.
This includes an error in work CT Studio does in the background; its window appears in the
main window.
Another unexpected error while that window is open is logged only. If anything then looks
wrong, save your work and restart CT Studio.
