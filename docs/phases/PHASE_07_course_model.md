# Phase 7 — Course model pipeline

**Goal:** milestone M2 — saving in Blender rebuilds `course_model.brres` with sensible texture
formats and material settings, and never loses edits made in BrawlCrate/RiiStudio.
**Read first:** SPIKES.md §S3/§S4, ADR-004, ADR-012, MKW_DOMAIN.md (textures, transparency).
**Exit:** fixture end-to-end auto build passes `wszst check`; captured edits survive regeneration;
HC2 passed.

### [x] P7-T01 — BrresBackend interface + default implementation
`core/pipelines/brres_backend.py` (Protocol) with: `import_model(src, dest, model_name, options)`,
`inspect(brres) -> ModelInfo` (materials; textures with format, size, mipmaps; polygon/facepoint stats
if available), `apply_material_settings(brres, settings)`, `set_texture_formats(brres, specs)`,
`capture_material_state(brres, dest_dir)`, `reapply_material_state(brres, src_dir)`.
Implement the default backend chosen in S3 fully; implement the fallback backend for
`import_model` + `inspect` at minimum. Backend selection per platform from ADR-004.
**From S3b (P0-T06b), already measured — see [SPIKES.md §S3b](../dev/SPIKES.md#s3b-fixture-bake-off-and-backend-decision-p0-t06b):**
- Direction is fixed on **both** platforms: **rszst imports, ABMatt post-processes**.
  rszst cannot read an ABMatt BRRES at all (exit 255, `Invalid quantization for normal
  data: U16`), so never feed one to the other in that order.
- `set_texture_formats` is **unsupported on ABMatt** — `set tex0 format:` exits 0 and
  silently changes nothing. It must raise the typed "not supported by this backend"
  error rather than appear to work; per-texture formats come from import options.
  (Superseded by P7-T01d: the ABMatt backend uses the Wiimm route of P7-T01c, not `set tex0`.)
- The ABMatt implementation must **stage the DAE under the target model name** (the MDL0
  name comes from the source filename stem, there is no flag) and must use a **command
  file** (`-f`), because `-c` mangles multi-word commands.
- rszst's `--mipmaps` needs `--min-mip` lowered to have any effect; the two backends'
  default mipmap counts differ (1 vs 3), so set it explicitly instead of inheriting.
- ABMatt must stay viable standalone: Linux rszst is a source build with an unresolved
  licence, and ABMatt alone converts, packs and passes `wszst check`.
**Acceptance:** integration tests for each method on the fixture; unsupported operations raise a typed
error that the GUI can explain ("not supported by ABMatt backend — switch backend or open in …").
Split (2026-12-13, more than one reviewable change: an interface, a model reader, two backends
and a texture-format route that is not measured yet). Each leaf is its own tested commit.
Interface change, decided by the agent from ADR-012/S4: captured edits are reapplied **while
importing** (`ImportOptions.material_state`, rszst `--preset-path`), so there is no separate
`reapply_material_state(brres, src_dir)` call: no tool reapplies presets onto a finished model,
and ABMatt's paste (the only route that does) is rejected by ADR-012. Measured for the split
(2026-12-13, rszst 5.11.5 / ABMatt 1.3.2): rszst still reads an rszst model that ABMatt only
**edited** (materials, cull, xlu), so the default backend can capture edits after ABMatt's
post-processing; only an ABMatt **conversion** is unreadable to rszst.
Precedence that follows from it: see P7-T05 "Captured edits win".
Each backend is built for one build run from the run's found tool paths and its
`CancelToken` (`BuildContext.cancel`, `core/build/node.py`) and passes the token to every
tool it starts.

#### [x] P7-T01a — Backend interface, model reader and backend choice (commit 2042bb4)
`core/pipelines/brres_backend.py`: the `BrresBackend` Protocol (`import_model(src, dest,
model_name, options)`, `inspect`, `apply_material_settings`, `set_texture_formats`,
`capture_material_state`), `ImportOptions` (explicit mipmap count and smallest mipmap size,
captured-edits folder), `MaterialSettings`, `TextureSpec`, the typed `BackendUnsupported`
error (backend + operation, for the GUI) and `NoBackend`, and `choose_backend`: rszst when it is
there, else ABMatt with wimgt, the same rule on every platform (ADR-004). `core/formats/brres.py`:
a read-only BRRES reader returning `ModelInfo` (models; materials with translucency and cull
mode; polygon, facepoint and triangle totals; textures with size, format and mipmaps). It is
every backend's `inspect`: rszst cannot read an ABMatt conversion and ABMatt's `info` shows no
texture formats.
**Acceptance:** unit tests on synthetic archives for every field and every refusal; integration
tests read real rszst, ABMatt and ABMatt-edited rszst output of the fixture model and agree with
rszst's `brres-to-json`, ABMatt's `info` and the DAE's triangle counts.

#### [x] P7-T01b — Default backend: rszst imports, ABMatt post-processes (commit be9922c)
`RszstBackend`: `import_model` through `riistudio.import_brres` with the mipmap count always
set (`--mipmaps --min-mip N --max-mip M`; measure how `--max-mip` counts first) and the
captured-edits folder as `--preset-path`; `inspect` = the T01a reader; `apply_material_settings`
through `abmatt_edit` on the rszst model (translucency, cull mode); `capture_material_state`
through `dump-presets`. Never hands an ABMatt conversion to rszst.
rszst set up without ABMatt/wimgt: the backend is still chosen and imports, inspects and
captures, but `apply_material_settings` raises `BackendUnsupported("rszst",
"apply_material_settings", hint=SET_UP_ABMATT)` before changing anything (the tools
are checked against `POST_PROCESS_TOOLS`). The release profile's optimise step (P7-T05)
is not part of this leaf: it is added to the interface with the node that uses it, as
rszst `optimize`, and ABMatt raises `BackendUnsupported` for it.
**Acceptance:** integration test per method on the fixture, each checked through `inspect`;
unit tests on the fakes for argv and refusals.

#### [x] P7-T01c — Texture formats on the default backend (commit 8973f90)
Measure a route first (rszst `import-tex0 --format` or `wimgt encode` from the source image,
then putting the TEX0 back into the archive, e.g. Wiimm's BRRES extract/create, or rszst's JSON
round trip), record it in TOOLS.md, then implement `set_texture_formats` from `TextureSpec`
(format and mipmap count per texture, encoded from the source picture).
**Acceptance:** integration test sets one texture to IA8 and another's mipmap count; `inspect`
shows both; the archive still passes `wszst check`.
Route measured 2026-12-14 (TOOLS.md "Texture formats after import"): `wimgt encode` from the
source picture (exact mipmap count, refused above 1 px on the shorter side), then `wszst
extract` / `create --no-encode` swaps the TEX0 files in; the MDL0 is copied byte for byte, so
material edits stay and rszst still reads and captures the result. Needs only wszst and wimgt
(`TEXTURE_TOOLS`, else `BackendUnsupported` with `SET_UP_WIIMM`). `wszst check` does not look
inside a BRRES (a damaged one passes too), so the integration test also reads the result with
rszst's `brres-to-json`.

#### [x] P7-T01d — ABMatt fallback backend (commit 17060c5)
`AbmattBackend`: `import_model` through `abmatt.convert_model` (DAE staged under the model name,
command files with `-f`, never `-c`; measure how to set the mipmap count explicitly, its default
is 3), `inspect`, `apply_material_settings` through `abmatt_edit`; `set_texture_formats` and
`capture_material_state` raise `BackendUnsupported` (S3b: `set tex0 format` is a silent no-op;
ADR-012: no preset capture). `import_model` with `ImportOptions.material_state` set also
raises `BackendUnsupported` (a new operation, e.g. `reapply_material_state`) before
converting, so captured edits are never silently dropped. A factory gives the backend
`choose_backend` picked.
**Acceptance:** integration test per supported method on the fixture; the unsupported ones raise
the typed error and change nothing; works with no rszst at all.
Note (P7-T01c, owner question; the P7-T01c reviewer recommends yes): the texture route
(`texture_formats.set_formats`: wimgt encodes from the source picture, wszst swaps the TEX0 in)
does not depend on the backend and takes its id, so it should work on an ABMatt model as well.
Measure one ABMatt-converted model through it, then let `AbmattBackend.set_texture_formats` use
it (raising `BackendUnsupported` with `SET_UP_WIIMM` only when wszst/wimgt are missing) instead
of always raising; update this task's text and the T01a interface note when decided.
Decided and done (P7-T01d, agent decision recorded in STATUS "Plan changes", owner may
overrule), after measuring one ABMatt conversion through the route (TOOLS.md "ABMatt
fallback backend"): `AbmattBackend.set_texture_formats` = `texture_formats.set_formats`.
`import_model` also gives the mipmap count `ImportOptions` asks, with rszst's rule
(`mipmaps_for`): ABMatt makes wimgt's defaults (down to 8 px, at most 4) and its
`set tex0 mipmapcount` changes every texture whatever the selector, so each texture whose
count differs is encoded again from its picture beside the DAE in ABMatt's format through
the same route (needs wszst then, else `BackendUnsupported(set_texture_formats,
SET_UP_WIIMM)`, nothing delivered). Captured edits raise `BackendUnsupported("abmatt",
"reapply_material_state", hint=SET_UP_RSZST)` before anything runs; capture likewise. The
factory is `core/pipelines/backends.backend_for(tools, cancel)`. `convert` itself is the
verified argument form (`abmatt convert X.dae to out.brres -o`, TOOLS.md), never `-c`; edits
use `-f` command files. Found while measuring and fixed here: swapped TEX0s kept the work
file's name inside (`0.tex0`), so a later ABMatt edit dropped those textures on both backends.

### [x] P7-T02 — Texture analysis & recommendation (commit bd6550b)
`core/textures/analyze.py` (Pillow → numpy, vectorised, cached by content hash): dimensions,
power-of-two, ≤ 1024 px, alpha class (none / binary / translucent, with tolerance), grayscale
detection, has-gradient heuristic. `recommend.py`: rules table (data, not code branches), defaults:
opaque → CMPR; binary alpha → CMPR; translucent colour → RGB5A3; translucent grayscale → IA8;
opaque grayscale → CMPR (offer I8); mipmaps: on for tiling surface textures, count until 8 px or max 4
(tune after HC2); estimated encoded size per format. Warnings: non-POT, > 1024, huge total size.
**Acceptance:** tests with generated images for every class; 100 × 1024² textures analysed in < 3 s
(benchmark, parallel via thread pool — Pillow/numpy release the GIL for heavy ops).
Decided while implementing (agent, 2026-12-14; owner may overrule): **tiling** is told by the
caller (`recommend(name, analysis, tiling=...)`): a texture a material repeats (wrap repeat or
mirror in U or V, which P7-T04 reads); pixels alone cannot tell. The analysis cache is in
memory, per `TextureAnalyzer`, keyed by the BLAKE2b of the file's bytes (LRU, 4096 results):
a 1024 px picture takes ~30 ms and the build cache already skips an unchanged step, so nothing
is stored in `.ctstudio/`. Thresholds (alpha within 8 of 0/255, 2 % soft edge pixels still a
cut-out, gray within 4, smooth gradient) and the 4 MiB "huge total" are first guesses for HC2.
Encoded sizes follow wimgt's measured block rule (TOOLS.md, "wkmpt/wimgt conversions").
Review round 1: a gradient is measured on visible pixels only, and on the alpha of a picture
with transparency (fades, shadows: RGB5A3's 3-bit alpha bands them); pictures over 8192 x 8192
are refused from their header, larger-than-1024 ones measured on a sample of every n-th pixel
(memory stays bounded; no averaging, so cut-outs stay cut-outs); the resize hint keeps the
picture's shape (2000x1000 → 1024x512), one warning per picture. Round 2: only translucent
pictures' alpha counts towards a gradient (a cut-out's in-tolerance wobble does not).

### [x] P7-T03 — Textures page (T03a–T03c)
Table: thumbnail, name, dimensions, alpha class, recommended, chosen format (dropdown), mipmaps (spin),
estimated size; multi-select bulk edit; "Reset to recommended"; total size footer; filter "only
overridden / only warnings". Only overrides are written to the manifest.
**Acceptance:** pytest-qt: override persists, rebuild uses it (verified via `inspect`); thumbnails are
generated off the UI thread and cached in `.ctstudio/thumbs/`.
Split (agent, 2026-12-18; STATUS "Plan changes"). "Rebuild uses it (verified via `inspect`)"
moves to P7-T05: no build step encodes course textures until the course-model node exists.
Every texture counts as tiling (mipmaps recommended, as Wiimm's and ABMatt's defaults make
them for every texture) until the Textures window gets each texture's tiling (P7-T04b reads
it, P7-T04c passes it).

#### [x] P7-T03a — Texture rows, overrides and thumbnails (no widgets) (commit d2f298c)
`core/textures/rows.py`: one row per course texture (the picture files the last Blender export
of the course model wrote, `blender_export.export_files`): analysis or read error,
recommendation, the manifest override, the chosen format and mipmaps, estimated size,
warnings, total and total warning; `set_override` / `reset` return the new override table,
holding only what differs from the recommendation (unknown keys kept). A format the texture
route cannot encode (palette C4/C8/C14X2) shows as unsupported, never crashes.
`core/textures/thumbs.py`: a small PNG per picture in `.ctstudio/thumbs/`, named by content
hash, made once. `gui/textures_service.py`: blocking load (rows + thumbnails) and save
through Project details' stale-input checks (`persist_snapshot`).
**Acceptance:** unit tests with generated pictures and a written export manifest: rows for
every class, override round trip through `ctstudio.toml` (only overrides written, reset
removes them, unknown keys kept), unsupported format row, missing/broken picture row,
manual-mode and no-export cases, thumbnail cached by content (made once, remade after an
edit), save refused on a changed project file.

#### [x] P7-T03b — Textures table model (no window) (commit c8f6f6e)
Split from the window (agent, 2026-12-18; STATUS "Plan changes": the model and the window
together are over ~400 changed lines). `gui/textures_model.py`: a Qt table model over the
P7-T03a rows (thumbnail, name, size, transparency, recommended, chosen format, mipmaps,
estimated encoded size, notes). Edits go through `set_override` / `reset`, for one row or
several at once; the user's own choices show bold. A filter model shows all rows, only those
the user changed, or only those with a note (warning, unreadable picture, format CT Studio
cannot encode).
**Acceptance:** tests: columns and roles, only format and mipmaps editable, invalid values
refused, edits to several rows and reset, unsaved edits start from the saved overrides,
unsupported and unreadable rows, the three filters.

#### [x] P7-T03c — Textures window (commit 9990fa0)
The table above (thumbnail, name, dimensions, alpha class, recommended, chosen format
dropdown, mipmaps spin, estimated size), multi-select bulk edit, "Reset to recommended",
total size footer, filter "only overridden / only warnings"; opened from Project → "Course
textures…"; load and save on a joined worker, thumbnails off the UI thread.
**Acceptance:** pytest-qt: an override made in the window persists (re-opened window and
`ctstudio.toml`), bulk edit and reset, filters, footer total, screenshots.
Note (P7-T03b review): the mipmap box offers 0–10 for every picture, and the size estimate
counts all of them, although a small picture has fewer halvings (a 1×1 picture with 10
mipmaps is estimated at 352 B). Limit the box per row to the picture's possible count (as
`recommend.mipmap_count` with `smallest=1`), here or when P7-T05 encodes them. (Left for
P7-T05.) From the P7-T03c review: Save stays off while the first change is still in an open
cell editor (Enter or Tab commits it); left as is.

