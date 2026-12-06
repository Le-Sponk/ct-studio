"""Bridge manifest and error files (P6-T01a): round trips and refusals when reading."""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from pathlib import Path

import pytest

from ctstudio.core.bridge.files import BridgeFileError
from ctstudio.core.bridge.result import (
    BridgeFailure,
    ExportManifest,
    ExportResult,
    read_failure,
    read_manifest,
    write_failure,
    write_manifest,
)


def _refusal(call: Callable[[], object]) -> str | None:
    """The reason a bridge file was refused, or None (asserted, so a lost refusal is caught)."""
    try:
        call()
    except BridgeFileError as exc:
        return exc.reason
    return None


FULL = ExportManifest(
    blender_version="5.2.2",
    addon_version="1.12.0",
    addon_commit="ffa905f",
    seconds=2.5,
    preview="preview_mesh.npz",
    warnings=("Renamed to avoid a texture name clash: road",),
    exports=(
        ExportResult(
            "kcl", "course.kcl", 3, 292, 0.007, ("Camera",), extent=(1500.0, 20.5, 131071.0)
        ),
        ExportResult(
            "dae", "course_model.dae", 4, 640, 0.25, textures=("road.png",), method="builtin"
        ),
        ExportResult("minimap", "map.brres", 1, 292, 1.0, method="fbx_converter", warnings=("w",)),
    ),
)


def test_a_manifest_reads_back_exactly_as_written(tmp_path: Path) -> None:
    path = tmp_path / "export_manifest.json"
    write_manifest(path, FULL)
    assert read_manifest(path) == FULL
    document = json.loads(path.read_text(encoding="utf-8"))
    assert (document["schema"], document["version"]) == ("ctstudio-bridge-manifest", 1)


def _manifest_document(**changes: object) -> dict[str, object]:
    document: dict[str, object] = {
        "schema": "ctstudio-bridge-manifest",
        "version": 1,
        "blender_version": "5.2.2",
        "addon_version": "1.12.0",
        "addon_commit": "ffa905f",
        "seconds": 1,
        "exports": [{"kind": "obj", "file": "c.obj", "objects": 2, "triangles": 9, "seconds": 0}],
    }
    document.update(changes)
    return document


def _export(**changes: object) -> dict[str, object]:
    export: dict[str, object] = {
        "kind": "kcl",
        "file": "c.kcl",
        "objects": 1,
        "triangles": 4,
        "seconds": 0.5,
    }
    export.update(changes)
    return export


def _write(tmp_path: Path, document: object, name: str = "export_manifest.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_a_manifest_may_leave_out_lists_extent_and_method(tmp_path: Path) -> None:
    manifest = read_manifest(_write(tmp_path, _manifest_document()))
    assert manifest == ExportManifest(
        "5.2.2", "1.12.0", "ffa905f", (ExportResult("obj", "c.obj", 2, 9, 0.0),), 1.0
    )
    assert manifest.exports[0].extent is None and manifest.warnings == ()
    assert manifest.preview is None


DAMAGED_EXPORTS = [
    ({"objects": -1}, "'exports[0].objects' must be a whole number of 0 or more"),
    ({"objects": True}, "'exports[0].objects' must be a whole number of 0 or more"),
    ({"triangles": 1.0}, "'exports[0].triangles' must be a whole number of 0 or more"),
    ({"seconds": "1"}, "'exports[0].seconds' must be a number"),
    ({"seconds": False}, "'exports[0].seconds' must be a number"),
    ({"seconds": -0.5}, "'exports[0].seconds' must be 0 or more"),
    ({"kind": "fbx"}, "'exports[0].kind' must be one of kcl, dae, obj, minimap"),
    ({"file": "../c.kcl"}, "'exports[0].file' must be a plain file name ending in .kcl"),
    ({"file": "c.dae"}, "'exports[0].file' must be a plain file name ending in .kcl"),
    ({"extent": [1, 2]}, "'exports[0].extent' must be a list of three numbers"),
    ({"extent": "far"}, "'exports[0].extent' must be a list of three numbers"),
    ({"extent": [1, 2, "z"]}, "'exports[0].extent' must be a number"),
    ({"method": 3}, "'exports[0].method' must be text"),
    ({"textures": "a.png"}, "'exports[0].textures' must be a list"),
    ({"skipped_objects": [1]}, "'exports[0].skipped_objects' must be a list of text"),
    ({"textures": ["../a.png"]}, "'exports[0].textures' must list plain file names"),
    ({"textures": ["C:/a.png"]}, "'exports[0].textures' must list plain file names"),
    ({"textures": ["road.png."]}, "'exports[0].textures' must list plain file names"),
    ({"textures": ["road.png "]}, "'exports[0].textures' must list plain file names"),
]


@pytest.mark.parametrize(("changes", "reason"), DAMAGED_EXPORTS)
def test_reading_refuses_a_damaged_export_entry(
    tmp_path: Path, changes: dict[str, object], reason: str
) -> None:
    path = _write(tmp_path, _manifest_document(exports=[_export(**changes)]))
    assert _refusal(lambda: read_manifest(path)) == reason


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"blender_version": 5}, "'blender_version' must be text"),
        ({"preview": "../p.npz"}, "'preview' must be a plain file name"),
        ({"preview": "p.npz "}, "'preview' must be a plain file name"),
        ({"preview": 1}, "'preview' must be text"),
        ({"exports": [1]}, "'exports[0]' must be a JSON object"),
        ({"exports": {}}, "'exports' must be a list"),
        ({"warnings": [None]}, "'warnings' must be a list of text"),
        (
            {"exports": [_export(), _export(objects=None)]},
            "'exports[1].objects' must be a whole number of 0 or more",
        ),
    ],
)
def test_reading_refuses_a_damaged_manifest(
    tmp_path: Path, changes: dict[str, object], reason: str
) -> None:
    path = _write(tmp_path, _manifest_document(**changes))
    assert _refusal(lambda: read_manifest(path)) == reason


