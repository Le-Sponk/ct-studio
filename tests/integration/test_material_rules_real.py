"""P7-T04a: material rules applied by both BRRES backends on the fixture model, real tools.

Rules come from the fixture's exported DAE (its material → picture map), the pictures' alpha
classes (road and grass solid, fence a cut-out, water see-through) and a manifest's overrides;
only the settings the imported model lacks are applied, and the result is checked through
``inspect`` (the T01a reader).
"""

from __future__ import annotations

import shutil
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from ctstudio.core.formats.brres import ModelInfo, read_model
from ctstudio.core.materials.dae_map import material_textures
from ctstudio.core.materials.rules import NAMING, Changes, changes, material_rules
from ctstudio.core.pipelines.abmatt_backend import AbmattBackend
from ctstudio.core.pipelines.backends import backend_for
from ctstudio.core.pipelines.brres_backend import BrresBackend, ImportOptions, MaterialSettings
from ctstudio.core.pipelines.rszst_backend import RszstBackend
from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.core.textures.analyze import AlphaClass, TextureAnalysis, TextureAnalyzer
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_paths as tp  # type: ignore[reportMissingImports] - scripts path inserted above

INPUTS = ROOT / "tests" / "fakes" / "recordings" / "rszst" / "5.11.5" / "inputs"
FILES = ("course.dae", "road.png", "grass.png", "fence.png", "water.png")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(300),
    pytest.mark.skipif(
        not tp.ABMATT.is_file() or not tp.WIMGT.is_file() or not tp.WSZST.is_file(),
        reason="Requires ABMatt 1.3.2 and Wiimm 2.42a",
    ),
]


def _found(path: Path) -> ToolLocation:
    return ToolLocation(path, None, "path", "direct")


def rszst() -> BrresBackend:
    tools = {
        name: _found(p)
        for name, p in (("rszst", tp.RSZST), ("abmatt", tp.ABMATT), ("wimgt", tp.WIMGT))
    }
    return RszstBackend(tools, CancelToken())


def abmatt() -> BrresBackend:
    names = {"abmatt": tp.ABMATT, "wimgt": tp.WIMGT, "wszst": tp.WSZST}
    made = backend_for({n: _found(p) for n, p in names.items()}, CancelToken())
    assert isinstance(made, AbmattBackend), made
    return made


BACKENDS = [
    pytest.param(
        rszst,
        id="rszst",
        marks=pytest.mark.skipif(not tp.RSZST.is_file(), reason="pinned rszst not bootstrapped"),
    ),
    pytest.param(abmatt, id="abmatt"),
]


def outcome[T](call: Callable[[], T]) -> T | Exception:
    try:
        return call()
    except Exception as exc:  # any other exception type must fail the assertion below
        return exc


@pytest.fixture
def dae(tmp_path: Path) -> Path:
    folder = tmp_path / "model é"
    folder.mkdir()
    for name in FILES:
        shutil.copyfile(INPUTS / name, folder / name)
    return folder / "course.dae"


def materials(info: ModelInfo) -> list[tuple[str, bool, str]]:
    [model] = info.models
    return sorted((m.name, m.translucent, m.cull) for m in model.materials)


@pytest.mark.parametrize("make", BACKENDS)
def test_rules_reach_the_model(dae: Path, make: Callable[[], BrresBackend]) -> None:
    backend = make()
    brres = dae.parent / "course_model.brres"
    imported = backend.import_model(dae, brres, "course", ImportOptions(2, 8))
    assert materials(imported) == [
        (n, False, "inside") for n in ("fence", "grass", "road", "water")
    ]
    pictures = sorted(dae.parent.glob("*.png"))
    alpha: dict[str, AlphaClass] = {
        p.name: a.alpha
        for p, a in zip(pictures, TextureAnalyzer().analyze_all(pictures), strict=True)
        if isinstance(a, TextureAnalysis)
    }
    overrides = {
        "road": MaterialOverride(cull="none"),
        "grass": MaterialOverride(transparency="translucent", cull="back"),
        "fence": MaterialOverride(transparency="auto"),
    }
    rules = material_rules(material_textures(dae), alpha, overrides, naming=NAMING[backend.id])
    found = changes(rules, imported, "course", NAMING[backend.id])
    assert found.absent == ()
    settings = found.settings
    assert settings == (
        MaterialSettings("course", "road", translucent=None, cull="none"),
        MaterialSettings("course", "grass", translucent=True, cull="outside"),
        MaterialSettings("course", "water", translucent=True, cull=None),
    )
    edited = outcome(lambda: backend.apply_material_settings(brres, settings))
    assert isinstance(edited, ModelInfo), edited
    expected = [
        ("fence", False, "inside"),  # a cut-out stays solid (no alpha test yet)
        ("grass", True, "outside"),
        ("road", False, "none"),
        ("water", True, "inside"),
    ]
    assert materials(edited) == expected
    assert materials(read_model(brres)) == expected
    assert changes(rules, read_model(brres), "course", NAMING[backend.id]) == Changes(
        (), (), ()
    )  # nothing left


