"""P7-T04a: the exported DAE's material → picture map (``core/materials/dae_map.py``)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from ctstudio.core.materials import dae_map
from ctstudio.core.materials.dae_map import DaeMaterial, DaeReadError, material_textures

pytestmark = pytest.mark.timeout(60)
FIXTURE = Path(__file__).resolve().parents[1] / "fakes" / "recordings" / "rszst" / "5.11.5"
DAE = FIXTURE / "inputs" / "course.dae"


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:  # any other exception type must fail the assertion below
        return exc


def test_the_fixture_dae() -> None:
    assert material_textures(DAE) == tuple(
        DaeMaterial(n, n, (f"{n}.png",)) for n in ("road", "grass", "fence", "water")
    )


COLLADA = (
    '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">{}</COLLADA>'
)


def written(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "course.dae"
    path.write_text('<?xml version="1.0" encoding="utf-8"?>\n' + COLLADA.format(body), "utf-8")
    return path


def test_names_paths_shared_pictures_and_no_picture(tmp_path: Path) -> None:
    body = (
        "<library_images>"
        '<image id="a"><init_from>tex/r%C3%B6ad%20one.png</init_from></image>'
        '<image id="b"><init_from>file:///C:/x/gl%C3%A4ss%20b.png</init_from></image>'
        '<image id="c"><init_from>C:\\tex\\road.png</init_from></image>'
        "</library_images><library_effects>"
        '<effect id="e1"><profile_COMMON><newparam sid="s"><surface type="2D">'
        '<init_from>a</init_from></surface></newparam><newparam sid="t"><surface type="2D">'
        '<init_from>b</init_from></surface></newparam><newparam sid="u"><surface type="2D">'
        "<init_from>a</init_from></surface></newparam></profile_COMMON></effect>"
        '<effect id="e2"><profile_COMMON/></effect>'
        '<effect id="e3"><profile_COMMON><newparam sid="s"><surface type="2D">'
        "<init_from> c </init_from></surface></newparam></profile_COMMON></effect>"
        "</library_effects><library_materials>"
        '<material id="Stra_e_1" name="Straße 1"><instance_effect url="#e1"/></material>'
        '<material id="bare"><instance_effect url="#e2"/></material>'
        '<material id="lost" name="lost"><instance_effect url="#nowhere"/></material>'
        '<material id="none" name="none"/>'
        '<material id="win" name="win"><instance_effect url="#e3"/></material>'
        "</library_materials>"
    )
    assert material_textures(written(tmp_path, body)) == (
        DaeMaterial("Straße 1", "Stra_e_1", ("r%C3%B6ad%20one.png", "gläss b.png")),
        DaeMaterial("bare", "bare", ()),
        DaeMaterial("lost", "lost", ()),
        DaeMaterial("none", "none", ()),
        DaeMaterial("win", "win", ("road.png",)),
    )


LAUGHS = (
    '<?xml version="1.0" encoding="utf-16"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa">'
    + "".join(
        f'<!ENTITY {c} "{("&" + p + ";") * 10}">'
        for p, c in zip("abcdefgh", "bcdefghi", strict=True)
    )
    + "]><COLLADA>&i;</COLLADA>"
)


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"not xml", "the file is damaged or not a model file"),
        (b"<?xml version='1.0'?><other/>", "it is not a model file the Blender add-on wrote"),
        (
            b"<!DOCTYPE x [<!ENTITY a 'b'>]><x>&a;</x>",
            "it is not a model file the Blender add-on wrote (extra",
        ),
        (
            LAUGHS.encode("utf-16"),
            "the file is damaged or not a model file",
        ),  # hidden from the check; expat refuses
    ],
)
def test_unreadable_dae(tmp_path: Path, data: bytes, reason: str) -> None:
    path = tmp_path / "course.dae"
    path.write_bytes(data)
    refused = outcome(lambda: material_textures(path))
    assert isinstance(refused, DaeReadError), refused
    assert refused.user_message.startswith(
        f"CT Studio could not read the exported model course.dae: {reason}"
    )
    assert refused.hint == "Export again from Blender (Build test), then try again."


def test_missing_and_huge_dae(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    missing = outcome(lambda: material_textures(tmp_path / "gone.dae"))
    assert isinstance(missing, DaeReadError), missing
    assert "could not read the exported model gone.dae" in missing.user_message
    path = written(tmp_path, "")
    monkeypatch.setattr(dae_map, "MAX_BYTES", path.stat().st_size)
    assert outcome(lambda: material_textures(path)) == ()
    monkeypatch.setattr(dae_map, "MAX_BYTES", path.stat().st_size - 1)
    huge = outcome(lambda: material_textures(path))
    assert isinstance(huge, DaeReadError), huge
    assert "larger than any course export" in huge.user_message
