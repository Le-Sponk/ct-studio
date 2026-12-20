"""Preparing the course model's export for the import (P7-T05a1).

rszst reads only PNG pictures up to 1024 px a side, and goes by the file's extension: for a
JPG or TGA picture (or PNG data named ``.jpg``), or one with a side over 1024 px, it puts a
32x32 checkerboard in the texture's place and still exits 0 (measured 2026-12-20, TOOLS.md
"Pictures rszst cannot read become a stand-in"). So the import reads a copy of the export
made here, in one flat folder: every picture Pillow reads that is not PNG data named
``.png`` becomes one (in a mode PNG holds), pictures with a side over 1024 px are halved
until both fit (as ABMatt does on convert), and the rest are copied as they are. In the DAE
copy every ``<image>``'s ``<init_from>`` names its copy by its bare name (the folder is flat);
the rest of the DAE is kept byte for byte. The export itself is never changed. Blocking
(disk, Pillow).
"""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from xml.sax.saxutils import escape, unescape

from PIL import Image

from ctstudio.core.materials.dae_map import file_name

MAX_SIDE = 1024  # the largest texture side rszst reads (and the Wii draws)
PNG_MODES = frozenset({"1", "L", "LA", "P", "RGB", "RGBA", "I", "I;16"})  # saved as they are
type Done = Literal[
    "converted", "smaller", "unreadable", "too_large", "not_converted", "name_taken", "same_name"
]
# an <image>'s own <init_from> (a surface's names an image id, not a file)
_INIT_FROM = re.compile(
    r"(<image\b[^>]*>(?:(?!</image>).)*?<init_from>)([^<]*)(</init_from>)", re.S
)
_ENTITIES = {"&quot;": '"', "&apos;": "'"}


@dataclass(frozen=True)
class PictureNote:
    picture: str  # the export's picture file name
    done: Done
    text: str  # plain words for the build log and the card


@dataclass(frozen=True)
class PreparedPicture:
    copy: Path  # what the import reads
    size: tuple[int, int] | None  # the copy's size; None when Pillow cannot read it


@dataclass(frozen=True)
class PreparedExport:
    dae: Path  # the copy to import
    # by the export's picture file name, the first of each name in any letter case: look a
    # DAE's name up with casefold (or read the DAE copy, which names the copies)
    pictures: dict[str, PreparedPicture]
    notes: tuple[PictureNote, ...]


def prepare_export(dae: Path, pictures: Sequence[Path], work: Path) -> PreparedExport:
    """Copy ``dae`` and ``pictures`` (the files beside it it names) into ``work`` (created
    if needed; give a fresh folder), made readable for rszst as described above. ``OSError``
    when a file cannot be read or written."""
    work.mkdir(parents=True, exist_ok=True)
    taken = {picture.name.casefold() for picture in pictures}
    prepared: dict[str, PreparedPicture] = {}
    notes: list[PictureNote] = []
    first: dict[str, Path] = {}  # by name in any letter case: the folder is flat
    for picture in pictures:
        seen = first.get(picture.name.casefold())
        if seen is not None:  # given twice, or another file of that name
            notes.extend([] if _same_file(seen, picture) else [_note(picture, "same_name", "")])
            continue
        first[picture.name.casefold()] = picture
        prepared[picture.name], note = _prepared(picture, work, taken)
        notes.extend([note] if note else [])
    names = {old.casefold(): done.copy.name for old, done in prepared.items()}
    text = dae.read_bytes().decode("utf-8", "surrogateescape")  # byte for byte back
    target = work / dae.name
    target.write_bytes(_renamed(text, names).encode("utf-8", "surrogateescape"))
    return PreparedExport(target, prepared, tuple(notes))


