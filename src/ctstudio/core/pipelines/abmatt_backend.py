"""The fallback BRRES backend (P7-T01d, ADR-004): ABMatt converts and edits, without rszst.

Chosen when RiiStudio CLI is not set up (``choose_backend``); ABMatt with wimgt converts,
packs and passes ``wszst check`` (S3b). A model whose mipmap counts match ABMatt's own
(up to 4, down to 8 px) needs nothing else; any other count also needs wszst and each
such texture's PNG picture at the texture's size, so a picture ABMatt resized (not a
power of two, or over 1024 px) is then refused, as are palette formats.

* ``import_model``: ``abmatt.convert_model``, which stages the DAE as ``<model>.dae`` (the
  MDL0 is named after the source file, ABMatt has no flag) and runs ``convert`` as arguments
  (``-c`` mangles multi-word commands; edits use a ``-f`` command file). ABMatt makes
  mipmaps down to 8 px, at most 4 (wimgt's defaults, measured 2026-12-14 on 8-1024 px
  pictures); ``set tex0 mipmapcount`` cannot replace that (it changes every texture whatever
  the selector and re-encodes from the compressed image, measured). So each texture whose
  count differs from what ``ImportOptions`` asks (rszst's rule, ``mipmaps_for``) is encoded
  again from its picture beside the DAE in ABMatt's format, through the texture route
  (``texture_formats.set_formats``), before the model is delivered once, with a backup.
  ABMatt names a texture after its picture's file name without the last extension
  (measured); two pictures that would give one name (``road.png``, ``road.jpg``) are
  refused rather than one guessed. Captured edits (``ImportOptions.material_state``) are
  refused before anything runs: only rszst reapplies presets, and ABMatt's paste deletes
  textures (ADR-012).
* ``inspect``: the archive is read by ``formats.brres``, no tool runs.
* ``apply_material_settings``: ``material_settings.apply_settings`` (ABMatt).
* ``set_texture_formats``: ``texture_formats.set_formats``. Measured on an ABMatt
  conversion (2026-12-14): the MDL0 comes back byte for byte, and ABMatt still reads and
  edits the result. ABMatt's own ``set tex0 format`` is a silent no-op (S3b).
* ``capture_material_state``: refused; only rszst captures presets (ADR-012).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import cast, get_args

from ctstudio.core.errors import ToolNotFound
from ctstudio.core.formats.brres import BrresTexture, ModelInfo, read_model
from ctstudio.core.pipelines.brres_backend import (
    BACKEND_TOOLS,
    SET_UP_ABMATT,
    SET_UP_RSZST,
    BackendId,
    BackendUnsupported,
    CommandFile,
    ImportOptions,
    MaterialSettings,
    TextureSpec,
)
from ctstudio.core.pipelines.material_settings import apply_settings, run_commands
from ctstudio.core.pipelines.texture_formats import TextureSpecError, set_formats
from ctstudio.core.tools.abmatt import convert_model
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.registry import TOOL_BY_ID
from ctstudio.core.tools.staging import collada_images, deliver, stage
from ctstudio.core.tools.wiimm_convert import ImageFormat

PALETTE_HINT = (
    "Set up RiiStudio CLI in Settings → Tools (it makes the mipmaps on import), or keep "
    "ABMatt's own: up to 4, down to 8 pixels."
)
SAME_NAME_HINT = (
    "Give the pictures different names (not only another extension) in Blender, then "
    "export the model again."
)


@dataclass(frozen=True)
class AbmattBackend:
    """Built for one build run from its found tools (``BuildContext.tools``) and its cancel
    request, which every tool run receives."""

    tools: Mapping[str, ToolLocation]
    cancel: CancelToken

    def __post_init__(self) -> None:
        if missing := sorted(BACKEND_TOOLS["abmatt"] - self.tools.keys()):
            raise ToolNotFound(TOOL_BY_ID[missing[0]].name, hint=SET_UP_ABMATT)

    @property
    def id(self) -> BackendId:
        return "abmatt"

    def import_model(
        self, src: Path, dest: Path, model_name: str, options: ImportOptions
    ) -> ModelInfo:
        if options.material_state is not None:
            raise BackendUnsupported(self.id, "reapply_material_state", hint=SET_UP_RSZST)
        with stage("abmatt") as work:
            model = work / "model.brres"
            convert_model(
                src,
                model,
                model_name=model_name,
                flags=options.extra_args,
                executable=self.tools["abmatt"].path,
                wimgt=self.tools["wimgt"].path,
                cancel=self.cancel,
            )
            specs = _mipmap_specs(read_model(model), Path(src), options)
            set_formats(self.id, model, specs, self.tools, self.cancel)
            deliver(Path(dest), model.read_bytes())
        return self.inspect(dest)

    def inspect(self, brres: Path) -> ModelInfo:
        return read_model(brres)

    def apply_material_settings(
        self, brres: Path, settings: Sequence[MaterialSettings]
    ) -> ModelInfo:
        apply_settings(self.id, brres, settings, self.tools, self.cancel)
        return self.inspect(brres)

    def set_texture_formats(self, brres: Path, specs: Sequence[TextureSpec]) -> ModelInfo:
        set_formats(self.id, brres, specs, self.tools, self.cancel)
        return self.inspect(brres)

    def run_material_commands(self, brres: Path, commands: CommandFile) -> ModelInfo:
        run_commands(self.id, brres, commands, self.tools, self.cancel)
        return self.inspect(brres)

    def capture_material_state(self, brres: Path, dest_dir: Path) -> tuple[Path, ...]:
        raise BackendUnsupported(self.id, "capture_material_state", hint=SET_UP_RSZST)

    def optimize(self, brres: Path) -> ModelInfo:
        """ABMatt has no optimiser, and rszst cannot read an ABMatt conversion (P7-T05d1)."""
        raise BackendUnsupported(self.id, "optimize", hint=SET_UP_RSZST)


def mipmaps_for(texture: BrresTexture, options: ImportOptions) -> int:
    """rszst's rule (measured on 5.11.5, TOOLS.md): at most ``options.mipmaps`` smaller
    images, none whose shorter side is below ``options.min_mipmap_size``."""
    halvings = (min(texture.width, texture.height) // options.min_mipmap_size).bit_length() - 1
    return max(0, min(options.mipmaps, halvings))


def _mipmap_specs(info: ModelInfo, dae: Path, options: ImportOptions) -> list[TextureSpec]:
    """A spec for each texture whose mipmap count differs from what ``options`` asks."""
    pictures: dict[str, list[Path]] = {}
    for reference in collada_images(dae.read_bytes()) or ():
        # ABMatt names a texture after its picture without the last extension (measured)
        pictures.setdefault(PurePosixPath(reference).stem, []).append(dae.parent / reference)
    return [
        _mipmap_spec(texture, count, pictures.get(texture.name, []), dae)
        for texture in info.textures
        if (count := mipmaps_for(texture, options)) != texture.mipmaps
    ]


def _mipmap_spec(texture: BrresTexture, count: int, pictures: list[Path], dae: Path) -> TextureSpec:
    """``texture`` again with ``count`` mipmaps, from its one picture. A name ABMatt made
    another way has no picture, which ``set_formats`` refuses as a missing ``<name>.png``."""
    named = f"Texture {texture.name!r}"
    if texture.format not in get_args(ImageFormat):
        raise TextureSpecError(
            f"{named} is in the {texture.format} format, which Wiimm's tool cannot make, so "
            "its mipmaps cannot be changed.",
            hint=PALETTE_HINT,
        )
    if len(pictures) > 1:
        listed = " and ".join(str(picture) for picture in pictures)
        message = f"{named} could come from more than one picture: {listed}."
        raise TextureSpecError(message, hint=SAME_NAME_HINT)
    picture = pictures[0] if pictures else dae.parent / f"{texture.name}.png"
    return TextureSpec(texture.name, cast(ImageFormat, texture.format), count, picture)
