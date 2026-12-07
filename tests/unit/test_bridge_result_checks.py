"""P6-T04b: each export's scene checks in the manifest (``checks``), read back and refused."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ctstudio.core.bridge.files import BridgeFileError
from ctstudio.core.bridge.result import ExportManifest, ExportResult, read_manifest, write_manifest
from ctstudio.core.bridge.scene_checks import KCL_LIMIT, FarObject, SceneChecks

CHECKS = SceneChecks(
    unflagged=("rock", "stone é"),
    far=(FarObject("far_F0000", "x", 140000.0), FarObject("far_F0000", "z", 131071.5)),
    no_material=("bare",),
    images_missing=("gone.png",),
    images_unsaved=("painted",),
    images_packed=("road.png", "sky.png"),
)


def _manifest(checks: SceneChecks) -> ExportManifest:
    result = ExportResult("kcl", "course.kcl", 5, 292, 0.01, checks=checks)
    return ExportManifest("5.2.2 LTS", "1.12.0", "ffa905f", (result,), 1.5)


def _written(tmp_path: Path, checks: SceneChecks = CHECKS) -> tuple[Path, dict[str, object]]:
    path = tmp_path / "export_manifest.json"
    write_manifest(path, _manifest(checks))
    document = json.loads(path.read_text(encoding="utf-8"))
    return path, document["exports"][0]


def _rewrite(path: Path, **export: object) -> None:
    document = json.loads(path.read_text(encoding="utf-8"))
    document["exports"][0].update(export)
    path.write_text(json.dumps(document), encoding="utf-8")


def _refusal(path: Path) -> str | None:
    try:
        read_manifest(path)
    except BridgeFileError as exc:
        return exc.reason
    return None


def test_the_checks_read_back_exactly_as_written(tmp_path: Path) -> None:
    path, export = _written(tmp_path)
    assert read_manifest(path) == _manifest(CHECKS)
    assert export["checks"] == {
        "unflagged": ["rock", "stone é"],
        "far": [
            {"object": "far_F0000", "axis": "x", "reach": 140000.0},
            {"object": "far_F0000", "axis": "z", "reach": 131071.5},
        ],
        "no_material": ["bare"],
        "images_missing": ["gone.png"],
        "images_unsaved": ["painted"],
        "images_packed": ["road.png", "sky.png"],
        "unchecked": None,
    }


def test_why_the_checks_could_not_be_made_reads_back(tmp_path: Path) -> None:
    checks = SceneChecks(unchecked="ReferenceError: StructRNA of type Mesh has been removed")
    path, export = _written(tmp_path, checks)
    assert read_manifest(path).exports[0].checks == checks
    assert json.dumps(export["checks"]).endswith(f'"unchecked": "{checks.unchecked}"}}')


def test_a_manifest_from_before_the_checks_reads_as_finding_nothing(tmp_path: Path) -> None:
    path, _export = _written(tmp_path)
    document = json.loads(path.read_text(encoding="utf-8"))
    del document["exports"][0]["checks"]
    path.write_text(json.dumps(document), encoding="utf-8")
    assert read_manifest(path).exports[0].checks == SceneChecks()


def test_checks_may_leave_out_every_list(tmp_path: Path) -> None:
    path, _export = _written(tmp_path)
    _rewrite(path, checks={})
    assert read_manifest(path).exports[0].checks == SceneChecks()


@pytest.mark.parametrize(
    ("checks", "reason"),
    [
        ([], "'exports[0].checks' must be a JSON object"),
        ({"unflagged": "rock"}, "'exports[0].checks.unflagged' must be a list"),
        ({"images_packed": [1]}, "'exports[0].checks.images_packed' must be a list of text"),
        ({"far": [{"object": "a", "axis": "w", "reach": 1}]},
         "'exports[0].checks.far[0].axis' must be one of x, y, z"),
        ({"far": [{"object": "a", "axis": "x", "reach": -1}]},
         "'exports[0].checks.far[0].reach' must be 0 or more"),
        ({"far": [{"axis": "x", "reach": 1}]}, "'exports[0].checks.far[0].object' is missing"),
        ({"far": ["a"]}, "'exports[0].checks.far[0]' must be a JSON object"),
        ({"unchecked": 1}, "'exports[0].checks.unchecked' must be text"),
    ],
)  # fmt: skip
def test_reading_refuses_damaged_checks(tmp_path: Path, checks: object, reason: str) -> None:
    path, _export = _written(tmp_path)
    _rewrite(path, checks=checks)
    assert _refusal(path) == reason


def test_the_limit_is_the_games_coordinate_limit() -> None:
    assert KCL_LIMIT == 131071 == 2**17 - 1
