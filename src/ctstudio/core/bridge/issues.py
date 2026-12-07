"""Blender export problems as Issues (P6-T04a, docs/dev/BRIDGE.md "Problems as Issues").

A run that stopped (``BridgeRunError`` with what ``error.json`` said, or the adapter's
``BlenderError`` when Blender left no result) becomes one error naming what to do next:

* ``BLENDER_TOOL_MISSING``: the add-on could not start ``wkclt`` (KCL) or ``abmatt``
  (minimap); measured wording: "[WinError 2] The system cannot find the file specified"
  (Windows names no file when it cannot start a program; every other "[WinError 2]", such
  as a missing temporary file, names it), "[Errno 2] <text in the system's language>:
  'wkclt'" (Linux) and "ABMatt was not found";
* ``BLENDER_NO_MATERIAL``: the minimap export refused meshes without a material;
* ``BLENDER_EXPORT_FAILED``: any other export failure, in the bridge's own sentence;
* ``BLENDER_ADDON_FAILED``: the add-on could not be loaded;
* ``BLENDER_RUN_FAILED``: everything else (the ``.blend`` would not open or is not a
  ``.blend``, a crash, a missing result file).

When the stopped run's Blender is one CT Studio does not support, ``BLENDER_VERSION_UNSUPPORTED``
comes with the failure: as the main error, unless the failure has a cause no Blender version
explains (a tool missing, a mesh without a material). A finished run gives warnings: the
add-on's own (``BLENDER_ADDON_WARNING``) and an unsupported Blender.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path

from ctstudio.core.bridge.result import BridgeFailure, ExportManifest, ExportResult
from ctstudio.core.bridge.run import BridgeRunError
from ctstudio.core.bridge.scene_issues import scene_issues
from ctstudio.core.components.registry import COMPONENT_BY_ID
from ctstudio.core.tools.blender import BlenderError
from ctstudio.core.validation.issues import Issue, Severity

OLDEST_BLENDER = (4, 5)  # the oldest LTS the weekly compatibility job runs (P6-T06)
NEXT_MAJOR = 6  # a new major Blender may change the Python API the add-on uses
# What the add-on starts, by export kind: the tool and the product it comes with.
TOOLS: Mapping[str, tuple[str, str]] = {
    "kcl": ("wkclt", "Wiimms SZS Tools"),
    "minimap": ("abmatt", "ABMatt"),
}
_NOT_STARTED = {
    "kcl": re.compile(
        r"\[WinError 2\](?![^\n]*: ')"  # Windows names no file when it cannot start one
        r"|\[Errno 2\][^\n]*: '(?:[^'\n]*[/\\])?wkclt'"  # Linux, in the system's language
    ),
    "minimap": re.compile(r"ABMatt was not found"),
}
# Failures any Blender version would have: they stay the main issue on an unsupported one.
_VERSION_INDEPENDENT = frozenset({"BLENDER_TOOL_MISSING", "BLENDER_NO_MATERIAL"})
# How the bridge names an export whose part is not known (runner.LABELS).
_KIND_LABELS: Mapping[str, str] = {
    "kcl": "KCL",
    "dae": "Collada",
    "obj": "OBJ",
    "minimap": "minimap",
}
# The minimap export's report, and its error when the reports are lost.
_NO_MATERIAL = re.compile(
    r"requires every exported mesh to have a material|Meshes have no material"
)
_MISSING_ON = re.compile(r"Missing on: (.+)$")
_VERSION = re.compile(r"(\d+)\.(\d+)")
# The KCL export's "N object(s) skipped - no KCL flag in name" counts every mesh outside the
# exported collection too (BRIDGE.md), so it would blame the course model's meshes.
_KCL_SKIP_COUNT = re.compile(r"\d+ object\(s\) skipped - no KCL flag in name")
_ADDON_HINT = (
    "Check that the add-on folder is complete (in a source checkout run `git submodule update "
    "--init`) and that Blender is 4.5 or newer (5.2 is recommended), then build again. Copy "
    "details shows Blender's error."
)
_TOOL_HINT = (
    "The add-on looks for a program named {tool} in the {product} folder set on the Tools "
    "page. Check that the folder has {tool} in it (install {product} again if not), then "
    "build again."
)
_EXPORT_HINT = "Fix what the message names in the .blend or the export settings, then build again."
_RUN_HINT = "Build again. If it happens again, use Copy details and report it."
_SOURCE_HINT = "Choose the track's .blend file in Project details, then build again."
_VERSION_HINT = "Install Blender 5.2 LTS and set its path on the Tools page, then build again."
_WARNING_HINT = (
    "The export finished; if the result looks wrong, check what the warning names in the .blend."
)


def failure_issues(
    error: BridgeRunError | BlenderError,
    *,
    parts: Mapping[str, str],
    source: str,
    blend: Path,
) -> tuple[Issue, tuple[Issue, ...]]:
    """The main issue for a run that stopped, and the others to report with it.

    ``parts`` maps an export's file name to the track part it makes (the issue's component;
    otherwise ``source``, the step); ``blend`` is named when Blender could not open it.
    """
    if isinstance(error, BridgeRunError):
        failure = error.failure
        if failure is None:
            message = error.user_message
            return _issue("error", source, "BLENDER_RUN_FAILED", message, _RUN_HINT, source), ()
        issue = _failure_issue(failure, parts, source)
        unsupported = _version_issue("error", failure.blender_version, source)
        if unsupported is None:
            return issue, ()
        if issue.code in _VERSION_INDEPENDENT:
            return issue, (unsupported,)
        return unsupported, (issue,)
    return _crash_issue(error, source, blend), ()


def run_issues(
    manifest: ExportManifest, *, parts: Mapping[str, str], source: str
) -> tuple[Issue, ...]:
    """The Issues of a finished run: an unsupported Blender, then the add-on's warnings and
    each export's scene checks (``scene_issues.py``; some are errors that stop the build)."""
    found = [_version_issue("warning", manifest.blender_version, source)]
    found += _warnings(manifest.warnings, "from Blender", source, source)
    for result in manifest.exports:
        part = parts.get(result.file, source)
        found += _warnings(_kept_warnings(result), result.file, part, source)
        found += scene_issues(result, part, source)
    return tuple(issue for issue in found if issue is not None)


