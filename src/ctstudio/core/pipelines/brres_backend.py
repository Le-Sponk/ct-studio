"""The BRRES backend interface: how the course-model pipeline makes and adjusts models.

ADR-004 (spike S3b): RiiStudio's ``rszst`` imports and ABMatt post-processes, on Windows
and Linux alike. rszst cannot read a model ABMatt converted, so ABMatt output never goes
to rszst; it still reads an rszst model ABMatt only edited (measured 2026-12-13,
tests/integration/test_brres_reader_real.py). ABMatt alone is the fallback when rszst is
not set up (RiiStudio is never bundled; Linux needs a source build or Wine), so
``choose_backend`` takes rszst when it is there and ABMatt otherwise, on every platform.

ADR-012 (spike S4): captured material edits are reapplied while importing
(``ImportOptions.material_state``, rszst ``--preset-path``); no tool reapplies them onto a
finished model without risk (ABMatt's paste deletes textures on a name miss), so there is
no separate reapply call. ``inspect`` reads the archive itself (``formats.brres``), so it
works the same for every backend and for a model saved by BrawlCrate.

An operation a backend cannot do raises ``BackendUnsupported`` naming the backend and the
operation, never a silent no-op (ABMatt's ``set tex0 format`` exits 0 and changes nothing).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, get_args

from ctstudio.core.errors import CTStudioError
from ctstudio.core.formats.brres import CullMode, ModelInfo, WrapMode
from ctstudio.core.tools.wiimm_convert import ImageFormat

BackendId = Literal["rszst", "abmatt"]
Operation = Literal[
    "set_texture_formats",
    "capture_material_state",
    "apply_material_settings",
    "reapply_material_state",  # ImportOptions.material_state (P7-T01d)
    "optimize",  # release builds (P7-T05d)
    "run_material_commands",  # the project's ABMatt command file (P7-T06b1)
]
# Named as Settings → Tools names the tools (core.tools.registry).
BACKEND_NAMES: Mapping[BackendId, str] = {"rszst": "RiiStudio CLI", "abmatt": "ABMatt"}
# ABMatt changes materials for both backends and encodes its textures with wimgt.
POST_PROCESS_TOOLS = frozenset({"abmatt", "wimgt"})
# The tool ids each backend's import needs. The rszst backend also needs POST_PROCESS_TOOLS
# for apply_material_settings; without them that step raises BackendUnsupported with
# SET_UP_ABMATT (P7-T01b), it does not make the backend unusable.
# set_texture_formats on either backend: wimgt encodes, wszst swaps the TEX0 in (P7-T01c).
TEXTURE_TOOLS = frozenset({"wszst", "wimgt"})
BACKEND_TOOLS: Mapping[BackendId, frozenset[str]] = {
    "rszst": frozenset({"rszst"}),
    "abmatt": POST_PROCESS_TOOLS,
}
_PREFERENCE: tuple[BackendId, ...] = ("rszst", "abmatt")
_ACTIONS: Mapping[Operation, str] = {
    "set_texture_formats": "change texture formats",
    "capture_material_state": "capture material edits to reapply after the next export",
    "apply_material_settings": "change material settings (translucency and cull mode)",
    "reapply_material_state": "reapply captured material edits",
    "optimize": "optimise the model for the game",
    "run_material_commands": "run your ABMatt command file",
}
SET_UP_RSZST = (
    "Set up RiiStudio CLI in Settings → Tools (CT Studio then uses it for course models), "
    "or make this change by hand in BrawlCrate or RiiStudio."
)
SET_UP_ABMATT = (
    "Set up ABMatt and Wiimms Image Tool in Settings → Tools (CT Studio changes materials "
    "with them), or make this change by hand in BrawlCrate or RiiStudio."
)
SET_UP_WIIMM = (
    "Set up Wiimms SZS Tool and Wiimms Image Tool in Settings → Tools (CT Studio changes "
    "texture formats with them), or make this change by hand in BrawlCrate or RiiStudio."
)
MAX_MIPMAPS = 10  # a 1024 px texture has 10 smaller images down to 1 px
MAX_MIPMAP_SIZE = 1024  # textures larger than 1024 px get a warning (P7-T02)


class BackendUnsupported(CTStudioError):
    """This backend cannot do ``operation``; nothing was changed."""

    def __init__(self, backend: BackendId, operation: Operation, *, hint: str) -> None:
        self.backend: BackendId = backend
        self.operation: Operation = operation
        super().__init__(
            f"The {BACKEND_NAMES[backend]} model backend cannot {_ACTIONS[operation]}.",
            hint=hint,
        )


class NoBackend(CTStudioError):
    """Neither backend's tools are there, so no course model can be made."""

    def __init__(self) -> None:
        super().__init__(
            "No program that makes course models is set up.",
            hint="Set up RiiStudio CLI, or ABMatt with Wiimms Image Tool, in Settings → Tools; "
            "from a terminal, `ctstudio setup rszst` sets up RiiStudio CLI.",
        )


