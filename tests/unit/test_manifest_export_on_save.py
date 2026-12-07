"""P6-T05b: the per-project choice "Export when the .blend is saved" in ``ctstudio.toml``.

``[blender] export_on_save`` is optional (no schema change): a file without it, as every
older project file, reads as off; it is written only when on, so a file saved with it off
is the file an older CT Studio wrote (and reads without finding an unknown value, which would
change its part settings and mark made parts out of date); it does not change what is
exported, so turning it on or off makes no part out of date.
"""

from __future__ import annotations

import tomllib
from dataclasses import replace
from pathlib import Path

import pytest

from ctstudio.core.components.status import settings_key
from ctstudio.core.errors import ManifestError
from ctstudio.core.project import manifest as m
from ctstudio.core.project.manifest_io import FILE_NAME, as_data, load, save

pytestmark = pytest.mark.timeout(30)
HEAD = 'schema_version = 1\n[project]\nname = "X"\n'


def _read(tmp_path: Path, text: str) -> m.Manifest:
    path = tmp_path / FILE_NAME
    path.write_text(text, encoding="utf-8")
    return load(path)


def test_an_older_project_file_reads_as_off(tmp_path: Path) -> None:
    assert _read(tmp_path, HEAD).blender.export_on_save is False
    old = HEAD + '[blender.collections]\ncourse = "Road"\n'
    assert _read(tmp_path, old).blender.export_on_save is False
    assert m.BlenderSettings().export_on_save is False


def test_the_choice_is_read_and_written_back(tmp_path: Path) -> None:
    manifest = _read(tmp_path, HEAD + "[blender]\nexport_on_save = true\n")
    assert manifest.blender.export_on_save is True
    assert "export_on_save" not in manifest.blender.extra
    path = tmp_path / "again.toml"
    save(manifest, path)
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    assert data["blender"]["export_on_save"] is True
    assert load(path) == manifest


def test_a_choice_that_is_not_true_or_false_is_refused(tmp_path: Path) -> None:
    path = tmp_path / FILE_NAME
    path.write_text(HEAD + '[blender]\nexport_on_save = "yes"\n', encoding="utf-8")
    with pytest.raises(ManifestError) as raised:
        load(path)
    assert raised.value.key_path == "blender.export_on_save"
    assert raised.value.user_message == (
        "Invalid ctstudio.toml value at 'blender.export_on_save': expected true or false; "
        'found "yes".'
    )


def test_the_choice_makes_no_part_out_of_date() -> None:
    base = m.Manifest(project=m.ProjectInfo(name="x", blend="track.blend"))
    on = replace(base, blender=replace(base.blender, export_on_save=True))
    for part in ("course_model", "kcl", "skybox"):
        assert settings_key(on, part) == settings_key(base, part)
    # the key before the choice existed: updating CT Studio turns no made course model stale
    assert settings_key(base, "course_model") == (
        "99fb96bc51e48d6a63dd4e312ed4eee9633e1df60db98f19bfce8cf6fcfb4b45"
    )


def _written(manifest: m.Manifest, path: Path) -> str:
    save(manifest, path)
    return path.read_text(encoding="utf-8")


def test_off_is_not_written_and_the_file_stays_as_it_was(tmp_path: Path) -> None:
    older = HEAD + '[blender.collections]\ncourse = "Road"\n'
    first = _written(_read(tmp_path, older), tmp_path / "first.toml")
    assert "export_on_save" not in first
    blender = as_data(load(tmp_path / "first.toml"))["blender"]
    assert isinstance(blender, dict) and "export_on_save" not in blender
    again = _written(load(tmp_path / "first.toml"), tmp_path / "again.toml")
    assert again == first  # byte for byte


def test_on_then_off_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "choice.toml"
    off = _read(tmp_path, HEAD)
    on = replace(off, blender=replace(off.blender, export_on_save=True))
    assert "export_on_save = true" in _written(on, path)
    assert load(path) == on
    assert "export_on_save" not in _written(off, path)
    assert load(path) == off
    assert load(path).blender.extra == {}