### [x] P7-T04 — Material rules & Materials page (a–d done; the rules reach `inspect` in real builds, P7-T05b3)
Per material: transparency (auto/opaque/cutout/translucent; auto derives from the texture alpha
class), culling (front default / back / none), wrap U/V, min/mag filter, LOD bias, lightmap/fog flags
only if the backend supports them. Page shows material → textures, current effective settings, and
hints: translucent → Harry Potter effect risk; double-sided → performance cost. Advanced link: "Open
in BrawlCrate/RiiStudio".
**Acceptance:** settings applied and verified via `inspect` in integration tests.
Split (agent, 2026-12-18; STATUS "Plan changes"): rules, reading layers, applying wrap and the
window are more than one reviewable change. Left out (agent decision, owner may overrule):
min/mag filter and LOD bias as rules (no verified way to apply them; shown read-only once the
reader reads them) and lightmap/fog flags (no backend applies them: "only if the backend
supports them"). `cutout` applies as not translucent; a real alpha test (`ref0/comp0`,
`--auto-transparency`) is unverified and unreadable, so the window says so.

#### [x] P7-T04a — Material rules (core) (commit 9c6ff29)
`core/materials/rules.py`: the effective transparency and cull of each course-model material,
from its override, else "auto" from the alpha class of its textures (none → opaque, binary →
cutout, translucent → translucent; the most transparent texture wins), else the defaults
(cull front = front faces drawn, ABMatt `inside`), each with where it came from; hints
(translucent → "Harry Potter" see-through risk, cull none → drawing cost); `MaterialSettings`
for the backend; materials with captured edits skipped and reported. Material → texture map
from the exported DAE (`core/materials/dae_map.py`, stdlib XML). `integration.yml` path filter
gains `core/materials/**`.
**Acceptance:** unit tests for every alpha class, override and default; override names not
in the model reported; integration test on both backends applies rules computed from the
fixture DAE and a manifest and checks translucency and cull through `inspect`.
Found while doing it (TOOLS.md "BRRES material names after import"): rszst names a BRRES
material after the DAE `name`, ABMatt after the `id`, so `changes` takes the backend's naming
(`rules.NAMING`); a name with a space cannot be edited through ABMatt (reported as
`unnamable`), and a non-ASCII name stops ABMatt opening the model (`blocking`). P7-T05 calls
`changes(..., naming=NAMING[backend.id])` after the import, stores the capturing backend with
captured names, and shows absent / unnamable / blocking to the owner; the ABMatt route's
non-ASCII import failure needs a preflight message (PHASE_13).

