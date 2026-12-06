"""Recorded real bridge failures and manifests for the issue tests (P6-T04a).

``tests/fakes/recordings/blender/5.2.2/``: what real Blender 5.2 left for deliberately broken
projects (``scripts/record_bridge_failures.py``).
"""

from __future__ import annotations

from pathlib import Path

from ctstudio.core.bridge.issues import failure_issues
from ctstudio.core.bridge.result import BridgeFailure, ExportManifest, read_failure, read_manifest
from ctstudio.core.bridge.run import FAILURE_HINTS, BridgeRunError
from ctstudio.core.tools.blender import BlenderError
from ctstudio.core.validation.issues import Issue

RECORDED = Path(__file__).resolve().parents[1] / "fakes" / "recordings" / "blender" / "5.2.2"
PARTS = {"course.kcl": "kcl", "course.dae": "course_model", "map_model.brres": "minimap"}
SOURCE = "blender_export"
BLEND = Path("/project/course.blend")


def recorded(name: str) -> BridgeFailure:
    try:
        return read_failure(RECORDED / f"error-{name}.json")
    except Exception as exc:  # an unreadable recording is a failed assertion, not a crash
        raise AssertionError(f"recording {name} unreadable: {exc}") from exc


def stopped(failure: BridgeFailure) -> BridgeRunError:
    """The error core's ``run_job`` raises for this ``error.json`` (``run._stopped``)."""
    details = "\n".join(filter(None, (failure.details, *failure.reports)))
    hint = FAILURE_HINTS[failure.stage]
    return BridgeRunError(failure.message, hint=hint, failure=failure, exit_code=3, details=details)


def issues_of(error: BridgeRunError | BlenderError, blend: Path = BLEND) -> tuple[Issue, ...]:
    """Every issue for ``error``, the main one last (as ``StepFailed.issues``)."""
    try:
        issue, also = failure_issues(error, parts=PARTS, source=SOURCE, blend=blend)
    except Exception as exc:  # a crash of the mapping is a failed assertion
        raise AssertionError(f"the mapping raised {exc!r}") from exc
    return (*also, issue)


def manifest(name: str) -> ExportManifest:
    try:
        return read_manifest(RECORDED / f"manifest-{name}.json")
    except Exception as exc:  # an unreadable recording is a failed assertion, not a crash
        raise AssertionError(f"recording {name} unreadable: {exc}") from exc
