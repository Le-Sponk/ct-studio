"""Where the bundled Blender add-on is, and the commit it is pinned to (P6-T02c1).

In a source checkout the add-on is the ``vendor/blender-mkw-utilities`` submodule beside
``src/``. An installed wheel has no bundled add-on yet (packaging is Phase 12): there this
points to a folder that does not exist, and the mapping service says so.
``ADDON_COMMIT`` is the submodule pin, copied into every bridge job and its results so a
result names the add-on that made it; a test checks it against the pin.
"""

from __future__ import annotations

from pathlib import Path

ADDON_COMMIT = "ffa905f"
ADDON_FOLDER = "blender-mkw-utilities"


def addon_dir(base: Path | None = None) -> Path:
    """The bundled add-on's folder under ``base`` (default: the checkout this file is in)."""
    root = base if base is not None else Path(__file__).resolve().parents[4]
    return root / "vendor" / ADDON_FOLDER
