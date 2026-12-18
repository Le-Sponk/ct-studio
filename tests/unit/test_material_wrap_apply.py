"""P7-T04c2: texture wrap applied through ABMatt ``set layer``, confirmed with the reader."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from ctstudio.core.formats.brres import BrresLayer, BrresMaterial, BrresModel, ModelInfo
from ctstudio.core.materials import rules as r
from ctstudio.core.materials.dae_map import DaeMaterial
from ctstudio.core.pipelines import material_settings
from ctstudio.core.pipelines.brres_backend import MaterialSettings
from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.core.tools import abmatt, abmatt_edit, staging
from ctstudio.core.tools.abmatt import AbmattError
from ctstudio.core.tools.abmatt_edit import MaterialEdit, edit_materials
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken
from ctstudio.core.tools.staging import ToolRun

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brres_build import Lay, Mat, Mdl, Tex, build

pytestmark = pytest.mark.timeout(60)
INFO = ">course->road\txlu:0 cull:inside\n  road:\tScale:(1.0, 1.0) Rot:0.0 Trans:(0.0, 0.0)\n" + (
    ">course->sky\txlu:0 cull:inside\n  sky:\tScale:(1.0, 1.0) Rot:0.0 Trans:(0.0, 0.0)\n"
)


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:  # any other exception type must fail the assertion below
        return exc


ROAD, SKY = Lay("road"), Lay("sky")


def archive(road: Lay = ROAD, sky: Lay = SKY, *more: Lay) -> bytes:
    """Two materials; every picture they use is in the archive with one mipmap."""
    names = dict.fromkeys(x.texture for x in (road, sky, *more) if x.texture)
    mats = (Mat("road", layers=(road, *more)), Mat("sky", layers=(sky,)))
    data, _ = build([Mdl("course", mats)], [Tex(name, images=2) for name in names])
    return data


def no_tool(*args: object, **kwargs: object) -> None:
    del args, kwargs


def scripted(
    monkeypatch: pytest.MonkeyPatch, written: bytes | None, after: str = INFO
) -> list[str]:
    """ABMatt's info, its edit (writing ``written``), its info again; returns edit.txt."""
    seen: list[str] = []
    replies: list[tuple[str, bytes | None]] = [(INFO, None), ("Wrote", written), (after, None)]

    def fake_run(cmd: object, cwd: Path, **_: object) -> ToolRun:
        del cmd
        if (cwd / "edit.txt").is_file():
            seen.append((cwd / "edit.txt").read_text(encoding="ascii"))
        stdout, data = replies.pop(0)
        if data is not None:
            (cwd / "in.brres").write_bytes(data)
        return ToolRun(0, stdout, "")

    monkeypatch.setattr(abmatt, "run_collecting", fake_run)
    monkeypatch.setattr(staging, "discover", no_tool)
    return seen


def edit(tmp_path: Path, before: bytes, edits: list[MaterialEdit]) -> object:
    path = tmp_path / "course_model.brres"
    path.write_bytes(before)
    return outcome(
        lambda: edit_materials(
            path, edits, executable=tmp_path / "abmatt", wimgt=tmp_path / "wimgt"
        )
    )


