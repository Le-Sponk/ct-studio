"""P7-T04d2: shared names, hidden older choices and editor choices in the Course materials
table (``gui/materials_model.py``). Blender's "Road" and "Road.001" export with the same DAE
name and share one override; an override saved under one of their ids can be hidden by it.
"""

from __future__ import annotations

import pytest
from editor_owner_helpers import outcome
from PySide6.QtWidgets import QApplication
from test_materials_model import ROAD_PAIR, loaded, model_of, with_table

from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.gui.materials_model import CHOICES_ROLE, CULL, NOTES, TRANSPARENCY, WRAP_V
from ctstudio.gui.materials_service import MaterialsSnapshot

pytestmark = [pytest.mark.gui, pytest.mark.timeout(60)]
__all__ = ["loaded"]  # the fixture


def test_same_named_materials_share_and_say_so(
    qapp: QApplication, loaded: MaterialsSnapshot
) -> None:
    """Blender's "Road" and "Road.001": one override for both, said on both rows."""
    del qapp
    model = model_of(with_table(loaded, {}, ROAD_PAIR))
    shared = (
        "2 Blender materials export as 'Road' and share these settings: a change here changes "
        "them all."
    )
    assert [model.note(0), model.note(1)] == [shared, shared]
    seen: list[tuple[int, int]] = []
    model.dataChanged.connect(lambda a, b: seen.append((a.row(), b.row())))  # type: ignore[no-untyped-call]
    model.edit_rows([1], cull="back")
    assert [r.cull for r in model.rules] == ["back", "back"]
    assert seen == [(0, 1)]
    assert model.overrides == {"Road": MaterialOverride(cull="back")}


def test_an_older_choice_hidden_by_the_shared_one_is_said_before_saving(
    qapp: QApplication, loaded: MaterialsSnapshot
) -> None:
    """Review 5: an edit through one row moves the override to the shared name and hides the
    other row's own; the hidden row says so at once (and after a reload)."""
    del qapp
    table = {"Road_001": MaterialOverride("translucent")}
    model = model_of(with_table(loaded, table, ROAD_PAIR))
    assert [r.transparency_source for r in model.rules] == ["textures", "yours"]
    assert "older choice" not in model.note(1)
    model.edit_rows([0], cull="none")
    older = (
        "An older choice saved for this material alone is not used: the one saved for the "
        "name 'Road' wins."
    )
    other = (
        "Another 'Road' material has its own older choice, which these shared settings now replace."
    )
    assert model.note(1).endswith(older) and model.note(0).endswith(other)
    assert older not in model.note(0) and other not in model.note(1)
    assert [r.transparency for r in model.rules] == ["opaque", "opaque"]
    model.edit_rows([1], transparency="auto")  # through the hidden row: its own goes
    assert model.overrides == {"Road": MaterialOverride(cull="none")}
    assert older not in model.note(1) and other not in model.note(0)


def test_a_hidden_override_left_with_unknown_keys_only_is_not_an_older_choice(
    qapp: QApplication, loaded: MaterialsSnapshot
) -> None:
    del qapp
    table = {"Road": MaterialOverride(cull="back"), "Road_001": MaterialOverride(extra={"x": 1})}
    model = model_of(with_table(loaded, table, ROAD_PAIR))
    assert "older choice" not in model.note(0) + model.note(1)


def test_one_material_with_overrides_under_name_and_id(
    qapp: QApplication, loaded: MaterialsSnapshot
) -> None:
    """Blender's "Road" deleted, "Road.001" kept: nothing is shared, the name's wins."""
    del qapp
    table = {"Road": MaterialOverride(cull="back"), "Road_001": MaterialOverride("translucent")}
    model = model_of(with_table(loaded, table, ROAD_PAIR[1:]))
    assert model.note(0) == (
        "An older choice saved for this material alone is not used: the one saved for the "
        "name 'Road' wins."
    )


def test_choices_for_an_editor(qapp: QApplication, loaded: MaterialsSnapshot) -> None:
    del qapp
    model = model_of(with_table(loaded, {"window": MaterialOverride("opaque")}))
    assert model.index(0, TRANSPARENCY).data(CHOICES_ROLE) == (
        ("auto", "Auto (Solid)"),
        ("opaque", "Solid"),
        ("cutout", "Cut-out"),
        ("translucent", "See-through"),
    )
    assert model.index(1, TRANSPARENCY).data(CHOICES_ROLE)[0] == ("auto", "Auto (See-through)")
    assert model.index(1, CULL).data(CHOICES_ROLE) == (
        ("auto", "Auto (Front)"),
        ("front", "Front"),
        ("back", "Back"),
        ("none", "Both"),
    )
    assert model.index(2, WRAP_V).data(CHOICES_ROLE) == (
        ("auto", "Auto (Repeat)"),
        ("clamp", "Stretch edge"),
        ("repeat", "Repeat"),
        ("mirror", "Mirror"),
    )
    assert outcome(lambda: model.index(1, 0).data(CHOICES_ROLE)) is None
    assert outcome(lambda: model.index(1, 1).data(CHOICES_ROLE)) is None
    assert model.index(1, NOTES).data(CHOICES_ROLE) is None
    assert model.overrides == {"window": MaterialOverride("opaque")}, "asking changed nothing"


def test_a_change_to_the_notes_alone_reaches_the_view(
    qapp: QApplication, loaded: MaterialsSnapshot
) -> None:
    """Review 2 R1: the rules stay the same, only the notes change; the view must hear it."""
    del qapp
    table = {"Road": MaterialOverride(cull="back"), "Road_001": MaterialOverride(cull="back")}
    model = model_of(with_table(loaded, table, ROAD_PAIR))
    rules = model.rules
    assert "older choice" in model.note(0) and "older choice" in model.note(1)
    seen: list[tuple[int, int]] = []
    model.dataChanged.connect(lambda a, b: seen.append((a.row(), b.row())))  # type: ignore[no-untyped-call]
    model.edit_rows([1], cull="back")
    assert model.overrides == {"Road": MaterialOverride(cull="back")}
    assert model.rules == rules, "only the notes change"
    assert "older choice" not in model.note(0) + model.note(1)
    assert seen == [(0, 1)]


def test_a_load_says_nothing_is_unsaved(qapp: QApplication, loaded: MaterialsSnapshot) -> None:
    """Review 2 O1: after a save the window reloads; a Save button following ``edited`` must
    see ``changed`` go back to False."""
    del qapp
    model = model_of(loaded)
    edited: list[bool] = []
    model.edited.connect(lambda: edited.append(model.changed))
    model.edit_rows([0], cull="back")
    model.load(loaded)
    assert edited == [True, False]