def _issue(
    severity: Severity, component: str, code: str, message: str, hint: str | None, source: str
) -> Issue:
    return Issue(severity, component, code, message, hint, source)


def _failure_issue(failure: BridgeFailure, parts: Mapping[str, str], source: str) -> Issue:
    if failure.stage == "addon":
        return _issue("error", source, "BLENDER_ADDON_FAILED", failure.message, _ADDON_HINT, source)
    if failure.stage != "export" or failure.kind is None:
        return _issue("error", source, "BLENDER_RUN_FAILED", failure.message, _RUN_HINT, source)
    part = parts.get(failure.file or "", source)
    text = "\n".join((failure.message, failure.details, *failure.reports))
    not_started = _NOT_STARTED.get(failure.kind)
    if not_started is not None and not_started.search(text):
        tool, product = TOOLS[failure.kind]
        message = f"Blender could not start {tool}, which the {_what(part, failure)} export needs."
        hint = _TOOL_HINT.format(tool=tool, product=product)
        return _issue("error", part, "BLENDER_TOOL_MISSING", message, hint, source)
    if _NO_MATERIAL.search(text):
        return _no_material(failure, part, source)
    return _issue("error", part, "BLENDER_EXPORT_FAILED", failure.message, _EXPORT_HINT, source)


def _what(part: str, failure: BridgeFailure) -> str:
    """The part an export makes, as the user knows it ("collision"), else its file, else the
    export's kind (an older error.json names no file)."""
    spec = COMPONENT_BY_ID.get(part)
    if spec is not None:
        return spec.name.lower()
    return failure.file or _KIND_LABELS[str(failure.kind)]


def _no_material(failure: BridgeFailure, part: str, source: str) -> Issue:
    names = next((m.group(1) for r in failure.reports if (m := _MISSING_ON.search(r))), None)
    if names is None:
        said = "some have none."
    elif names.endswith("..."):
        said = f"these have none: {names.removesuffix('...')} and more."
    else:
        said = f"these have none: {names}."
    message = f"Every mesh of the {_what(part, failure)} needs a material, but {said}"
    hint = "Give each of them a material in Blender (any material will do), then build again."
    return _issue("error", part, "BLENDER_NO_MATERIAL", message, hint, source)


def _crash_issue(error: BlenderError, source: str, blend: Path) -> Issue:
    if error.exit_code == 1 and "could not open" in error.user_message:
        return Issue(
            "error",
            source,
            "BLENDER_RUN_FAILED",
            "Blender could not open the .blend file: it may be damaged, or saved by a newer "
            "Blender.",
            "Open it in Blender to check. If it does not open, use a backup (the .blend1 file "
            "beside it), then build again.",
            source,
            blend,
        )
    if error.exit_code is None:  # refused before Blender started (core/tools/blender.py)
        message = error.user_message
        if blend.name not in message:  # CT Studio's own script
            return _issue("error", source, "BLENDER_RUN_FAILED", message, _RUN_HINT, source)
        return Issue("error", source, "BLENDER_RUN_FAILED", message, _SOURCE_HINT, source, blend)
    message = f"Blender stopped before the export finished (exit code {error.exit_code})."
    return _issue("error", source, "BLENDER_RUN_FAILED", message, _RUN_HINT, source)


def _version_issue(severity: Severity, version: str | None, source: str) -> Issue | None:
    """An issue when ``version`` (``bpy.app.version_string``) is not supported, else None."""
    found = _VERSION.match(version or "")
    if version is None or found is None:
        return None
    number = (int(found.group(1)), int(found.group(2)))
    if number < OLDEST_BLENDER:
        said = "is older than CT Studio supports (4.5 or newer; 5.2 is recommended)."
    elif number[0] >= NEXT_MAJOR:
        said = "is newer than CT Studio has been tested with (up to 5.x; 5.2 is recommended)."
    else:
        return None
    message = f"Blender {version} {said}"
    return _issue(severity, source, "BLENDER_VERSION_UNSUPPORTED", message, _VERSION_HINT, source)


def _kept_warnings(result: ExportResult) -> tuple[str, ...]:
    if result.kind != "kcl":
        return result.warnings
    return tuple(text for text in result.warnings if not _KCL_SKIP_COUNT.match(text))


def _warnings(texts: tuple[str, ...], exporting: str, part: str, source: str) -> list[Issue]:
    """One warning per add-on warning that says something."""
    return [_warning(text, exporting, part, source) for text in texts if text.strip()]


def _warning(text: str, exporting: str, part: str, source: str) -> Issue:
    said = text.strip()
    said += "" if said.endswith((".", "!", "?")) else "."
    message = f"While exporting {exporting}, the add-on warned: {said}"
    return _issue("warning", part, "BLENDER_ADDON_WARNING", message, _WARNING_HINT, source)
