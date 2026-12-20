"""The Materials window's read-only Filter and LOD bias cells (P7-T05e1).

They come from the course model CT Studio last built (``MaterialsSnapshot.built``, the
reader's texture layers): CT Studio does not set them, so they are what the import gave or
what BrawlCrate edits kept. A built material is found under the material's Blender name
(RiiStudio CLI) or its DAE id (ABMatt), whichever names more of them.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from ctstudio.core.formats.brres import BrresLayer, MinFilter
from ctstudio.core.materials.rules import MaterialRule, Naming

FILTER_TIP = (
    "How the pictures look up close and from far away, as last built: smooth or sharp, and "
    "whether smaller copies (mipmaps) take over in the distance. CT Studio does not change "
    "it; BrawlCrate can."
)
LOD_TIP = (
    "When the smaller copies take over, as last built: below 0 later (sharper, may shimmer), "
    "above 0 sooner (blurrier). CT Studio does not change it; BrawlCrate can."
)
NOT_BUILT = "After a build"
NOT_BUILT_TIP = (
    "Known after CT Studio builds the course model (none is built yet, or the last one was "
    "changed outside CT Studio)."
)
NOT_IN_BUILD = "Not in the build"
NOT_IN_BUILD_TIP = "The last build has no material of this name: build again to see it."
NO_PICTURES = "—"
NO_PICTURES_TIP = "The material uses no pictures."
VARIES = "Varies"
KEPT = "As last built; CT Studio does not change it (BrawlCrate can)."
MIN_WORDS: Mapping[MinFilter, str] = {
    "near": "Sharp",
    "linear": "Smooth",
    "near_mip_near": "Sharp, mipmaps",
    "lin_mip_near": "Smooth, mipmaps",
    "near_mip_lin": "Sharp, blended mipmaps",
    "lin_mip_lin": "Smooth, blended mipmaps",
}
type Built = Mapping[str, tuple[BrresLayer, ...]]  # BRRES material name → its layers
type Layers = tuple[BrresLayer, ...] | None  # None: the build has no such material
type Cell = tuple[str, str]  # (text, tooltip)


def built_layers(built: Built | None, rules: Sequence[MaterialRule]) -> tuple[Layers, ...] | None:
    """Each rule's layers in the built model; None when nothing is built."""
    if built is None:
        return None

    def found(naming: Naming) -> int:
        return sum(rule.key(naming) in built for rule in rules)

    naming: Naming = "id" if found("id") > found("name") else "name"
    return tuple(built.get(rule.key(naming)) for rule in rules)


def filter_words(layer: BrresLayer) -> str:
    words = MIN_WORDS[layer.min_filter]
    return words if layer.mag_filter == "linear" else f"{words}; blocky up close"


def bias_words(layer: BrresLayer) -> str:
    return f"{layer.lod_bias:g}"


def cells(layers: Layers, *, built: bool) -> tuple[Cell, Cell]:
    """The Filter and LOD bias cells of one row."""
    if not built:
        return (NOT_BUILT, NOT_BUILT_TIP), (NOT_BUILT, NOT_BUILT_TIP)
    if layers is None:
        return (NOT_IN_BUILD, NOT_IN_BUILD_TIP), (NOT_IN_BUILD, NOT_IN_BUILD_TIP)
    if not layers:
        return (NO_PICTURES, NO_PICTURES_TIP), (NO_PICTURES, NO_PICTURES_TIP)
    return _cell(layers, filter_words), _cell(layers, bias_words)


def _cell(layers: tuple[BrresLayer, ...], words: Callable[[BrresLayer], str]) -> Cell:
    texts = [words(layer) for layer in layers]
    shown = texts[0] if len(set(texts)) == 1 else VARIES
    named = zip(layers, texts, strict=True)
    lines = [f"{layer.texture or '(no picture)'}: {text}" for layer, text in named]
    return shown, "\n".join([*lines, KEPT])
