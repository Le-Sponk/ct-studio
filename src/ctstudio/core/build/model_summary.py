"""What the course model card shows after a build (P7-T05c).

``course_model_summary`` reads, for a course model CT Studio makes (auto mode), the staged
``course_model.brres`` with CT Studio's own reader (its materials, textures and facepoints)
and its size, when the project's state says CT Studio made that very file with the current
settings (a manual file left staged before switching to auto is the user's own, not shown),
and the warnings its build step reported when it last ran (kept in the build cache, so they
are there after a restart and after a build that failed, was cancelled or skipped the step).
The counts are unknown when the reader cannot read the file CT Studio made: its size still
shows. It reads files, so the status thread calls it (``gui.status_service``), never
the GUI thread. None when the course model is not made by CT Studio or not made yet.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ctstudio.core.build.cache import BuildCache
from ctstudio.core.components.registry import COMPONENT_BY_ID
from ctstudio.core.components.state import GENERATED_DIR, load_state
from ctstudio.core.components.status import settings_key
from ctstudio.core.formats.brres import BrresReadError, ModelInfo, read_model
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.validation.issues import Issue

PART = "course_model"
STEP = f"stage:{PART}"


@dataclass(frozen=True)
class ModelSummary:
    size: int  # bytes
    materials: int | None  # None: the reader could not read the file
    textures: int | None
    facepoints: int | None
    warnings: tuple[Issue, ...] = ()  # what the build step reported when it last ran


def made_model(root: Path, manifest: Manifest, *, current: bool = True) -> Path | None:
    """The staged course model when CT Studio made it (in auto mode with the current settings
    when ``current``) and nobody changed it since; else None."""
    if manifest.components.course_model.mode != "auto":
        return None
    name = COMPONENT_BY_ID[PART].outputs[0]
    staged = root / GENERATED_DIR / name
    made = load_state(root).components.get(PART)
    if made is None or (current and made.settings != settings_key(manifest, PART)):
        return None  # not made by CT Studio (with these settings)
    kept = made.outputs.get(name)
    if kept is None or kept.compare(staged) != "same":
        return None  # gone, or not the file CT Studio made
    return staged


def built_model(root: Path, manifest: Manifest) -> ModelInfo | None:
    """What CT Studio's reader reads in the model CT Studio last built, whatever settings
    changed since (the Materials window's filters, which no setting changes; P7-T05e1 review);
    None when there is none or it cannot be read."""
    staged = made_model(root, manifest, current=False)
    if staged is None:
        return None
    try:
        return read_model(staged)
    except BrresReadError:
        return None


def course_model_summary(root: Path, manifest: Manifest) -> ModelSummary | None:
    """The staged course model's summary; None when CT Studio does not make it or has not."""
    staged = made_model(root, manifest)
    if staged is None:
        return None
    size = staged.stat().st_size
    warnings = BuildCache.load(root).issues(STEP)
    try:
        info = read_model(staged)
    except BrresReadError:
        return ModelSummary(size, None, None, None, warnings)
    materials = sum(len(model.materials) for model in info.models)
    facepoints = sum(model.facepoints for model in info.models)
    return ModelSummary(size, materials, len(info.textures), facepoints, warnings)
