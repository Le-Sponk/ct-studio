"""The default BRRES backend (P7-T01b, ADR-004): RiiStudio's rszst imports, ABMatt edits.

* ``import_model``: ``riistudio.import_brres`` with the mipmap count always given (rszst's
  own defaults, a 32 px floor and up to 4 smaller images, would apply otherwise) and the
  captured-edits folder as ``--preset-path`` (ADR-012).
* ``inspect``: the archive is read by ``formats.brres`` (P7-T01a), no tool runs.
* ``apply_material_settings``: ``material_settings.apply_settings`` (ABMatt) on the rszst model
  (translucency, cull mode). ABMatt only edits it, so rszst still reads it afterwards and
  capture keeps working; this backend never converts with ABMatt, so it never hands an
  ABMatt conversion to rszst (S3b: rszst cannot read one).
* ``run_material_commands``: the project's ABMatt command file (``material_settings``,
  P7-T06b1); it needs ABMatt and wimgt like the settings.
* ``set_texture_formats``: ``texture_formats.set_formats`` (P7-T01c): wimgt encodes each
  source picture, wszst swaps the TEX0 files into the model; the materials are untouched.
* ``capture_material_state``: ``riistudio.dump_presets``, replacing earlier presets of the
  same materials (each kept as a backup).
* ``optimize``: ``riistudio.optimize`` in place (the model before it kept as a backup);
  materials, textures and captured edits stay as they were (measured P7-T05d1).

Without ABMatt and wimgt the backend is still chosen and imports, inspects and captures;
a material change then raises ``BackendUnsupported`` before any tool runs, and so does a
texture change without wszst and wimgt. Settings that set nothing need no tool.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from ctstudio.core.errors import ToolNotFound
from ctstudio.core.formats.brres import ModelInfo, read_model
from ctstudio.core.pipelines.brres_backend import (
    SET_UP_RSZST,
    BackendId,
    CommandFile,
    ImportOptions,
    MaterialSettings,
    TextureSpec,
)
from ctstudio.core.pipelines.material_settings import apply_settings, run_commands
from ctstudio.core.pipelines.texture_formats import set_formats
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.riistudio import dump_presets, import_brres, optimize


@dataclass(frozen=True)
class RszstBackend:
    """Built for one build run from its found tools (``BuildContext.tools``) and its cancel
    request, which every tool run receives."""

    tools: Mapping[str, ToolLocation]
    cancel: CancelToken

    def __post_init__(self) -> None:
        if "rszst" not in self.tools:
            raise ToolNotFound("RiiStudio CLI", hint=SET_UP_RSZST)

    @property
    def id(self) -> BackendId:
        return "rszst"

    def _rszst(self) -> Path | None:
        """The run's rszst. A Wine copy is left to the adapter, which starts it as
        ``wine rszst.exe`` in CT Studio's own prefix."""
        location = self.tools["rszst"]
        return location.path if location.launcher == "direct" else None

    def import_model(
        self, src: Path, dest: Path, model_name: str, options: ImportOptions
    ) -> ModelInfo:
        import_brres(
            src,
            dest,
            model_name=model_name,
            min_mip=options.min_mipmap_size,
            mipmaps=options.mipmaps,
            presets=options.material_state,
            extra=options.extra_args,
            overwrite=True,
            executable=self._rszst(),
            cancel=self.cancel,
        )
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
        presets = dump_presets(
            brres, dest_dir, overwrite=True, executable=self._rszst(), cancel=self.cancel
        )
        return tuple(presets)

    def optimize(self, brres: Path) -> ModelInfo:
        optimize(brres, brres, overwrite=True, executable=self._rszst(), cancel=self.cancel)
        return self.inspect(brres)
