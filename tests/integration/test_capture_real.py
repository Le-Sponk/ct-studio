"""P7-T07a/b: Keep & capture, and forgetting it, with the real tools.

The course model is made from the rszst 5.11.5 fixture export, as a build would, and the
build's record and kept copy are written. ABMatt then changes two materials the way a
BrawlCrate edit does; ``capture_edit`` (real rszst) keeps them and says what changed. The
export then changes (a material renamed) and the model is made again with the captured
edits: the kept edit persists, and the renamed material's capture is reported. Captured
edits also win over material rules that set the opposite, until they are forgotten (P7-T07b).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from test_course_model_run_real import FILES, INPUTS, NEEDS_RSZST, backend, material, run, tp
from test_course_model_run_real import pytestmark as course_model_marks

from ctstudio.core.build.course_model_step import BUILT_DIR, CAPTURED_DIR
from ctstudio.core.components.capture import SUMMARY, Capture, capture_edit
from ctstudio.core.components.forget import forget_captured
from ctstudio.core.components.state import (
    GENERATED_DIR,
    ProjectState,
    load_state,
    record,
    save_state,
)
from ctstudio.core.components.status import State, evaluate, settings_key
from ctstudio.core.project.manifest import MaterialOverride
from ctstudio.core.project.project import Project
from ctstudio.core.tools.abmatt_edit import MaterialEdit, edit_materials
from ctstudio.core.tools.discovery import ToolLocation

pytestmark = [*course_model_marks, NEEDS_RSZST]


def made_by_a_build(project: Project, export: Path) -> Path:
    """The course model in the stage folder, its record and the build's kept copy."""
    target = project.root / GENERATED_DIR / "course_model.brres"
    assert material(run(backend("rszst"), export, target).info, "road").cull != "none"
    entry = record(project.root, settings_key(project.manifest, "course_model"), [target], [])
    save_state(
        project.root, ProjectState({**load_state(project.root).components, "course_model": entry})
    )
    kept = project.root / BUILT_DIR / "course_model.brres"
    kept.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(target, kept)
    return target


def renamed(export: Path, old: str, new: str) -> None:
    """The export after the material ``old`` was renamed ``new`` in Blender."""
    dae = export / "course.dae"
    text = dae.read_text(encoding="utf-8")
    changed = text.replace(f'"{old}"', f'"{new}"').replace(f'"#{old}"', f'"#{new}"')
    assert changed != text
    dae.write_text(changed, encoding="utf-8")


def an_export(tmp_path: Path) -> Path:
    export = tmp_path / "export é"
    export.mkdir()
    for name in FILES:
        shutil.copyfile(INPUTS / name, export / name)
    return export


def edited_and_captured(project: Project, export: Path) -> Capture:
    """road made two-sided and fence translucent elsewhere, then captured (real rszst)."""
    target = made_by_a_build(project, export)
    edit_materials(  # what a BrawlCrate edit leaves
        target,
        [
            MaterialEdit("road", "course", cull="none"),
            MaterialEdit("fence", "course", xlu=True),
        ],
        executable=tp.ABMATT,
        wimgt=tp.WIMGT,
    )
    for backup in target.parent.glob("course_model.brres.*.bak"):
        backup.unlink()  # edit_materials' own backup: not an output of the build
    assert evaluate(project, ())["course_model"].state == State.EDITED_EXTERNALLY
    return capture_edit(project, ToolLocation(tp.RSZST, None, "path", "direct"))


def test_a_captured_edit_persists_through_a_changed_export(tmp_path: Path) -> None:
    export = an_export(tmp_path)
    with Project.create(tmp_path / "Pistë 日本", "T") as project:
        result = edited_and_captured(project, export)

        assert [(c.material, c.fields) for c in result.kept] == [
            ("fence", ("flag", "xlu")),  # ABMatt keeps translucency in the flags too
            ("road", ("cullMode",)),
        ]
        assert result.left == (), "on the built model the save changed nothing else"
        folder = project.root / CAPTURED_DIR / "course_model"
        assert sorted(p.name for p in folder.glob("*.rspreset")) == [
            "fence.rspreset",
            "road.rspreset",
        ]
        summary = (folder / SUMMARY).read_text(encoding="utf-8")
        assert "road: " in summary and "which faces are drawn" in summary
        assert "fence: " in summary and "translucency" in summary

        renamed(export, "fence", "picket")
        again = run(backend("rszst"), export, tmp_path / "again" / "m.brres", captured=folder)
        assert material(again.info, "road").cull == "none", "the captured edit persists"
        orphans = [note.text for note in again.notes if note.code == "material_orphan"]
        assert len(orphans) == 1 and "fence" in orphans[0], again.notes


def test_captured_edits_win_over_opposite_rules_until_forgotten(tmp_path: Path) -> None:
    export = an_export(tmp_path)
    rules = {
        "road": MaterialOverride(cull="back"),  # drawn from outside only ("outside" in BRRES)
        "fence": MaterialOverride(transparency="opaque"),
    }
    with Project.create(tmp_path / "Pistë 日本", "T") as project:
        edited_and_captured(project, export)
        folder = project.root / CAPTURED_DIR / "course_model"

        kept = run(
            backend("rszst"),
            export,
            tmp_path / "kept" / "m.brres",
            materials=rules,
            captured=folder,
        )
        assert material(kept.info, "road").cull == "none", "the captured edit wins over the rule"
        assert material(kept.info, "fence").translucent
        said = sorted(n.text for n in kept.notes if n.code == "material_kept")
        assert said == [
            "fence: kept your BrawlCrate edits, so your settings for it (transparency) were not "
            "used. To use them instead, forget those edits "
            "(Project → Course materials…, "
            "or ctstudio forget --material fence).",
            "road: kept your BrawlCrate edits, so your settings for it (which faces are drawn) "
            "were not used. To use them instead, forget those edits "
            "(Project → Course materials…, "
            "or ctstudio forget --material "
            "road).",
        ]

        forget_captured(project, ["road", "fence"])
        ruled = run(
            backend("rszst"),
            export,
            tmp_path / "ruled" / "m.brres",
            materials=rules,
            captured=folder,
        )
        assert material(ruled.info, "road").cull == "outside", "after forgetting, the rule applies"
        assert not material(ruled.info, "fence").translucent
        assert [n for n in ruled.notes if n.code in ("material_kept", "material_orphan")] == []