def test_wrap_lines_and_the_reader_check(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    after = archive(Lay("road", wrap_s=0, wrap_t=2), Lay("sky"), Lay("dirt", wrap_s=0, wrap_t=2))
    seen = scripted(monkeypatch, after)
    before = archive(Lay("road"), Lay("sky"), Lay("dirt", wrap_s=0))
    result = edit(
        tmp_path, before, [MaterialEdit("road", "course", wrap_u="clamp", wrap_v="mirror")]
    )
    assert isinstance(result, abmatt_edit.EditResult), result
    assert result.changed
    assert seen[:1] == [
        "set layer:road uwrap:clamp for ^road$ in model ^course$\n"
        "set layer:road vwrap:mirror for ^road$ in model ^course$\n"
        "set layer:dirt vwrap:mirror for ^road$ in model ^course$\n"
    ]
    assert (tmp_path / "course_model.brres").read_bytes() == after


@pytest.mark.parametrize(
    "written",
    [
        archive(Lay("road", wrap_s=0), Lay("sky", wrap_s=0)),  # reached another material
        archive(Lay("road")),  # did not change the wrap
        archive(Lay("road", wrap_s=0, min_filter=1)),  # changed something else on the layer
    ],
)
def test_a_wrong_wrap_edit_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, written: bytes
) -> None:
    scripted(monkeypatch, written + b"\0" * 4)  # never the archive it started from
    before = archive()
    refused = edit(tmp_path, before, [MaterialEdit("road", "course", wrap_u="clamp")])
    assert isinstance(refused, AbmattError), refused
    assert refused.user_message == (
        "ABMatt could not convert course_model.brres: it did not set the picture wrap as asked; "
        "nothing was changed"
    )
    assert (tmp_path / "course_model.brres").read_bytes() == before


def test_a_wrap_it_already_has_runs_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen = scripted(monkeypatch, None)
    result = edit(
        tmp_path, archive(Lay("road", wrap_s=0)), [MaterialEdit("road", "course", wrap_u="clamp")]
    )
    assert isinstance(result, abmatt_edit.EditResult), result
    assert not result.changed and seen == []


@pytest.mark.parametrize(
    ("edits", "reason"),
    [
        ([MaterialEdit("road", "course", wrap_u="wrap")], "wrap mode 'wrap' is not one of"),
        ([MaterialEdit("road", "course", wrap_v="")], "wrap mode '' is not one of"),
    ],
)
def test_bad_wrap_requests(tmp_path: Path, edits: list[MaterialEdit], reason: str) -> None:
    refused = edit(tmp_path, archive(), edits)
    assert isinstance(refused, AbmattError), refused
    assert reason in refused.user_message


