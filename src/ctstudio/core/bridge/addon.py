"""Where the bundled Blender add-on is, and the commit it is pinned to (P6-T02c1).

In a source checkout the add-on is the ``vendor/blender-mkw-utilities`` submodule beside
``src/``. An installed wheel has no bundled add-on yet (packaging is Phase 12): there this
points to a folder that does not exist, and ``require_addon`` says so (with the same words
for the export step and the mapping review).
``ADDON_COMMIT`` is the submodule pin, copied into every bridge job and its results so a
result names the add-on that made it; a test checks it against the pin.
"""

from __future__ import annotations

from pathlib import Path

from ctstudio.core.errors import ProjectError

ADDON_COMMIT = "ffa905f"
ADDON_FOLDER = "blender-mkw-utilities"


def addon_dir(base: Path | None = None) -> Path:
    """The bundled add-on's folder under ``base`` (default: the checkout this file is in)."""
    root = base if base is not None else Path(__file__).resolve().parents[4]
    return root / "vendor" / ADDON_FOLDER


class AddonMissing(ProjectError):
    """The bundled add-on is not where ``addon_dir`` says (no ``__init__.py`` there)."""


def require_addon(folder: Path) -> None:
    """``AddonMissing`` unless ``folder`` holds the add-on (the export step and the mapping
    review both refuse with these words)."""
    if not (folder / "__init__.py").is_file():
        raise AddonMissing(
            "The Blender add-on that comes with CT Studio is missing.",
            hint="Installed copies of CT Studio do not bundle it yet; use a source checkout "
            "and run `git submodule update --init`.",
            details=str(folder),
        )
