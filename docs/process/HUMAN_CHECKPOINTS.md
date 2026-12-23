# Human checkpoints

The human tests only what automation cannot: the real game, real tracks, real Windows habits, taste.
Before requesting a checkpoint the agent must: pass the phase review, write exact instructions
(copy-pasteable commands) into the "Needs human — BLOCKING" section of STATUS.md, and continue with
unblocked tasks while waiting. The human replies by pasting the feedback template (bottom) into
STATUS.md under "Human checkpoint results" (or into the chat); the agent turns each issue into a task ID.

---

## HC0 — Kick-off decisions (≈10 min, end of Phase 0)
Agent provides: spike summary (1 page), any Dockerfile changes needed, recommendations.
**The live question list, with the agent's recommendation and what each one blocks, is in
STATUS.md "Needs human — BLOCKING".** The six standing questions are:
1. Licence GPL-3.0-or-later OK? (Name settled before Phase 0 ended: ADR-015, CT Studio.)
2. Is the repo on GitHub with Actions enabled (needed for Windows CI)? Can the agent push?
3. Is the repo folder bind-mounted so the human can run the GUI on the Linux Mint host?
4. Will you provide real track files in `local_fixtures/` (optional but valuable)? Which?
5. Windows machine available for HC2/HC4? Do you use BrawlCrate natively or via Wine?
6. Approve BRRES backend recommendation and any scope changes from spikes.

## HC1 — Manual-mode MVP (≈15 min, end of Phase 5)

### Running it on the Mint host
Use a **fresh clone** of the pushed repo; there is nothing to share with the agent's machine.