def test_a_layer_abmatt_cannot_name(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    scripted(monkeypatch, None)
    before = archive(Lay("my road"))
    refused = edit(tmp_path, before, [MaterialEdit("road", "course", wrap_u="clamp")])
    assert isinstance(refused, AbmattError), refused
    assert refused.user_message.endswith(
        "the picture 'my road' (material 'road') has a space or a character ABMatt "
        "cannot use; rename the picture in Blender"
    )


def test_settings_become_edits(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls: list[list[MaterialEdit]] = []

    def recorded(path: Path, edits: list[MaterialEdit], **kwargs: object) -> None:
        del path, kwargs
        calls.append(list(edits))

    monkeypatch.setattr(material_settings, "edit_materials", recorded)
    tools = {n: ToolLocation(tmp_path / n, None, "path", "direct") for n in ("abmatt", "wimgt")}
    settings = [
        MaterialSettings("course", "road", wrap_u="clamp"),
        MaterialSettings("course", "sky", wrap_v="mirror", cull="none"),
        MaterialSettings("course", "plain"),
    ]
    material_settings.apply_settings("rszst", tmp_path / "m.brres", settings, tools, CancelToken())
    assert calls == [
        [
            MaterialEdit("road", "course", wrap_u="clamp"),
            MaterialEdit("sky", "course", cull="none", wrap_v="mirror"),
        ]
    ]


def layer(texture: str, s: str = "repeat", t: str = "repeat") -> BrresLayer:
    return BrresLayer(texture, s, t, "lin_mip_lin", "linear", -1.0)  # type: ignore[arg-type]


def imported(*materials: BrresMaterial) -> ModelInfo:
    return ModelInfo((BrresModel("course", materials, 1, 3, 1),), ())


DAE = (
    DaeMaterial("road", "road", ("road.png",)),
    DaeMaterial("rail", "rail", ("rail.png", "post.png")),
    DaeMaterial("bare", "bare", ()),
    DaeMaterial("my sign", "my_sign", ("sign.png",)),
)


def test_changes_set_only_the_wraps_that_differ() -> None:
    overrides = {
        "road": MaterialOverride(wrap_u="clamp"),
        "rail": MaterialOverride(wrap_u="clamp", wrap_v="clamp"),
        "bare": MaterialOverride(wrap_u="clamp"),  # no layers: nothing to wrap
    }
    rules = r.material_rules(DAE[:3], {}, overrides, naming="name")
    model = imported(
        BrresMaterial("road", False, "inside", (layer("road"),)),
        BrresMaterial(
            "rail", False, "inside", (layer("rail", "clamp", "clamp"), layer("post", "clamp"))
        ),
        BrresMaterial("bare", False, "inside"),
    )
    assert r.changes(rules, model, "course", "name") == r.Changes(
        (
            MaterialSettings("course", "road", wrap_u="clamp"),
            MaterialSettings("course", "rail", wrap_v="clamp"),
        ),
        (),
        (),
    )


def test_a_wrap_on_a_layer_abmatt_cannot_name_is_reported() -> None:
    rules = r.material_rules(
        DAE[3:], {}, {"my sign": MaterialOverride(wrap_u="clamp")}, naming="id"
    )
    named = imported(BrresMaterial("my_sign", False, "inside", (layer("my sign"),)))
    assert r.changes(rules, named, "course", "id") == r.Changes((), (), ("my sign",))
    plain = imported(BrresMaterial("my_sign", False, "inside", (layer("sign"),)))
    assert r.changes(rules, plain, "course", "id").settings == (
        MaterialSettings("course", "my_sign", wrap_u="clamp"),
    )
    culled = r.material_rules(DAE[3:], {}, {"my sign": MaterialOverride(cull="none")}, naming="id")
    assert r.changes(culled, named, "course", "id").settings == (  # no wrap: layers not named
        MaterialSettings("course", "my_sign", cull="none"),
    )


def test_a_wrap_on_a_numbered_picture_is_reported() -> None:
    rules = r.material_rules(DAE[:1], {}, {"road": MaterialOverride(wrap_u="clamp")}, naming="name")
    numbered = imported(BrresMaterial("road", False, "inside", (layer("12"),)))
    assert r.changes(rules, numbered, "course", "name") == r.Changes((), (), ("road",))


def textured(road: Lay, mipmaps: int) -> bytes:
    """A model whose road texture has ``mipmaps`` mipmaps (sky has none)."""
    mats = (Mat("road", layers=(road,)), Mat("sky", layers=(Lay("sky", min_filter=1),)))
    data, _ = build([Mdl("course", mats)], [Tex("road", images=mipmaps + 1), Tex("sky")])
    return data


def wrap_road(tmp_path: Path, before: bytes) -> object:
    return edit(tmp_path, before, [MaterialEdit("road", "course", wrap_u="clamp")])


@pytest.mark.parametrize(("code", "saved"), [(0, 0), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1)])
def test_a_save_drops_mipmap_filters_of_textures_without_mipmaps(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, code: int, saved: int
) -> None:
    """Measured: every ABMatt save writes such a layer's mipmap min filter as linear."""
    seen = scripted(monkeypatch, textured(Lay("road", wrap_s=0, min_filter=saved), 0))
    result = wrap_road(tmp_path, textured(Lay("road", min_filter=code), 0))
    assert isinstance(result, abmatt_edit.EditResult), result
    assert seen[:1] == ["set layer:road uwrap:clamp for ^road$ in model ^course$\n"]


@pytest.mark.parametrize(("code", "saved"), [(0, 5), (1, 5), (2, 2), (3, 3), (4, 4), (5, 5)])
def test_a_save_gives_textures_with_mipmaps_a_mipmap_filter(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, code: int, saved: int
) -> None:
    """Measured: near/linear on a texture with mipmaps is saved as lin_mip_lin."""
    scripted(monkeypatch, textured(Lay("road", wrap_s=0, min_filter=saved), 2))
    result = wrap_road(tmp_path, textured(Lay("road", min_filter=code), 2))
    assert isinstance(result, abmatt_edit.EditResult), result


@pytest.mark.parametrize("code", [0, 1])
def test_a_plain_filter_left_on_a_texture_with_mipmaps_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, code: int
) -> None:
    scripted(monkeypatch, textured(Lay("road", wrap_s=0, min_filter=code), 2))
    refused = wrap_road(tmp_path, textured(Lay("road", min_filter=code), 2))
    assert isinstance(refused, AbmattError), refused