def _prepared(
    picture: Path, work: Path, taken: set[str]
) -> tuple[PreparedPicture, PictureNote | None]:
    image, why = _opened(picture)
    if image is None:
        return PreparedPicture(_copied(picture, work), None), _note(picture, why, "")
    size, smaller = image.size, _fitted(image.size)
    named_png = picture.suffix.casefold() == ".png"
    if named_png and image.format == "PNG" and smaller == size:
        return PreparedPicture(_copied(picture, work), size), None
    name = picture.name if named_png else f"{picture.stem}.png"
    if not named_png and name.casefold() in taken:
        return PreparedPicture(_copied(picture, work), size), _note(picture, "name_taken", name)
    taken.add(name.casefold())
    try:
        _resized(_png_ready(image), smaller).save(work / name, "PNG")
    except (OSError, ValueError):  # a mode or picture PNG cannot hold
        (work / name).unlink(missing_ok=True)
        return PreparedPicture(_copied(picture, work), size), _note(picture, "not_converted", "")
    if smaller == size:
        return PreparedPicture(work / name, size), _note(picture, "converted", "")
    detail = f"{size[0]}x{size[1]} → {smaller[0]}x{smaller[1]}"
    return PreparedPicture(work / name, smaller), _note(picture, "smaller", detail)


def _opened(picture: Path) -> tuple[Image.Image | None, Done]:
    """The picture with its pixels read, or None and why."""
    try:
        with Image.open(picture) as image:
            image.load()
            return image, "converted"
    except Image.DecompressionBombError:
        return None, "too_large"
    except (OSError, ValueError):
        return None, "unreadable"


def _same_file(one: Path, other: Path) -> bool:
    try:
        return os.path.samefile(one, other)
    except OSError:
        return False


def _resized(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    return image if image.size == size else image.resize(size, Image.Resampling.LANCZOS)


def _png_ready(image: Image.Image) -> Image.Image:
    """``image`` in a mode PNG holds (CMYK, YCbCr and the like become RGB or RGBA)."""
    if image.mode in ("RGBa", "La"):  # alpha stored premultiplied (TIFF)
        image = image.convert(image.mode.upper())
    if image.mode in PNG_MODES:
        return image
    return image.convert("RGBA" if "A" in image.mode else "RGB")


def _fitted(size: tuple[int, int]) -> tuple[int, int]:
    width, height = size
    while width > MAX_SIDE or height > MAX_SIDE:
        width, height = max(1, width // 2), max(1, height // 2)
    return width, height


def _copied(picture: Path, work: Path) -> Path:
    target = work / picture.name
    shutil.copyfile(picture, target)
    return target


def _note(picture: Path, done: Done, detail: str) -> PictureNote:
    texts = {
        "converted": f"{picture.name} was converted to PNG, which the import reads.",
        "smaller": f"{picture.name} was made smaller ({detail}): textures are at most "
        f"{MAX_SIDE} px a side.",
        "unreadable": f"{picture.name} could not be read; it is passed on as it is, and the "
        "model may show a checkerboard in its place.",
        "too_large": f"{picture.name} is too large to read; it is passed on as it is, and the "
        "model may show a checkerboard in its place. Make it smaller in an image editor.",
        "not_converted": f"{picture.name} could not be converted to PNG; it is passed on as "
        "it is, and the model may show a checkerboard in its place. Save it as a PNG.",
        "name_taken": f"{picture.name} was not converted to PNG: {detail} already exists. "
        "Rename one of the pictures in Blender.",
        "same_name": f"Two pictures are named {picture.name}; only the first is used. Rename "
        "one of them in Blender.",
    }
    return PictureNote(picture.name, done, texts[done])


def _renamed(text: str, names: dict[str, str]) -> str:
    """``text`` with each ``<image>``'s ``<init_from>`` naming a prepared picture (by its
    name part, as ``dae_map`` reads it, in any letter case) changed to its copy's bare name;
    everything else byte for byte."""

    def swap(match: re.Match[str]) -> str:
        raw = match.group(2)
        new = names.get(file_name(unescape(raw, _ENTITIES)).casefold())
        if new is None or raw == escape(new):
            return match.group(0)
        return f"{match.group(1)}{escape(new)}{match.group(3)}"

    return _INIT_FROM.sub(swap, text)
