"""Typed ABMatt 1.3.2 material edits and copy/paste between archives.

Measured on Windows (P2-T05e3; docs/reference/TOOLS.md):

* Selectors are unanchored regex searches (``for oad`` edits ``road``; ``.`` matches any
  character), so every selector here is ``^<escaped name>$`` qualified by an anchored
  model, and with two archives also by the archive's file name.
* A material that matches nothing fails ("No items found", exit 1), but an edit that
  changes nothing prints a blank line, writes nothing and exits 0. No-op edits are not
  run; any other edit must change the archive.
* Only ``xlu`` and ``cullmode`` are shown by ``-c info``: after every run the whole info
  table must equal the expected one. Texture wrap (P7-T04c2) is set per layer with ``set
  layer:<layer> uwrap|vwrap:<mode>`` (measured in P7-T04b, TOOLS.md) and, as ``-c info``
  cannot show it, confirmed with CT Studio's BRRES reader: every layer of every material must
  read as expected afterwards, so an edit that reaches another material is refused. A layer
  id is matched by exact name first (case ignored), else as a pattern, always inside the one
  selected material; an id made of digits is read as a layer position, so such names are
  refused. Every ABMatt save (``minfilter_auto`` in ABMatt's config, measured 2026-12-18)
  sets a mipmap min filter to ``linear`` when the texture has no mipmaps, and ``near`` or
  ``linear`` to ``lin_mip_lin`` when it has; the expected layers include that.
* Paste copies settings and layers and removes target textures nothing uses any more
  ("Unused textures: {...} / (FIXED): Remove textures"); those names are reported. The
  copy source is never rewritten.
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from ctstudio.core.formats.brres import BrresLayer, ModelInfo, read_brres
from ctstudio.core.tools.abmatt import AbmattError, AbmattRunner, MaterialInfo, runner
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.staging import deliver, stage

CULL_MODES = ("none", "outside", "inside", "all")
WRAP_MODES = ("clamp", "repeat", "mirror")
_NAME = re.compile(r"[!-~]{1,64}")  # printable ASCII without spaces; always fullmatch
_REMOVED = re.compile(r"^Unused textures: \{(.*)\}$", re.MULTILINE)
_WARN = re.compile(r"^WARN: (.*)$", re.MULTILINE)


@dataclass(frozen=True)
class MaterialEdit:
    material: str
    model: str
    xlu: bool | None = None
    cull: str | None = None
    wrap_u: str | None = None  # every texture layer's wrap across (S) and down (T)
    wrap_v: str | None = None

    @property
    def wraps(self) -> bool:
        return self.wrap_u is not None or self.wrap_v is not None


@dataclass(frozen=True)
class MaterialRef:
    archive: Path
    model: str
    material: str


@dataclass(frozen=True)
class EditResult:
    path: Path
    changed: bool
    materials: tuple[MaterialInfo, ...]


@dataclass(frozen=True)
class PasteResult:
    path: Path
    materials: tuple[MaterialInfo, ...]
    removed_textures: tuple[str, ...]
    warnings: tuple[str, ...]


def _selector(material: str, model: str, archive: str = "") -> str:
    where = f"in {archive} model" if archive else "in model"
    return f"for ^{re.escape(material)}$ {where} ^{re.escape(model)}$"


def editable_name(name: str) -> bool:
    """True when an ABMatt command can name ``name`` (1-64 printable ASCII, no spaces)."""
    return _NAME.fullmatch(name) is not None


def _check_names(source: Path, *names: str) -> None:
    if (bad := next((name for name in names if not editable_name(name)), None)) is not None:
        raise AbmattError(source, f"name {bad!r} must be 1-64 printable ASCII without spaces")


def _check_edits(path: Path, edits: Sequence[MaterialEdit]) -> None:
    if not edits:
        raise AbmattError(path, "no edits were requested")
    seen: set[tuple[str, str]] = set()
    for edit in edits:
        _check_names(path, edit.material, edit.model)
        _check_values(path, edit)
        if (edit.model, edit.material) in seen:
            raise AbmattError(path, f"{edit.material!r} is edited twice")
        seen.add((edit.model, edit.material))


def _check_values(path: Path, edit: MaterialEdit) -> None:
    if edit.xlu is None and edit.cull is None and not edit.wraps:
        raise AbmattError(path, f"nothing to change on {edit.material!r}")
    if edit.cull is not None and edit.cull not in CULL_MODES:
        raise AbmattError(path, f"cull mode {edit.cull!r} is not one of {CULL_MODES}")
    for wrap in (edit.wrap_u, edit.wrap_v):
        if wrap is not None and wrap not in WRAP_MODES:
            raise AbmattError(path, f"wrap mode {wrap!r} is not one of {WRAP_MODES}")


def _find(source: Path, table: tuple[MaterialInfo, ...], model: str, material: str) -> MaterialInfo:
    for row in table:
        if (row.model, row.material) == (model, material):
            return row
    raise AbmattError(source, f"no material {material!r} in model {model!r}")


def _expected(
    path: Path, table: tuple[MaterialInfo, ...], edits: Sequence[MaterialEdit]
) -> tuple[tuple[MaterialInfo, ...], list[str]]:
    """The table after the edits, and the command lines that change something."""
    after = list(table)
    lines: list[str] = []
    for edit in edits:
        row = _find(path, table, edit.model, edit.material)
        new = replace(
            row,
            xlu=row.xlu if edit.xlu is None else edit.xlu,
            cull=row.cull if edit.cull is None else edit.cull,
        )
        after[table.index(row)] = new
        where = _selector(edit.material, edit.model)
        if new.xlu != row.xlu:
            lines.append(f"set material xlu:{str(new.xlu).lower()} {where}\n")
        if new.cull != row.cull:
            lines.append(f"set material cullmode:{new.cull} {where}\n")
    return tuple(after), lines


type Layers = dict[tuple[str, str], tuple[BrresLayer, ...]]


def _layer_edits(
    path: Path, before: bytes, edits: Sequence[MaterialEdit]
) -> tuple[Layers, list[str]]:
    """Every material's layers after the wrap edits, and the command lines that change one."""
    layers = _saved_layers(info := read_brres(before, path.name))
    pictures = {t.name for t in info.textures}
    lines: list[str] = []
    for edit in (edit for edit in edits if edit.wraps):
        key = (edit.model, edit.material)
        if not layers.get(key):
            raise AbmattError(path, f"material {edit.material!r} has no picture to wrap")
        layers[key] = tuple(_wrapped(path, edit, layer, pictures, lines) for layer in layers[key])
    return layers, list(dict.fromkeys(lines))  # one line edits every layer with that name


