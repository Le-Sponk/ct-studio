"""Small pictures of the course textures for the Textures window (P7-T03a).

``thumbnail`` makes a PNG of at most ``THUMB_SIZE`` px per side (shape kept, transparency
kept) in ``.ctstudio/thumbs/``, named by the BLAKE2b of the picture's bytes, and reuses it
while the picture is unchanged: an edited picture gets a new one, a renamed or copied one
shares it. Blocking (read, decode, write): call it from a worker. The folder is app-managed
and safe to delete (ARCHITECTURE §5); old thumbnails are not pruned (a few kB each).
"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

from ctstudio.core import fsutil
from ctstudio.core.errors import ProjectError
from ctstudio.core.textures.analyze import eight_bit, open_picture, read_picture

THUMB_SIZE = 64
THUMBS_DIR = ".ctstudio/thumbs"


def thumbnail(root: Path, picture: Path, *, size: int = THUMB_SIZE) -> Path:
    """The thumbnail of ``picture`` for the project at ``root``, made when missing.

    ``TextureReadError`` when the picture cannot be read or decoded; ``ProjectError`` when the
    thumbnails folder cannot be looked into or the thumbnail cannot be written."""
    data = read_picture(picture)
    key = hashlib.blake2b(data, digest_size=16).hexdigest()
    path = root / THUMBS_DIR / f"{key}-{size}.png"
    if _cached(path):
        return path
    with open_picture(picture, data) as opened:
        opened.draft("RGB", (size, size))  # JPEG: decode at a smaller scale; others: no-op
        opened.thumbnail((size, size))  # in the picture's own mode: no full-size copy
        small = eight_bit(opened).convert("RGBA")
    out = io.BytesIO()
    small.save(out, "PNG")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise _folder_error(path, exc) from exc
    fsutil.atomic_write_bytes(path, out.getvalue())
    return path


def _cached(path: Path) -> bool:
    try:
        return path.is_file()  # raises for e.g. a folder that may not be searched
    except OSError as exc:
        raise _folder_error(path, exc) from exc


def _folder_error(path: Path, exc: OSError) -> ProjectError:
    return ProjectError(
        f"Could not use the thumbnails folder: {path.parent}.",
        hint="Check folder permissions and available disk space, then try again.",
        details=f"path={path}; error={exc}",
    )