One-time prerequisite — `uv` (not in Mint's repositories by default; official installer from
docs.astral.sh/uv, installs to `~/.local/bin`):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
# then open a new terminal so ~/.local/bin is on PATH, and check:
uv --version
```

uv downloads the project's Python itself. Besides `git`, Linux needs one system library for
Qt's windows (Qt 6.5+; Mint does not install it by default — CT Studio names it if missing):

```bash
sudo apt install libxcb-cursor0
```

If szs.wiimm.de is down, the bootstrap fetches the Internet Archive's copy of Wiimm's tools
and accepts it only when its SHA-256 matches the pinned one (docs/reference/TOOLS.md).

```bash
git clone https://github.com/Le-Sponk/ct-studio.git ~/ct-studio   # or: git pull in an existing clone
cd ~/ct-studio
git submodule update --init
uv run python scripts/bootstrap_tools.py        # Linux tools into .tools/ (gitignored)
uv sync
uv run ctstudio
```

`.tools/`, `.venv/`, `spikes/out/` and `tests/fixtures/generated/` are machine-local and
gitignored, so a clone never inherits another machine's binaries or paths.

#### Container-only workarounds (only if the old Docker workspace is used again)
Development moved to a native Windows machine (P0-T13); these apply **only** when running the
host against the Hermes Docker container's shared workspace
(`~/.hermes/sandboxes/docker/default/workspace/ct-studio`), never to a fresh clone:
- The container and the host would share one `.venv/`, built for the container's Python/libc.
  Point the host at its own environment: `export UV_PROJECT_ENVIRONMENT=~/.venvs/ctstudio-host`
  before `uv sync` / `uv run`.
- Files written by the container as root must be `chown`ed to uid 1000 at the end of each agent
  session; if git reports `Permission denied` on `.git/index`, run
  `sudo chown -R "$USER:$USER" <that workspace>`.

### The checkpoint itself
1. In the fresh clone: `uv sync` then `uv run ctstudio`.
2. First launch: open Settings → Tools; confirm Wiimms tools are detected (point to them if not).
3. New project → choose a folder → skip the `.blend` → pick a slot.
4. Assign existing files from one of your tracks (course_model.brres, course.kcl, course.kmp,
   map_model.brres, vrcorn_model.brres, posteffect folder) by drag & drop.
5. Build test SZS. Check the Issues panel makes sense.
6. Put the SZS in your usual test setup (Wheel Wizard, extracted game, Riivolution) and race one lap.
7. Auto-add real-data check: configure the library you built from your own `Race/Course/`, then run
   the `realdata` auto-add test documented by P4-T05. Build a KMP that references at least one object
   not staged manually and confirm it is inserted. Temporarily disable the library and confirm the
   build reports an error naming the missing object(s) and their files (a track without them
   crashes the game), rather than succeeding silently; files put in the project's
   `files/objects/` folder are packed instead.
8. Try "Open in…" for the BRRES and the KMP. Edit and save something in an editor; confirm the card
   notices and the choices make sense. In Settings → Editors…, change an order, add one of your own
   editors and, on Linux, choose a Wine prefix; confirm the next Open in… uses them, that each
   choice starts one editor with one file, and that CT Studio only says the editor was started
   ([docs/user/OPEN_IN.md](../user/OPEN_IN.md)).
9. From S7 (P0-T10), these are the editor behaviours only you can settle, on your own machines.
   **Native Windows is the reference for the Windows editors** (ADR-019), so these answers replace
   the Wine-derived rows in TOOLS.md rather than supplementing them:
   - **Native Windows**: does launching each editor with a file path behave as it does under Wine,
     and does a file-association / double-click launch differ from CT Studio's argv launch?
   - **Non-ASCII paths** (accents, kana) for all four Windows editors — only spaces were tested.
     RiiStudio is the likely failure: it handles paths as narrow `std::string`.
   - **Save behaviour** in Lorenzi's editor and BrawlCrate: does saving rewrite in place, write a
     temp file and rename, or leave a backup? P5-T06's change detection depends on the answer.
   - Whether BrawlCrate's model preview works at all in your setup (native, or Wine with a real GPU).
10. Look through the end-to-end pictures and the agent's notes in
    [docs/reviews/P5_T09_SCREENSHOTS.md](../reviews/P5_T09_SCREENSHOTS.md) (made by
    `uv run pytest tests/gui/test_end_to_end.py tests/gui/test_end_to_end_open_in.py` into
    `tests/artifacts/screens/`, also on the Mint host for Ubuntu fonts); say which notes you
    agree with and what they missed.
Report: anything confusing, slow, ugly, or wrong; screenshots welcome.

## HC2 — Course model automation (≈25 min, end of Phase 7)
1. New project from a real `.blend` (or the fixture if you prefer); review the collection mapping.
2. Build & race: textures correct? transparency (fences, water) correct? any Harry Potter effect?
   performance/slowdown compared with your usual BrawlCrate/RiiStudio import?
   Expected for now (P7-GATE review): a Cut-out material (a fence with hard-edged holes) is
   built as solid, so its holes show as solid colour; P8-T09 adds the alpha test. Note how it
   looks in Dolphin so P8-T09 can be checked against it.
3. Textures page: do the recommended formats match what you would choose? Change one; rebuild; check.
4. Materials page: set a material to double-sided/cutout; rebuild; check in game.
5. Open `course_model.brres` in **BrawlCrate** (Windows or Wine), change a material setting you care
   about (e.g. transparency/blend/shader), save. In CT Studio choose "Keep & capture".
   From P7-T08: start it from the Course model card (More (…) → Open in… → BrawlCrate). Does
   BrawlCrate open the file (on Linux: through Wine, with your prefix)? Does the choice window
   say "Edit and save it in BrawlCrate or RiiStudio…"? After saving, does the card show
   "Edited outside CT Studio" with Keep material edits…, and does that button open
   Project → Course materials…, where Keep & capture is on? Repeat once with RiiStudio.
   Keyboard (moved from HC1, 2026-12-23; offscreen tests cannot press Alt shortcuts): in
   Project → Course materials…, Alt+K presses Keep & capture, Alt+F Forget kept edits, and
   Alt+T Forget those (shown only when kept edits belong to materials the model no longer has).
6. Change something in Blender (move a mesh), save — auto-rebuild — confirm your BrawlCrate edit
   survived in game.
   **From S4 (P0-T07), these are the specific unknowns this step exists to settle.** The spike
   proved the capture mechanism (`rszst dump-presets` → `--preset-path`) on a 4-material synthetic
   model, covering xlu, blend mode, cull mode and one SRT0. Still unverified, so test them here:
   - a **TEV stage / shader** edit, an **indirect texture**, a **multi-layer** material, a
     **PAT0 or CLR0** animation, and **LightSet/FogSet** indices — does the preset carry each?
   - does a **BrawlCrate-saved** BRRES re-import into rszst at all? S3b found rszst rejects
     ABMatt output (`Invalid quantization for normal data: U16`); if BrawlCrate output hits the
     same wall, capture must move to *before* the edit and ARCHITECTURE §8 changes materially.
   - **Renamed material → visible warning (explicit test item).** Capture an edit on a material,
     rename that material in Blender, rebuild. **Pass** only if CT Studio shows a warning that
     names the old material, says its captured preset was not applied, and says what to do
     (rename back, or re-capture / discard). **Fail** if the build succeeds silently. rszst
     itself skips the orphaned preset at exit 0 with no message (S4, re-measured on Windows in
     P0-T13), so this warning exists only if P7-T07 implemented the preset-name diff.
   - real material counts and timings, versus the spike's four.
7. Windows spot check: install/run from the repo on Windows (`uv sync`, `uv run ctstudio`) and
   repeat steps 1–2 briefly.

## HC3 — Full workflow (≈30 min, end of Phase 10)
1. From a `.blend` with collision: build; open the Preview — are KCL colours/flags as expected?
2. Minimap: race — is the minimap aligned and shaped correctly?
3. KMP: start from "Starter KMP" or your own; click "Edit KMP"; place/change checkpoints in the
   editor; save; confirm the checklist updates.
4. Build & race a full 3-lap race: lap counting, respawns, item boxes/objects (if game files set up).
5. Is anything still forcing you to leave the app that shouldn't?
6. From S8 (P0-T11), these can only be answered on your own game copy:
   - Does the built SZS actually load once installed into the extracted game folder? A `Booting
     from disc:` log line proves the disc mounted, **not** that your track is in it.
   - If CT Studio offers the Riivolution route: does the patched slot really appear in-game?
     Dolphin boots a broken patch exit 0 in silence, so this is the only way to know.
   - How long does the one-time `dolphin-tool extract` take, and how much disk does the extracted
     game use on your machine? (The synthetic S8 fixture proves nothing about size.)
   - Do you use MKW-SP? If so, is "My Stuff" the route you would actually want CT Studio to target,
     which would make it worth revisiting as automation rather than a manual note?

## HC4 — Installable release (≈30 min, end of Phase 12)
1. Install the packaged app on Windows and on Linux Mint (from CI artefacts) on a profile without
   the dev environment.
2. Walk through the first-run wizard as a beginner would. Note every moment of confusion.
3. Create a track project from scratch and get to racing in Dolphin with "Build & launch".
4. Try one veteran action: a post-import ABMatt command file or a custom tool in "Open in…".
5. Record cold-start time and whether anything felt slow.

---

## Feedback template
```
HC#: 
Date / OS / tool versions (if relevant):
Overall: works | mostly works | blocked
Issues:
- [severity: blocker|major|minor|polish] what I did → what happened → what I expected (screenshot?)
- ...
Wishes / ideas (not bugs):
- ...
Answers to questions:
- ...
```