@dataclass(frozen=True)
class ImportOptions:
    """How ``import_model`` builds textures, and the captured edits it reapplies.

    The backends' own mipmap defaults differ (both make up to 4 smaller images, but rszst
    stops at 32 px and ABMatt at 8 px: 1 and 3 for a 64 px texture, S3b, P7-T01d), so the
    count is always given: at most ``mipmaps`` smaller images per texture, none below
    ``min_mipmap_size`` pixels.
    """

    mipmaps: int = 0
    min_mipmap_size: int = 8
    material_state: Path | None = None  # a capture_material_state folder (ADR-012)
    extra_args: tuple[str, ...] = ()  # the project's extra_import_args, checked (P7-T06b2)

    def __post_init__(self) -> None:
        _check_mipmaps(self.mipmaps)
        size = self.min_mipmap_size
        if type(size) is not int or not 1 <= size <= MAX_MIPMAP_SIZE or size & (size - 1):
            raise ValueError(
                f"min_mipmap_size must be a power of two from 1 to {MAX_MIPMAP_SIZE}, not {size!r}"
            )


@dataclass(frozen=True)
class CommandFile:
    """The project's ABMatt command file (P7-T06b1): its text, and its name as said to the
    user (relative to the project folder when inside it)."""

    text: str
    shown: str


@dataclass(frozen=True)
class MaterialSettings:
    """Settings for one material; ``None`` leaves that setting as it is."""

    model: str
    material: str
    translucent: bool | None = None
    cull: CullMode | None = None
    wrap_u: WrapMode | None = None  # every texture layer's wrap across / down (P7-T04c2)
    wrap_v: WrapMode | None = None


@dataclass(frozen=True)
class TextureSpec:
    """The format and mipmap count one texture should have, re-encoded from ``image``
    (the source picture, so a CMPR texture is never converted again)."""

    name: str
    format: ImageFormat
    mipmaps: int
    image: Path

    def __post_init__(self) -> None:
        if self.format not in (formats := get_args(ImageFormat)):
            raise ValueError(f"format must be one of {', '.join(formats)}, not {self.format!r}")
        _check_mipmaps(self.mipmaps)


def _check_mipmaps(mipmaps: int) -> None:
    if type(mipmaps) is not int or not 0 <= mipmaps <= MAX_MIPMAPS:
        raise ValueError(f"mipmaps must be a whole number from 0 to {MAX_MIPMAPS}, not {mipmaps!r}")


class BrresBackend(Protocol):
    """One way of making a model BRRES. Writers replace an existing file only after the
    tool succeeded, keeping a backup (``staging.deliver``), and return what the archive
    then holds.

    A backend is built for one build run from the run's found tool paths and its
    ``CancelToken`` (``core.build.node.BuildContext.cancel``) and passes that token to every
    tool it starts, so Cancel stops the tool. ``optimize`` is the release profile's step
    (P7-T05d): the same model, its meshes re-stripped for fewer facepoints (none gained on
    rszst's own models, measured P7-T05d1)."""

    @property
    def id(self) -> BackendId: ...

    def import_model(
        self, src: Path, dest: Path, model_name: str, options: ImportOptions
    ) -> ModelInfo: ...

    def inspect(self, brres: Path) -> ModelInfo: ...

    def apply_material_settings(
        self, brres: Path, settings: Sequence[MaterialSettings]
    ) -> ModelInfo: ...

    def set_texture_formats(self, brres: Path, specs: Sequence[TextureSpec]) -> ModelInfo: ...

    def run_material_commands(self, brres: Path, commands: CommandFile) -> ModelInfo: ...

    def capture_material_state(self, brres: Path, dest_dir: Path) -> tuple[Path, ...]: ...

    def optimize(self, brres: Path) -> ModelInfo: ...


def choose_backend(available: frozenset[str]) -> BackendId:
    """rszst when it is there, else ABMatt with wimgt (ADR-004, the same on every platform).

    ``available`` holds tool ids, e.g. ``core.tools.availability.available_tools()``.
    """
    for backend in _PREFERENCE:
        if BACKEND_TOOLS[backend] <= available:
            return backend
    raise NoBackend