def test_reading_names_a_missing_field(tmp_path: Path) -> None:
    document = _manifest_document()
    del document["addon_version"]
    path = _write(tmp_path, document)
    assert _refusal(lambda: read_manifest(path)) == "'addon_version' is missing"


@pytest.mark.parametrize(
    "failure",
    [
        BridgeFailure("export", "Collada export failed", "dae", "Traceback ...", ("No faces",)),
        BridgeFailure("addon", "The add-on could not be registered"),
        BridgeFailure("job", "job.json could not be read", details="x"),
        BridgeFailure("export", "KCL export failed", "kcl", file="course.kcl"),
        BridgeFailure("addon", "The add-on could not be loaded", blender_version="4.2.1 LTS"),
    ],
)
def test_an_error_file_reads_back_exactly_as_written(
    tmp_path: Path, failure: BridgeFailure
) -> None:
    path = tmp_path / "error.json"
    write_failure(path, failure)
    assert read_failure(path) == failure


def _error_document(**changes: object) -> dict[str, object]:
    document: dict[str, object] = {
        "schema": "ctstudio-bridge-error",
        "version": 1,
        "stage": "blend",
        "message": "The .blend could not be opened",
    }
    document.update(changes)
    return document


def test_an_error_file_may_leave_out_kind_details_and_reports(tmp_path: Path) -> None:
    failure = read_failure(_write(tmp_path, _error_document(), "error.json"))
    assert failure == BridgeFailure("blend", "The .blend could not be opened", None, "", ())


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"stage": "build"}, "'stage' must be one of job, addon, blend, export, preview, inspect"),
        ({"stage": "export"}, "'kind' must name the export exactly when 'stage' is export"),
        ({"kind": "kcl"}, "'kind' must name the export exactly when 'stage' is export"),
        ({"stage": "export", "kind": "fbx"}, "'kind' must be one of kcl, dae, obj, minimap"),
        ({"message": None}, "'message' must be text"),
        ({"details": 1}, "'details' must be text"),
        ({"reports": "x"}, "'reports' must be a list"),
        ({"file": "course.kcl"}, "'file' must name the export only when 'stage' is export"),
        (
            {"stage": "export", "kind": "kcl", "file": "course.dae"},
            "'file' must be a plain file name ending in .kcl",
        ),
        (
            {"stage": "export", "kind": "dae", "file": "a/b.dae"},
            "'file' must be a plain file name ending in .dae",
        ),
        ({"blender_version": 5}, "'blender_version' must be text"),
    ],
)
def test_reading_refuses_a_damaged_error_file(
    tmp_path: Path, changes: dict[str, object], reason: str
) -> None:
    path = _write(tmp_path, _error_document(**changes), "error.json")
    assert _refusal(lambda: read_failure(path)) == reason


@pytest.mark.parametrize(
    "result",
    [ExportResult("kcl", "a.kcl", 10**400, 1, 1.0), ExportResult("kcl", "a.kcl", 1, 1, math.inf)],
    ids=["whole-number-too-large", "infinity"],
)
def test_a_manifest_the_reader_would_refuse_is_never_written(
    tmp_path: Path, result: ExportResult
) -> None:
    manifest = ExportManifest("5.2.2", "1.12.0", "ffa905f", (result,), 1.0)
    path = tmp_path / "export_manifest.json"
    refused = None
    try:
        write_manifest(path, manifest)
    except ValueError as exc:
        refused = str(exc)
    assert refused is not None, "written"
    assert "too large" in refused or "not JSON compliant" in refused
    assert not path.exists()


@pytest.mark.parametrize(
    "failure",
    [
        BridgeFailure("addon", "The add-on could not be loaded", file="course.kcl"),
        BridgeFailure("export", "KCL export failed", "kcl", file="course.dae"),
        BridgeFailure("export", "Collada export failed", "dae", file="../course.dae"),
    ],
    ids=["file-outside-export-stage", "wrong-extension", "not-plain"],
)
def test_an_error_file_the_reader_would_refuse_is_never_written(
    tmp_path: Path, failure: BridgeFailure
) -> None:
    path = tmp_path / "error.json"
    refused = None
    try:
        write_failure(path, failure)
    except ValueError as exc:
        refused = str(exc)
    assert refused is not None and refused.startswith("error.json 'file' must"), refused
    assert not path.exists()