def _saved_layers(info: ModelInfo) -> Layers:
    """Every material's layers as an ABMatt save writes them."""
    mipmaps = {t.name: t.mipmaps for t in info.textures}
    return {
        (m.name, x.name): tuple(_saved(layer, mipmaps.get(layer.texture)) for layer in x.layers)
        for m in info.models
        for x in m.materials
    }


def _saved(layer: BrresLayer, mipmaps: int | None) -> BrresLayer:
    """``layer`` as any ABMatt save writes it (``minfilter_auto``, measured): a mipmap filter
    without mipmaps becomes ``linear``, ``near``/``linear`` with mipmaps ``lin_mip_lin``."""
    plain = layer.min_filter in ("near", "linear")
    if mipmaps == 0 and not plain:
        return replace(layer, min_filter="linear")
    if mipmaps and plain:
        return replace(layer, min_filter="lin_mip_lin")
    return layer


def layer_name_usable(name: str) -> bool:
    """An ABMatt ``layer:`` id can name it: a command-safe name that is not a number (ABMatt
    reads a number as a layer position)."""
    return _name_problem(name) is None


def _name_problem(name: str) -> str | None:
    try:
        int(name)
    except ValueError:
        return None if editable_name(name) else "has a space or a character ABMatt cannot use"
    return "is only a number, which ABMatt reads as a position"


def _wrapped(
    path: Path, edit: MaterialEdit, layer: BrresLayer, pictures: set[str], lines: list[str]
) -> BrresLayer:
    picture = f"the picture {layer.texture!r} (material {edit.material!r})"
    if problem := _name_problem(layer.texture):
        raise AbmattError(path, f"{picture} {problem}; rename the picture in Blender")
    if layer.texture not in pictures:
        raise AbmattError(path, f"{picture} is not in the model")
    new = replace(layer, wrap_s=edit.wrap_u or layer.wrap_s, wrap_t=edit.wrap_v or layer.wrap_t)
    where = _selector(edit.material, edit.model)
    for key, old, value in (
        ("uwrap", layer.wrap_s, new.wrap_s),
        ("vwrap", layer.wrap_t, new.wrap_t),
    ):
        if value != old:
            lines.append(f"set layer:{layer.texture} {key}:{value} {where}\n")
    return new