# As the add-on writes them (``_safe_id``): id = name with spaces and dots made ``_``,
# non-ASCII letters kept. ABMatt 1.3.2 cannot import a non-ASCII id at all (measured
# 2026-12-18, exit -1; TOOLS.md), so the ABMatt case leaves "fence" as it is.
RENAMED = {
    "road": ("Road_Main", "Road Main"),
    "grass": ("grass_v2", "grass.v2"),
    "fence": ("Zaun_ü", "Zaun ü"),
}


@pytest.mark.parametrize("make", BACKENDS)
def test_rules_find_renamed_materials(dae: Path, make: Callable[[], BrresBackend]) -> None:
    backend = make()
    naming = NAMING[backend.id]
    renamed = RENAMED if naming == "name" else {k: v for k, v in RENAMED.items() if k != "fence"}
    text = dae.read_text(encoding="utf-8")
    for old_id, (ident, name) in renamed.items():
        old = f'<material id="{old_id}" name="{old_id}">'
        assert text.count(old) == 1, old
        text = text.replace(old, f'<material id="{ident}" name="{name}">')
        text = text.replace(
            f'symbol="{old_id}" target="#{old_id}"', f'symbol="{ident}" target="#{ident}"'
        )
        text = text.replace(f'material="{old_id}"', f'material="{ident}"')
    dae.write_text(text, encoding="utf-8")
    brres = dae.parent / "course_model.brres"
    imported = backend.import_model(dae, brres, "course", ImportOptions(2, 8))
    named = sorted(n for n, _, _ in materials(imported))
    pairs = [*renamed.values(), ("water", "water")] + (
        [] if "fence" in renamed else [("fence", "fence")]
    )
    assert named == sorted(name if naming == "name" else ident for ident, name in pairs)
    overrides = {
        "Road Main": MaterialOverride(cull="none"),
        "grass.v2": MaterialOverride(cull="back"),
        "Zaun ü": MaterialOverride(cull="back"),
    }
    rules = material_rules(material_textures(dae), {}, overrides, naming=naming)
    found = changes(rules, imported, "course", naming)
    assert found.absent == ()
    if naming == "name":  # rszst keeps the ü: ABMatt cannot open the model at all
        assert (found.settings, found.blocking) == ((), ("Zaun ü",))
        assert found.unnamable == ("Road Main", "grass.v2", "Zaun ü")
        return
    assert (found.unnamable, found.blocking) == ((), ())
    edited = outcome(lambda: backend.apply_material_settings(brres, found.settings))
    assert isinstance(edited, ModelInfo), edited
    culls = {name: cull for name, _, cull in materials(edited)}
    assert (culls["grass_v2"], culls["Road_Main"]) == ("outside", "none")


