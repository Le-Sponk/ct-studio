"""Which pictures each material of an exported DAE uses (P7-T04a).

The course model's DAE comes from the Blender add-on (``vendor/blender-mkw-utilities``,
``export_dae.py``): ``<material name>`` → ``<instance_effect url="#effect">`` → the effect's
``<surface><init_from>image id</init_from></surface>`` → ``<image><init_from>file</init_from>``.
The add-on writes the picture file name beside the DAE; only the name part is kept, as the
export manifest lists it. A material without a picture maps to no textures. Blocking (disk).

The two backends name the BRRES material differently (measured 2026-12-18, TOOLS.md): rszst
after the DAE material's ``name`` (Blender's name without a ``.001`` suffix, e.g. "Road
Main"), ABMatt after its ``id`` (the add-on's safe form: "Road_Main"). Both are kept.
"""

from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import unquote

from ctstudio.core.errors import CTStudioError

_NS = "{http://www.collada.org/2005/11/COLLADASchema}"
MAX_BYTES = 256 * 1024 * 1024  # a larger DAE is not one the add-on wrote for a course


class DaeReadError(CTStudioError):
    """The exported DAE cannot be read; nothing was changed."""

    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(
            f"CT Studio could not read the exported model {path.name}: {reason}.",
            hint="Export again from Blender (Build test), then try again.",
            details=f"path={path}",
        )


@dataclass(frozen=True)
class DaeMaterial:
    name: str  # Blender's name without a .001 suffix; rszst names the BRRES material after it
    id: str  # the DAE id; ABMatt names the BRRES material after it
    textures: tuple[str, ...]  # picture file names, in the DAE's order


def material_textures(dae: Path) -> tuple[DaeMaterial, ...]:
    """Each material of the DAE with the picture file names it uses, in the DAE's order."""
    root = _root(dae)
    effects = _effects(root, _images(root))
    found: list[DaeMaterial] = []
    for material in root.iter(f"{_NS}material"):
        ident = material.get("id") or ""
        link = material.find(f"{_NS}instance_effect")
        url = link.get("url", "") if link is not None else ""
        textures = effects.get(url.removeprefix("#"), ())
        found.append(DaeMaterial(material.get("name") or ident, ident, textures))
    return tuple(found)


def _images(root: ElementTree.Element) -> dict[str, str]:
    """Image id → picture file name."""
    return {
        image.get("id", ""): _file_name(image.findtext(f"{_NS}init_from") or "")
        for image in root.iter(f"{_NS}image")
    }


def _effects(root: ElementTree.Element, images: dict[str, str]) -> dict[str, tuple[str, ...]]:
    """Effect id → the picture file names its surfaces use, once each."""
    found: dict[str, tuple[str, ...]] = {}
    for effect in root.iter(f"{_NS}effect"):
        refs = ((s.findtext(f"{_NS}init_from") or "").strip() for s in effect.iter(f"{_NS}surface"))
        found[effect.get("id", "")] = tuple(dict.fromkeys(images[r] for r in refs if r in images))
    return found


def _root(dae: Path) -> ElementTree.Element:
    try:
        size = dae.stat().st_size
        if size > MAX_BYTES:
            raise DaeReadError(dae, f"it is {size} bytes, larger than any course export")
        data = dae.read_bytes()
    except OSError as exc:
        raise DaeReadError(dae, exc.strerror or type(exc).__name__) from exc
    if b"<!DOCTYPE" in data:
        raise DaeReadError(dae, "it is not a model file the Blender add-on wrote (extra header)")
    try:
        # The add-on writes UTF-8 without a document type (refused above). Other encodings can
        # hide one from that check; expat (2.6+, bundled with Python 3.12) still refuses
        # runaway entity expansion and never loads external entities.
        root = ElementTree.fromstring(data)  # noqa: S314
    except ElementTree.ParseError as exc:
        raise DaeReadError(dae, f"the file is damaged or not a model file ({exc})") from exc
    if root.tag != f"{_NS}COLLADA":
        raise DaeReadError(dae, "it is not a model file the Blender add-on wrote")
    return root


def _file_name(reference: str) -> str:
    """The file name part of an ``init_from`` (a name, a relative path or a file URL)."""
    text = reference.strip()
    if text.startswith("file://"):  # a URI is %-escaped; a plain name is the file's own
        text = unquote(text.removeprefix("file://"))
    return PureWindowsPath(PurePosixPath(text).name).name