def _confirm_layers(source: Path, data: bytes, expected: Layers) -> None:
    info = read_brres(data, source.name)
    found = {(m.name, x.name): x.layers for m in info.models for x in m.materials}
    if found != expected:
        raise AbmattError(source, "it did not set the picture wrap as asked; nothing was changed")


def _written(work: Path, source: Path, name: str, before: bytes) -> bytes:
    data = (work / name).read_bytes()
    if not data.startswith(b"bres"):
        raise AbmattError(source, f"abmatt exited 0 but wrote no valid {name}", exit_code=0)
    if data == before:
        raise AbmattError(source, "abmatt exited 0 but did not change the archive", exit_code=0)
    return data


def _confirm(
    tool: AbmattRunner, work: Path, source: Path, name: str, expected: tuple[MaterialInfo, ...]
) -> tuple[MaterialInfo, ...]:
    table = tool.info(work, source, name)
    if table != expected:
        raise AbmattError(source, "the archive's info does not show the requested change")
    return table


def _existing(path: Path) -> Path:
    path = Path(path).resolve()
    if not path.is_file():
        raise AbmattError(path, "archive not found")
    return path


def edit_materials(
    archive: Path,
    edits: Sequence[MaterialEdit],
    *,
    executable: Path | None = None,
    wimgt: Path | None = None,
    timeout: float = 300,
    cancel: CancelToken | None = None,
) -> EditResult:
    """Set translucency, cull mode and/or texture wrap on named materials; the original is
    backed up."""
    _check_edits(archive, edits)
    path = _existing(archive)
    tool = runner(executable, wimgt, timeout, cancel)
    with stage("abmatt") as work:
        before = path.read_bytes()
        (work / "in.brres").write_bytes(before)
        wraps = any(edit.wraps for edit in edits)
        layers, layer_lines = _layer_edits(path, before, edits) if wraps else ({}, [])
        table = tool.info(work, path, "in.brres")
        expected, lines = _expected(path, table, edits)
        if not lines + layer_lines:
            return EditResult(path, changed=False, materials=table)
        commands = "".join(lines + layer_lines)
        (work / "edit.txt").write_text(commands, encoding="ascii", newline="\n")
        tool.run(work, path, ["-b", "in.brres", "-f", "edit.txt", "-o"])
        data = _written(work, path, "in.brres", before)
        materials = _confirm(tool, work, path, "in.brres", expected)
        if wraps:
            _confirm_layers(path, data, layers)
        return EditResult(deliver(path, data), changed=True, materials=materials)


def paste_material(
    copy: MaterialRef,
    onto: MaterialRef,
    *,
    executable: Path | None = None,
    wimgt: Path | None = None,
    timeout: float = 300,
    cancel: CancelToken | None = None,
) -> PasteResult:
    """Copy one material's settings and layers onto another (same or other archive)."""
    source, target = _existing(copy.archive), _existing(onto.archive)
    _check_names(target, copy.model, copy.material, onto.model, onto.material)
    if (source, copy.model, copy.material) == (target, onto.model, onto.material):
        raise AbmattError(target, "a material cannot be pasted onto itself")
    tool = runner(executable, wimgt, timeout, cancel)
    with stage("abmatt") as work:
        shutil.copyfile(source, work / "src.brres")
        before = target.read_bytes()
        (work / "dst.brres").write_bytes(before)
        donor = _find(source, tool.info(work, source, "src.brres"), copy.model, copy.material)
        table = tool.info(work, target, "dst.brres")
        row = _find(target, table, onto.model, onto.material)
        pasted = replace(donor, model=row.model, material=row.material)
        expected = tuple(pasted if item == row else item for item in table)
        commands = (
            f"copy material {_selector(copy.material, copy.model, 'src.brres')}\n"
            f"paste material {_selector(onto.material, onto.model, 'dst.brres')}\n"
        )
        (work / "paste.txt").write_text(commands, encoding="ascii", newline="\n")
        result = tool.run(
            work, target, ["-b", "src.brres", "-b", "dst.brres", "-f", "paste.txt", "-o"]
        )
        data = _written(work, target, "dst.brres", before)
        materials = _confirm(tool, work, target, "dst.brres", expected)
        removed = _REMOVED.search(result.stdout)
        names = re.findall(r"'([^']*)'", removed.group(1)) if removed else []
        return PasteResult(
            deliver(target, data),
            materials,
            tuple(sorted(names)),
            tuple(_WARN.findall(result.stdout)),
        )