@pytest.mark.skipif(not tp.RSZST.is_file(), reason="pinned rszst not bootstrapped")
def test_rszst_names_with_spaces_and_dots(dae: Path) -> None:
    """A space cannot be named in an ABMatt command; a dot can, and is addressed exactly."""
    text = dae.read_text(encoding="utf-8")
    for old_id, (ident, name) in (
        ("road", ("Road_Main", "Road Main")),
        ("grass", ("grass_v2", "grass.v2")),
    ):
        text = text.replace(
            f'<material id="{old_id}" name="{old_id}">', f'<material id="{ident}" name="{name}">'
        )
        text = text.replace(
            f'symbol="{old_id}" target="#{old_id}"', f'symbol="{ident}" target="#{ident}"'
        )
        text = text.replace(f'material="{old_id}"', f'material="{ident}"')
    dae.write_text(text, encoding="utf-8")
    backend = rszst()
    brres = dae.parent / "course_model.brres"
    imported = backend.import_model(dae, brres, "course", ImportOptions(2, 8))
    overrides = {
        "Road Main": MaterialOverride(cull="none"),
        "grass.v2": MaterialOverride(cull="back"),
    }
    found = changes(
        material_rules(material_textures(dae), {}, overrides, naming="name"),
        imported,
        "course",
        "name",
    )
    assert (found.absent, found.unnamable, found.blocking) == ((), ("Road Main",), ())
    edited = outcome(lambda: backend.apply_material_settings(brres, found.settings))
    assert isinstance(edited, ModelInfo), edited
    culls = {name: cull for name, _, cull in materials(edited)}
    assert (culls["Road Main"], culls["grass.v2"]) == ("inside", "outside")


@pytest.mark.parametrize("make", BACKENDS)
def test_wrap_reaches_the_model(dae: Path, make: Callable[[], BrresBackend]) -> None:
    """P7-T04c2: clamp and mirror set through ABMatt ``set layer``, checked with the reader."""
    backend = make()
    brres = dae.parent / "course_model.brres"
    imported = backend.import_model(dae, brres, "course", ImportOptions(2, 8))
    overrides = {
        "fence": MaterialOverride(wrap_u="clamp", wrap_v="mirror"),
        "water": MaterialOverride(wrap_v="clamp", cull="none"),
    }
    naming = NAMING[backend.id]
    rules = material_rules(material_textures(dae), {}, overrides, naming=naming)
    found = changes(rules, imported, "course", naming)
    assert found.settings == (
        MaterialSettings("course", "fence", wrap_u="clamp", wrap_v="mirror"),
        MaterialSettings("course", "water", cull="none", wrap_v="clamp"),
    )
    edited = outcome(lambda: backend.apply_material_settings(brres, found.settings))
    assert isinstance(edited, ModelInfo), edited
    model = read_model(brres)
    [mdl0] = model.models
    wraps = {m.name: [(x.texture, x.wrap_s, x.wrap_t) for x in m.layers] for m in mdl0.materials}
    assert wraps == {
        "fence": [("fence", "clamp", "mirror")],
        "grass": [("grass", "repeat", "repeat")],
        "road": [("road", "repeat", "repeat")],
        "water": [("water", "repeat", "clamp")],
    }
    assert {m.name: m.cull for m in mdl0.materials}["water"] == "none"
    assert changes(rules, model, "course", naming) == Changes((), (), ())  # nothing left


@pytest.mark.parametrize("make", BACKENDS)
def test_clamp_on_textures_without_mipmaps(dae: Path, make: Callable[[], BrresBackend]) -> None:
    """P7-T04c2 review R1: a clamped texture gets no mipmaps (P7-T04c1), and every ABMatt save
    then writes its layers' min filter as linear (measured); the wrap must still apply."""
    backend = make()
    brres = dae.parent / "course_model.brres"
    imported = backend.import_model(dae, brres, "course", ImportOptions(0, 8))
    assert {t.mipmaps for t in imported.textures} == {0}
    overrides = {"fence": MaterialOverride(wrap_u="clamp", wrap_v="clamp")}
    naming = NAMING[backend.id]
    rules = material_rules(material_textures(dae), {}, overrides, naming=naming)
    found = changes(rules, imported, "course", naming)
    assert found.settings == (MaterialSettings("course", "fence", wrap_u="clamp", wrap_v="clamp"),)
    edited = outcome(lambda: backend.apply_material_settings(brres, found.settings))
    assert isinstance(edited, ModelInfo), edited
    [mdl0] = read_model(brres).models
    layers = {
        m.name: [(x.wrap_s, x.wrap_t, x.min_filter) for x in m.layers] for m in mdl0.materials
    }
    assert layers["fence"] == [("clamp", "clamp", "linear")]
    assert {x[0][2] for x in layers.values()} == {"linear"}  # no mipmaps anywhere