#### [x] P7-T04b — Material layers in the reader; tiling for textures (commit fc09b8c)
`formats/brres.py` reads each material's texture layers (texture name, wrap S/T, min/mag
filter, LOD bias), measured against rszst `brres-to-json` and recorded in TOOLS.md; the
texture recommendation's tiling flag (`core/textures/rows.py` `TILING`) comes from the
effective wrap of the materials using the texture (repeat unless set otherwise).
**Acceptance:** the reader matches rszst for every fixture material; a texture used only by
clamped materials gets no mipmap recommendation.
Decided while implementing (agent, owner may overrule; STATUS "Plan changes"): the reader and
`rules.texture_tiling` (from a model's layers) plus `texture_rows(..., tiling=...)` land here;
the Textures window does not pass tiling yet, because no course model is built before P7-T05
and both importers write repeat on every layer (measured), so the result would equal today's
"every texture tiles". P7-T04c passes it, from the effective wrap (the override, else the
importers' repeat; captured edits through P7-T05), with a service test where a clamped
material's texture gets no mipmaps. Filters are read only: every ABMatt save sets the min
filter to match the texture's mipmaps (TOOLS.md; corrected in P7-T04c2).

### [x] P7-T04c — Applying wrap U/V (c1 and c2 done; last commit f4daadf)
Split (agent, 2026-12-18; STATUS "Plan changes"): over the leaf budget as one change.

#### [x] P7-T04c1 — Wrap in the project file; texture tiling in the Textures window (commit 1f6cf49)
`wrap_u` / `wrap_v` (clamp | repeat | mirror) in `MaterialOverride` and its reader,
PROJECT_FILE.md; material rules give each material's effective wrap (override, else repeat,
the importers' measured default) with its source; the Textures window recommends mipmaps only
for textures some material repeats or mirrors (DAE material → pictures, P7-T04b's note).
**Acceptance:** unit tests for the manifest round trip and the effective wrap; a service test
where a texture only clamped materials use gets no mipmaps.

#### [x] P7-T04c2 — Applying wrap through the backends (commit f4daadf)
`MaterialSettings` and `abmatt_edit` set layer wrap (`set layer:<texture> uwrap/vwrap`,
measured in P7-T04b), confirmed with the reader (ABMatt's info cannot show wrap);
`rules.changes` includes wrap from the imported layers.
**Acceptance:** integration test on both backends sets clamp and mirror and checks them
through `inspect`.

#### [x] P7-T04d — Materials window (split d1–d3; d1–d3 done, last commit 54f2f12)
Split (agent, 2026-12-18; STATUS "Plan changes"), as P7-T03a–c: the service (d1), the table
model (d2) and the window (d3) are each about one reviewable change. Material → textures,
transparency, cull and wrap with their effective values and sources, hints; "Open in
BrawlCrate/RiiStudio" through the existing open-in dispatch. Filter and LOD bias move to
P7-T05 (agent decision, owner may overrule): they are read from the built course model, and
no course model is built before P7-T05; the window says so.

##### [x] P7-T04d1 — Materials data and saving (no widgets) (commit 4f267d3)
`gui/materials_service.py`: `load` lists the course model's materials from the last export's
DAE with each picture's alpha class (the analyzer's thread pool), the saved overrides and the
material rules; notes (and no rows) for manual mode, no export yet, an unreadable export
record or DAE. Overrides for materials the export no longer has are kept and listed.
`save` writes `[components.course_model.materials]` through Project details' stale-input
checks, keeping each override's unknown keys. `core/materials/overrides.py`: setting a
material's transparency, cull or wrap ("auto" clears it; an override left empty is dropped).
**Acceptance:** service tests on synthetic projects (rows, notes, unsaved overrides, save
writes only overrides and keeps unknown keys and other sections, same overrides write
nothing, stale file refused, disk error); unit tests for the override edits; mutants caught.

##### [x] P7-T04d2 — Materials table model (no window) (commit aa06bdd)
`gui/materials_model.py`: one row per material: name, pictures, transparency, sides drawn,
wrap across and down (effective value, bold when yours, the source in the tooltip), hints;
transparency, cull and wrap editable with "auto"; a captured material is read-only.
**Acceptance:** pytest-qt model tests (texts, edits recompute the rules, reset, changed,
captured rows not editable); mutants caught. Two Blender materials such as "Road" and
"Road.001" export with the same DAE name and different ids, so they share one override: the
model says so on both rows (P7-T04d1 review), and a test edits one and checks the other,
also starting from an override under one of their ids (editing either moves it to the shared
name, review 2). Overrides listed as unknown include an id's override hidden by the name's.
When an edit through one row would move an override to the shared name and so hide the
other row's own (id) override, both rows say so before it is saved (P7-T04d1 review 5).

##### [x] P7-T04d3 — Materials window (commit 54f2f12)
The window over d1/d2, opened like the Textures window from the Project menu (Project →
Course materials…; the card has no Textures entry either): table, hints for the selected
material, "cutout" explained (applied as not see-through), Save / Cancel and Reset to auto.
"Open in BrawlCrate/RiiStudio" moves to P7-T07: the course model card's Open in… already
offers them, and what is edited there is captured by P7-T07 (agent, owner may overrule).
**Acceptance:** pytest-qt: an override made in the window persists (reopened window and
`ctstudio.toml`); hints shown; screenshots. The Textures window computes tiling when it opens
(P7-T04c1): after the Materials window saves a wrap, an open Textures window reloads (or the
two cannot be open together), with a test for it. Done: project windows open one at a time
(edit ownership), so the Textures window is never open while this one saves; the window test
checks both menu entries are off while it is open. Wherever an `unnamable` rule is shown (the
P7-T05 build warnings; this window learns of them only from a build, so from P7-T05 on), the
text names what to rename: the material, or for a wrap rule the picture with the unusable
name (P7-T04c2 review; `Changes` may need to carry the reason).

### [x] P7-T05 — Course model node (a1–e2 done; last commit 0d8e95d)
Pipeline: exported DAE → `import_model` (model name `course`; it also reapplies captured edits,
P7-T07) → texture formats → material rules → optional post-import ABMatt command file →
(release profile) optimise if the backend supports it → stage `course_model.brres`. Card summary:
materials, textures, BRRES size, facepoints (if known), warnings.
From P7-T04d (split): the Materials window's filter and LOD bias, read-only, come from the
course model this node builds (the reader's material layers); until a build, the window
says they are known after the first build.
From P7-T03 (split): the texture overrides the Textures window saves must reach the build:
an integration test changes one texture's format and mipmaps in `ctstudio.toml`, rebuilds,
and checks them with `inspect`.
**Model check (owner decision 2026-12-18):** every build reads the staged `course_model.brres`
with CT Studio's own reader (`formats.brres.read_model`) and refuses with its plain message
when it cannot be read (`wszst check` does not look inside a BRRES; see P7-T01c note 2).
Tested with a truncated BRRES and one with a damaged texture header.
**Captured edits win (review R2):** because captured edits are reapplied by the import,
the steps after it (texture formats, material rules, the post-import ABMatt command file)
would otherwise overwrite them on every build. So rules and formats **skip every material
that has a captured preset and every texture such a material uses**, and the card and log
say which were skipped and why ("kept your BrawlCrate edits"); forgetting the capture
(P7-T07) hands them back to the rules.
Split (agent, 2026-12-20; STATUS "Plan changes"; evidence:
`ct-studio-handoff/p7-t05/plan-investigation.md`): no part is built in auto mode yet
(`build/stage.py` builds manual parts only), and import, formats, rules, model check, graph
wiring, the card and optimise are more than one reviewable change. Decisions (agent, owner
may overrule): the ABMatt command file (`post_import_commands`) moves to P7-T06 with
`overrides/course_model.abmatt`; JPG/TGA pictures are converted to PNG and pictures over
1024 px halved before the import (rszst would put a stand-in in their place, measured),
never failing the build; RiiStudio CLI without ABMatt builds with a warning (no
material changes); a `backend` named in the project file that is missing stops the build
("not found"); optimise never fails a build (a warning when the tool cannot); the
end-to-end test uses the collision as a file (KCL cannot be made automatically yet).

#### [x] P7-T05a1 — Preparing the export for import (core, no tools run) (commit 13fc6d5)
Measured (TOOLS.md "Pictures rszst cannot read become a stand-in"): rszst keeps pictures up
to 1024 px at their size (powers of two or not) but silently puts a 32x32 checkerboard in
place of a JPG or TGA picture and of any picture with a side over 1024 px. So before the
import, a copy of the export is made in a work folder: pictures Pillow reads that are not
PNG are converted to PNG (the DAE's `<init_from>` changed to match), pictures with a side
over 1024 px are halved until both fit, and the rest copied as they are; the export itself
is left alone. Notes say what was done (converted, made smaller, unreadable and copied as it
is, a converted name already taken).
**Acceptance:** unit tests on generated pictures and a DAE: JPG/TGA/BMP become PNGs of the
same size and the DAE copy names them; 2048x512 becomes 1024x256, 1500x1000 750x500; a 1024
px picture and the DAE's other text are unchanged; an unreadable picture is copied with a
note; a conversion whose name is taken is not made (note); the export folder is unchanged;
mutants caught.

#### [x] P7-T05a2 — Texture specs for the course model (core, no tools run) (commit 661c662)
From the prepared pictures, their analyses, the texture overrides, the imported model and the
captured materials: the textures whose chosen format or mipmap count differs from the
imported one, as `TextureSpec`s, and notes for the rest (a captured material uses it, palette
format, unreadable picture, name not plain, a 32x32 stand-in where the picture was not
read). The size-mismatch hint in `texture_formats.py` names the size the model holds.
**Acceptance:** unit tests: an override wins over the recommendation; an unchanged texture
gives no spec; a captured material's textures are skipped and listed; palette, unreadable
and stand-in textures are listed, not failed; mutants caught.

#### [x] P7-T05a3 — Course model pipeline run (core, no graph) (commit 631e0b5)
Import into a fresh work folder (model `course`, captured presets: only `*.rspreset` passed),
a1's prepared copy, a2's specs → texture formats, material rules → settings (captured
skipped), the model check
with CT Studio's reader, then only `course_model.brres` moved into the stage folder (no `.bak`
there: assemble packs every file in it). Result: the model info and warnings (captured kept,
absent, unnamable with what to rename, blocking, texture notes).
**Acceptance:** a truncated BRRES and a damaged texture header are refused with the reader's
message; no other file appears in the stage folder; a captured material is untouched by rules
and formats and logged ("kept your BrawlCrate edits"); cancel passes through; real-tool test
on both backends (texture override and material rule reach `inspect`; a preset captured
twice, the second wins; a JPG picture arrives as its pixels, not the stand-in) unless it
moves to b for the budget.

#### [x] P7-T05b — Build graph wiring, backend choice, caching (b1–b3 done)
Split (2026-12-21, agent, owner may overrule) into b1–b3: the step and its planning alone pass
the leaf budget, and the real-tool tests (with a3's) need their own review.

#### [x] P7-T05b1 — The course model step and its planning (core, fake tools) (commit b2ffa57)
Node `stage:course_model` (inputs: the export's files and the captured folder
`overrides/captured/course_model/`; params: the course model table and the backend; tools
from the backend chosen when the build is planned), made for the course model in auto mode
with the Blender export; the project file's `backend` honoured (`default`: RiiStudio CLI when
found, else ABMatt with wimgt; a named one not found stops the plan naming it); the optional
tools of the chosen route (ABMatt, wimgt, wszst) are used when found and otherwise left to the
run's notes. The run analyses the pictures, calls `make_course_model` in a work folder inside
`.ctstudio/` (removed afterwards) and reports its notes as warnings. Factory takes the part
and model name (P7-T09).
**Acceptance:** unit tests with fake tools: graph `blender_export → stage:course_model →
assemble → validate`; the cache key changes with overrides, backend and pictures only;
`only="course_model"` works; a named backend not found stops the plan; notes become
warnings; the work folder is gone after success, failure and cancel.

#### [x] P7-T05b2 — Component status lists the chosen backend's tools (commit c1385c7)
The course model card and `ctstudio status` list the tools of the backend the build would
choose (no RiiStudio CLI error when the ABMatt route is complete; wszst listed; optional tools
as optional). `ctstudio doctor` checks tools without a project, so it cannot know a project's
backend and is unchanged (plan change, 2026-12-21). wimgt and wszst are needed on both routes
(a texture the run cannot re-encode stops it, P7-T05a3); ABMatt is optional on the RiiStudio
route. A status counts only tools a build can start (not through Wine, like the build plan).
**Acceptance:** unit tests for each route and a named backend; the card text.

#### [x] P7-T05b3 — Real-tool course model builds (integration) (commit 65dcc3b)
The fixture project (course model auto, collision file) builds, passes `wszst check` and
skips on the second build; a texture override edited in `ctstudio.toml` reaches the built
model (`inspect`; the P7-T03 acceptance); a3's moved tests on both backends (texture override
and material rule reach `inspect`; a preset captured twice, the second wins; a JPG picture
arrives as its pixels, not the stand-in). Integration green on Windows and Ubuntu.

#### [x] P7-T05c — Card summary and warnings (GUI) (commit 9521d8b)
After a build the course model card shows materials, textures, BRRES size and facepoints (if
known; read from the staged file on a worker) and the step's warnings.
**Acceptance:** pytest-qt with a fake build; warnings listed; nothing read on the GUI thread
(slow reader test); screenshots light and dark.

#### [x] P7-T05d1 — Measure `rszst optimize`; the backends' optimise operation (commit 89784f7)
Measure `rszst optimize` (arguments, effect, the result still read by the reader, rszst and
ABMatt, captured edits kept), record it (docs/reference/TOOLS.md), add `optimize` to the
adapter and the backends (rszst: in place, the model before it kept as a backup; ABMatt:
unsupported).
**Acceptance:** unit tests with scripted runs (bare ASCII names, overwrite and backup, a
failed run delivers nothing, ABMatt refuses, cancel starts nothing); integration: the real
rszst optimises the fixture model keeping what the reader reads and the captured edits, and
cannot optimise an ABMatt conversion.

#### [x] P7-T05e1 — The Materials window reads the built model (commit 6502a08)
The Materials window's filter and LOD bias, read-only, from the course model CT Studio last
built (the reader's material layers); before a build, the window says they are known after
it. The Textures window's tiling stays from the export and the overrides, as the build decides
mipmaps (agent decision, owner may overrule): the built model's wraps only matter to the build
once captured edits do (P7-T07).
**Acceptance:** service and pytest-qt tests; screenshots light and dark.

#### [x] P7-T05e2 — Build-run decisions (after the owner answers) (commit 0d8e95d)
The P6-T05b and P6-GATE questions (saving the `.blend`: export or full build; an export-only
run keeping the last build's log and card results), as the owner answers them (STATUS "Needs
human — non-blocking").
**Acceptance:** service and pytest-qt tests for each; screenshots.
Owner answers (2026-12-23, both as recommended): (1) saving the `.blend` runs the Blender
export only (unchanged; `test_export_on_save.py` checks its one run is `only=blender_export`).
(2) An export-only run (Export now or a save) keeps the last build's log and card results:
`DashboardBuilds.start(export=True)` does not clear them; the first export after a build adds
one line saying they are kept (none when no build is shown: review 1) and the exports' lines
follow; a build, or showing the project again, clears both. Not changed: the build bar shows the export's own result, and the build
logs kept on disk (20 by default) count export runs too.
Test: `tests/gui/test_export_keeps_last_build.py` (pictures light and dark).

Notes (P7-T01b review): (1) re-capturing leaves `<material>.rspreset.<time>.bak` files in the
captured folder and `import_model` copies the whole folder into `--preset-path`; copy only
`*.rspreset`, or add an integration case that captures twice and checks the second capture
wins. (2) Every re-import leaves a `.bak` of the old model beside the destination; import
into a build/cache path that is never packed into the SZS, or skip the backup for generated
outputs. The texture-format step (P7-T01c `replace_textures`) also leaves a
`course_model.brres.<time>.bak` per run; the same answer applies.
Notes (P7-T01c review): (1) Blender may copy JPG or TGA pictures beside the DAE. wimgt reads
only PNG: for JPEG, TGA and BMP it exits 0 and writes nothing (measured 2026-12-14), and
`set_formats` refuses a non-PNG picture before any tool runs. Convert such pictures to PNG
(Pillow, at the same size) before building the `TextureSpec`s, or leave their textures as
rszst imported them and say so on the card. (2) `wszst check` does not look inside a BRRES (a
truncated one or one with a wrong texture header passes, alone or inside the track; measured
P7-T01c): consider a reader-based model check in the build (`formats.brres.read_model` on the
staged `course_model.brres`, refusing with its plain message) instead of trusting the check.
(3) Re-review: `set_formats` refuses a picture whose size differs from the imported texture;
whether rszst resizes pictures whose sides are not powers of two, or over 1024 px, is not
measured (the fixture's are 32x64 and 64x64). Measure it (e.g. 100x60 and 2048x2048); if it
does, resize with Pillow to the size `inspect` reports, alongside the PNG conversion, else
leave the texture as imported and say so on the card; never fail the whole build over it.
The refusal's hint should then say the model holds the texture at W×H, not "Export the
model from Blender again".
(4) From P7-T01d: ABMatt resizes pictures on convert (100x60 → 128x64, 2048x2048 →
1024x1024, measured), so on the ABMatt backend an import whose mipmap count differs from
ABMatt's own refuses such a picture (texture route size check); the same Pillow resize
before the build would let it through. A picture name with a space breaks ABMatt's info
report, which `convert_model` refuses; say so on the card (rename the picture).
**Acceptance:** fixture auto build end-to-end; cached when nothing changed; each sub-step logged with
its exact command; a material with a captured preset is skipped by the rules and formats steps
and the log says so.
Note (P6-T05b): once a build includes the `blender_export` step, a started build drops a waiting
"export on save" by itself (`ExportOnSave._run_planned` looks at the run's steps); decide then
whether a save should run a full build instead of the export alone (the option's wording too).
Note (P6-GATE review): any started run, an export on save too, clears the last build's log and
the cards' build results (`DashboardBuilds.start`: `log.clear()`, `controls.clear()`,
`_clear_cards()`), so a save after a failed build hides that failure. Decide here whether an
export alone keeps the last full build's log and card results (or shows them again after).

### [x] P7-T06 — Power-user hooks and advanced Wiimm options (T06a–T06c2)
`overrides/course_model.abmatt` (ABMatt command file) executed after rules when present;
`extra_import_args`; project `hooks.post_stage` and `hooks.post_build` scripts run with env vars
(`TS_PROJECT`, `TS_STAGE`, `TS_PROFILE`). Wire `[build] extra_wszst_args` through the Wiimm
adapter to `wszst create`, include the options in the cache key, and validate options before
passing them to the external tool (P4-GATE deferral: the manifest accepts but currently ignores
them). Documented in user docs with examples.
**Acceptance:** tests for hook invocation, failure reporting, env vars and custom Wiimm options.

#### [x] P7-T06a — Extra wszst arguments (commit 41f45d9)
`[build] extra_wszst_args` go to `wszst create`, checked first (`core/tools/wszst_extra.py`:
whole long names of the 2.42a options, values after `=`, the options CT Studio sets refused
naming the setting); a problem stops the build before any step runs; they are in the
assemble step's cache key (absent when none, so older caches still match); Settings →
Advanced shows any problem; `docs/user/PROJECT_FILE.md` explains them with an example.
**Acceptance:** unit tests on each kind of problem and on the option list matching Wiimm's
recorded index; the arguments reach `wszst create` before CT Studio's own and a change
assembles again (fake); the real tool packs with them (`--align-u8` measurably applied);
the Advanced page shows problems.

#### [x] P7-T06b1 — The ABMatt command file (commit 4f86b61)
The file `post_import_commands` names, else `overrides/course_model.abmatt` when present,
runs with ABMatt after CT Studio's material settings (both backends; without ABMatt the
build stops); a failing line stops the build with ABMatt's sentence and changes nothing; a
UTF-8 byte-order mark is dropped; a named file missing or not UTF-8 stops the step; the
file is an input of the step (its text in the cache key). Documented in PROJECT_FILE.md.
**Acceptance:** unit tests for the adapter (a failing line, nothing changed, the mark), the
backends without ABMatt, the pipeline order, the file chosen and refused; the real ABMatt
runs, fails and leaves unchanged models as measured.

#### [x] P7-T06b2 — Extra import arguments (commit 8df646e)
`extra_import_args` passed to the import (checked first, like P7-T06a).
**Acceptance:** tests for the arguments reaching each backend's import and their checks.

#### [x] P7-T06c1 — Build hooks (commit a10db49)
`[hooks] post_stage` (before packing) and `post_build` (after the check) scripts run in full
builds with `TS_PROJECT`, `TS_STAGE`, `TS_PROFILE` (and `TS_OUTPUT` after), only once the
user allowed them (kind, path and contents; asked again when they change, owner 2026-12-21),
stored in the user's `hook_trust.json`; `ctstudio build --allow-hooks` allows them; a failing
hook stops the build with its output. **Acceptance:** tests for running them, a failing hook,
the variables, the trust check, the command per extension.

#### [x] P7-T06c2 — Allowing hooks on the Build page (commit 01732ce)
When a build stops because the project's scripts are not allowed, the Build page shows the
scripts (name, where, contents) and asks once; Allow remembers them and builds.
**Acceptance:** GUI tests for the question, Allow, Don't build, a changed script.
What is shown is what gets allowed: the text is read again and must still match what the
build read (otherwise the build starts again and asks about the new text). "Don't build" is
the default button; Enter means Don't build even with Allow focused (Space presses the
focused button; review 1, kept on purpose). The build starts again once the page is ready;
a script that keeps changing while it is read stops the build after one retry. A long
script says it is cut; characters that hide or reorder text are written out.

### [x] P7-T07 — External edit reconciliation (capture & reapply) (T07a–T07c2)
From P7-T04d3: the Materials window offers "Open in BrawlCrate/RiiStudio" for the built
course model (the card's Open in… choices), so a material can be edited there and captured.
Complete ARCHITECTURE §8 option 1 using the S4 mechanism (ADR-012): capture is
`rszst dump-presets <brres> overrides/captured/course_model/`, reapply is
`import-brres ... --preset-path overrides/captured/course_model/` on every regenerate.
"Keep & capture" stores that preset folder with a human-readable summary (which
materials, what changed — derive it from a `brres-to-json` diff, since `.rspreset`
files are opaque binary); captured state is reapplied on every regenerate; materials
that no longer exist are reported, not silently dropped; "Forget captured edits" per
material. Backups always.
**From S4, must be implemented here — the tools will not do it for you:**
- An unmatched preset is **skipped silently at exit 0**. Diff the captured preset
  stems against the regenerated model's material names and surface every orphan;
  this is the "renamed material reported" acceptance criterion and nothing in rszst
  provides it. The report is a **visible warning** in the Issues panel and the build log,
  naming the orphaned material and the fix (rename back, or re-capture/forget) — never
  a debug-only log line. Verified by a test here and by HC2 step 6 (explicit item).
  The course model run already makes this note (`material_orphan`, P7-T05a3); when "Forget
  captured edits" lands, name that control in its text (P7-T05a3 review 2).
- Do **not** use ABMatt copy/paste as the reapply path: its autofix deletes the
  orphaned texture on a name miss and cannot be disabled in 1.3.2.
- If a JSON diff is used for the summary, keep the `<stem>.bin` sidecar with the
  `.json` (`json-to-brres` exits -1 — 255 Linux, 0xFFFFFFFF Windows — without it) and remember that SRT0 animations
  live in the top-level `srts` array, not in the material entries.
Precedence: captured edits win over material rules and texture formats (P7-T05 "Captured
edits win"); "Forget captured edits" for a material lets the rules apply to it again.
**Acceptance:** integration test: generate → simulate edit → capture → change DAE →
regenerate → edit persists; renamed material reported; a captured cull and xlu edit
survives a material rule that sets the opposite (rule present, edit kept, log names the
skipped material); after "Forget captured edits" the rule applies.

#### [x] P7-T07a — Capturing edits (core and CLI) (commit c8b760e)
Capture the edited course model's material state into `overrides/captured/course_model/`
(rszst `dump-presets` through `capture_material_state`), replacing an earlier capture only
after a backup, with a readable summary beside it (which materials, what changed: a
`brres-to-json` comparison of the built and the edited model). `ctstudio capture` runs it.
**Acceptance:** integration test: generate → simulate edit → capture → change DAE →
regenerate → edit persists; renamed material reported; summary lists the changed materials.
Measured (TOOLS.md "Capturing outside edits"): ABMatt rewrites every material's lighting
colours on save, so a material changed only there is left out unless named (agent, owner
may overrule). The comparison needs the model the build made: the step keeps a copy in
`.ctstudio/built/`. The edited model stays in place until the next build backs it up.

#### [x] P7-T07b — Forgetting captured edits per material (core and CLI) (commit ae52ff8)
"Forget captured edits" for one material removes its preset (backup kept) and its summary
lines, so material rules apply to it again; the orphan note names this control.
**Acceptance:** a captured cull and xlu edit survives a rule that sets the opposite (rule
present, edit kept, log names the skipped material); after forgetting, the rule applies.
The control was `ctstudio forget --material NAME` until P7-T07c1 added the button; the
`material_kept` note names the skipped settings and the command (agent, owner may overrule).

#### [x] P7-T07c — Keep & capture and Forget in the Materials window (T07c1–T07c2)
After an Open in… edit of the built course model, the Materials window offers "Keep &
capture" (shows the summary) and a per-material "Forget captured edits".
**Acceptance:** GUI tests for capture, the summary shown, forget, and a failed capture.
Split (2026-12-23) into c1 and c2:

##### [x] P7-T07c1 — The Materials window shows kept edits and forgets them (commit 12c0767)
The window loads which materials have kept edits (`forget.kept_materials`, matched under the
project's naming): their rows are marked and read-only, as the table already supports, and
kept edits for materials the export no longer has are listed. "Forget kept edits" for the
selected kept materials (and one for those no longer used) runs `forget_captured` on the
window's worker, says what was forgotten and reloads; a failure is shown and the table
reloaded. Off while there are unsaved choices. The build's notes name the window too.
**Acceptance:** GUI tests: kept rows marked and read-only; forget of the selected; forget of
the unused; a failed forget shown; Forget off with unsaved choices.

##### [x] P7-T07c2 — Keep & capture in the Materials window (commit b1aeaa7)
After an Open in… edit of the built course model, the window offers "Keep & capture": it runs
`capture_edit` (RiiStudio CLI as the tools settings find it) on the window's worker, shows the
summary (kept, left out, not in the model) and reloads.
**Acceptance:** GUI tests for capture, the summary shown, and a failed capture.

### [x] P7-T08 — Open-in for course model (incl. Wine) (commit 8f891f3)
Wire BrawlCrate/RiiStudio launch for `course_model.brres` with Linux Wine support and a clear
explanation panel: "Edit and save in BrawlCrate. CT Studio will detect the change and ask
what to keep."
**Acceptance:** argument construction tests; manual verification scheduled for HC2.
Done so far: the card's Open in… and its BrawlCrate/RiiStudio commands, native and through
Wine, came with P2-T05g and P5-T07 (`tests/unit/test_editors.py` builds them for
`course_model.brres`). This task adds the explanation (the choice window and the started
message, `launch_text.edit_note`) and the "asks what to keep" part: the course model's
outside-edit banner offers Keep material edits…, which opens Project → Course materials…
(Keep & capture there). HC2 step 5 checks it by hand.

### [x] P7-T09 — Skybox reuse (commit e2d37b4)
Skybox (Blender collection mode) uses the same node with model name `vrcorn` and its own texture /
material overrides namespace. (Template/manual modes come in P8.)
**Acceptance:** fixture skybox builds; `wszst check` doesn't flag it.
Done so far: `auto_parts` builds a skybox in auto mode with the course model's step
(`course_model_step(part="skybox", model="vrcorn")`): the export's `vrcorn_model.dae` becomes
`vrcorn_model.brres` with the course model's backend and the skybox's own
`[components.skybox.textures]` / `.materials` (the course model's command file and extra
import arguments are its own). No skybox collection stops the plan with a plain message, and the
Skybox card says so beforehand; the card's status names the same tools as the course model's. The Textures and Materials
windows stay course-model-only (agent, owner may overrule): skybox choices are set in
`ctstudio.toml`. Test: `tests/integration/test_skybox_build_real.py` (the fixture's Skybox).

### [x] P7-GATE — Phase review (fixes 2fca379, 790c664, f97cac8; docs/reviews/PHASE_07_REVIEW.md)
### [ ] P7-HC2 — Human checkpoint 2
Add when writing the steps (from P7-T01a): open one model saved by BrawlCrate in CT Studio
(its reader accepts MDL0 v11 and TEX0 v1/v3 only; TEX0 v1 is accepted from the format notes
and was never read from a real file) and note any refusal message.
Add when writing the steps (from P7-T09 review): build a skybox from a Blender collection
and look at it in Dolphin: is it seen from inside the sphere (CT Studio's default draws the
front of each face, right for an inside-out sphere; an ordinary sphere with outward
normals would be invisible from inside), and do lighting and fog look as on an original
track's sky? If not, give skybox materials their own defaults.