def test_a_texture_with_mipmaps_keeps_its_filter(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    scripted(monkeypatch, textured(Lay("road", wrap_s=0, min_filter=1), 2))
    refused = wrap_road(tmp_path, textured(Lay("road", min_filter=5), 2))
    assert isinstance(refused, AbmattError), refused


def test_a_picture_missing_from_the_model_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """ABMatt would rename or drop such a layer (``rename_unknown_refs``)."""
    seen = scripted(monkeypatch, None)
    data, _ = build([Mdl("course", (Mat("road", layers=(ROAD, Lay("gone"))),))], [Tex("road")])
    refused = wrap_road(tmp_path, data)
    assert isinstance(refused, AbmattError), refused
    assert refused.user_message.endswith("the picture 'gone' (material 'road') is not in the model")
    assert seen == []


def test_another_material_with_a_missing_picture_is_expected_unchanged(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Without a texture there is no mipmap count, so its filter is expected as it was (only
    the edited material's pictures must exist; PHASE_13 covers the rest)."""
    mats = (Mat("road", layers=(ROAD,)), Mat("sky", layers=(Lay("gone"),)))
    before, _ = build([Mdl("course", mats)], [Tex("road", images=2)])
    written, _ = build(
        [Mdl("course", (Mat("road", layers=(Lay("road", wrap_s=0),)), mats[1]))],
        [Tex("road", images=2)],
    )
    scripted(monkeypatch, written)
    result = wrap_road(tmp_path, before)
    assert isinstance(result, abmatt_edit.EditResult), result


def test_one_line_for_layers_with_the_same_picture(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen = scripted(monkeypatch, archive(Lay("road", wrap_s=0), SKY, Lay("road", wrap_s=0)))
    result = wrap_road(tmp_path, archive(ROAD, SKY, ROAD))
    assert isinstance(result, abmatt_edit.EditResult), result
    assert seen[:1] == ["set layer:road uwrap:clamp for ^road$ in model ^course$\n"]


@pytest.mark.parametrize("name", ["1", "007", "+2", "1_0"])
def test_a_number_cannot_name_a_layer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    seen = scripted(monkeypatch, None)
    refused = wrap_road(tmp_path, archive(Lay(name)))
    assert isinstance(refused, AbmattError), refused
    assert refused.user_message.endswith(
        f"the picture {name!r} (material 'road') is only a number, which ABMatt reads as a "
        "position; rename the picture in Blender"
    )
    assert seen == []
    assert not abmatt_edit.layer_name_usable(name)
    assert abmatt_edit.layer_name_usable("road1")
    assert not abmatt_edit.layer_name_usable("a b")


def test_a_material_without_pictures_cannot_be_wrapped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    data, _ = build([Mdl("course", (Mat("road"), Mat("sky", layers=(SKY,))))])
    seen = scripted(monkeypatch, None)
    refused = wrap_road(tmp_path, data)
    assert isinstance(refused, AbmattError), refused
    assert refused.user_message.endswith("material 'road' has no picture to wrap")
    missing = edit(tmp_path, data, [MaterialEdit("gone", "course", wrap_u="clamp")])
    assert isinstance(missing, AbmattError), missing
    assert missing.user_message.endswith("material 'gone' has no picture to wrap")
    assert seen == []
