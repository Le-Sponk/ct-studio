"""Swap textures inside a BRRES with Wiimm's wszst (P7-T01c).

Measured on wszst 2.42a (2026-12-14, Windows; docs/reference/TOOLS.md):

* ``wszst extract in.brres --dest x`` writes one file per texture,
  ``x/Textures(NW4R)/<name>``, and ``wszst create x --dest out.brres`` rebuilds the archive
  from the folder byte for byte when nothing was changed.
* A TEX0 file put in place of one of them comes back as that texture (named after the file,
  not after the name inside the TEX0, which wszst keeps as it is: ABMatt finds textures by
  that inside name, so the caller writes each TEX0 under its texture's name, P7-T01d); the
  model, the other textures and animation folders
  (an SRT0 from captured presets) are copied as they were, so material edits stay and rszst
  still reads the archive. The rebuild check therefore also requires each swapped
  texture's TEX0 to hold its entry's name (``texture_names``).
* ``create`` encodes textures from PNG files it finds beside them; ``--no-encode`` stops that,
  so only the given TEX0 files go in.
* ``create`` silently leaves out a file that is missing from the folder (and dot-names), so
  the rebuilt archive must hold the same entries in every folder and the same models, each
  swapped texture as its TEX0 file says and every other texture as it was.
"""

from __future__ import annotations

import shutil
from collections.abc import Collection, Mapping
from pathlib import Path

from ctstudio.core.errors import CTStudioError
from ctstudio.core.formats.brres import (
    TEXTURES,
    BrresTexture,
    ModelInfo,
    folder_entries,
    read_archive,
    read_brres,
    read_tex0,
    texture_names,
)
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.staging import deliver, stage
from ctstudio.core.tools.wiimm import invoke, raise_on_error

UNKNOWN_HINT = "Export the model from Blender again, or remove the settings for that texture."
TOOL_HINT = (
    "Try again. If it happens again, change the texture formats by hand in BrawlCrate or "
    "RiiStudio, and report the problem."
)
_UNCHANGED = "nothing was changed"


class TextureSwapError(CTStudioError):
    """wszst could not swap the textures as asked; the archive was not changed."""


def _tool_failed(what: str, details: str = "") -> TextureSwapError:
    return TextureSwapError(f"Wiimm's tool {what}; {_UNCHANGED}.", hint=TOOL_HINT, details=details)


def _wszst(
    brres: Path,
    args: list[str],
    work: Path,
    executable: Path | None,
    timeout: float,
    cancel: CancelToken | None,
) -> None:
    raise_on_error(invoke(executable, args, work, timeout, cancel), brres, (0,))


def _put(brres: Path, folder: Path, tex0s: Mapping[str, Path]) -> None:
    """Copy each TEX0 over the file wszst extracted for that texture."""
    for name, tex0 in tex0s.items():
        target = folder / name
        if target.parent != folder or not target.is_file():
            raise _tool_failed(f"could not put the new texture {name!r} into {brres.name}")
        shutil.copyfile(tex0, target)


def _sorted(textures: tuple[BrresTexture, ...]) -> list[BrresTexture]:
    return sorted(textures, key=lambda t: (t.name, t.width, t.height, t.format, t.mipmaps))


def _expected(brres: Path, before: ModelInfo, tex0s: Mapping[str, Path]) -> list[BrresTexture]:
    """What the textures must be after the swap; a TEX0 that cannot be read is refused."""
    names = {texture.name for texture in before.textures}
    if unknown := sorted(set(tex0s) - names):
        raise TextureSwapError(
            f"{brres.name} has no texture named {unknown[0]!r}; {_UNCHANGED}.", hint=UNKNOWN_HINT
        )
    new = {name: read_tex0(read_archive(path), name, path.name) for name, path in tex0s.items()}
    return _sorted(tuple(new.get(t.name, t) for t in before.textures))


def _check_rebuild(
    brres: Path,
    old: bytes,
    data: bytes,
    expected: list[BrresTexture],
    swapped: Collection[str],
) -> None:
    before, after = read_brres(old, brres.name), read_brres(data, brres.name)
    folders = folder_entries(old, brres.name), folder_entries(data, brres.name)
    if folders[0] != folders[1] or after.models != before.models:
        detail = f"folders before {folders[0]}, after {folders[1]}"
        raise _tool_failed(f"changed more than the textures in {brres.name}", detail)
    if _sorted(after.textures) != expected:
        detail = f"textures expected {expected}, got {after.textures}"
        raise _tool_failed(f"did not rebuild the textures of {brres.name} as asked", detail)
    inner = texture_names(data, brres.name)
    if wrong := sorted(name for name in swapped if inner.get(name) != name):
        detail = f"its TEX0 holds the name {inner.get(wrong[0])!r}"
        raise _tool_failed(f"did not keep the name of texture {wrong[0]!r} in {brres.name}", detail)


def replace_textures(
    brres: Path,
    tex0s: Mapping[str, Path],
    *,
    executable: Path | None = None,
    timeout: float = 300,
    cancel: CancelToken | None = None,
) -> Path:
    """Put each TEX0 file of ``tex0s`` into ``brres`` in place of the texture of that name.

    The archive is replaced only when the rebuilt one holds what it should (see the module
    docstring), keeping a backup (``staging.deliver``).
    """
    brres = Path(brres).resolve()
    old = read_archive(brres)
    expected = _expected(brres, read_brres(old, brres.name), tex0s)
    with stage("wszst") as work:
        (work / "in.brres").write_bytes(old)
        _wszst(brres, ["extract", "in.brres", "--dest", "x"], work, executable, timeout, cancel)
        _put(brres, work / "x" / TEXTURES, tex0s)
        args = ["create", "x", "--dest", "out.brres", "--no-encode"]
        _wszst(brres, args, work, executable, timeout, cancel)
        if not (work / "out.brres").is_file():
            raise _tool_failed(f"did not rebuild {brres.name}")
        data = (work / "out.brres").read_bytes()
    _check_rebuild(brres, old, data, expected, tex0s.keys())
    return deliver(brres, data)
