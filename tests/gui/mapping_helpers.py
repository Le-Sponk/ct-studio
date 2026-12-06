"""A gated Blender stand-in, mapping service and dialog set-up for the mapping dialog tests.

Blender is replaced by a fake returning a recorded real inspection
(``tests/fakes/recordings/blender/5.2.2/``); the rest of ``MappingService`` is real: the
project file, the user settings and the save with its stale-input checks.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from pytestqt.qtbot import QtBot
from test_new_project_window import quiet_services
from waits import settled

from ctstudio.core.bridge.addon import ADDON_FOLDER
from ctstudio.core.bridge.inspection import Inspection, read_inspection
from ctstudio.core.bridge.job import Job
from ctstudio.core.bridge.mapping_names import PARTS, Part
from ctstudio.core.errors import Cancelled
from ctstudio.core.project import settings
from ctstudio.core.project.project import Project
from ctstudio.core.tools.process import CancelToken
from ctstudio.gui.mapping_service import Chosen, MappingService
from ctstudio.gui.project_details import DetailsSnapshot
from ctstudio.gui.services import AppServices
from ctstudio.gui.views.mapping_dialog import MappingDialog

RECORDED = Path(__file__).resolve().parents[1] / "fakes" / "recordings" / "blender" / "5.2.2"
FIXTURE = read_inspection(RECORDED / "inspection-fixture.json")
WORKING = read_inspection(RECORDED / "inspection-working-copy.json")
WAIT_S = 10


class GatedBlender:
    """Returns ``result`` (or raises it); ``gate`` holds the run open until set or cancelled.

    On a cancel it sets ``saw_cancel``, waits for ``release`` (when given) and raises
    ``Cancelled``, as the real runner does after stopping Blender.
    """

    def __init__(self, result: Inspection | Exception = FIXTURE) -> None:
        self.result = result
        self.gate: threading.Event | None = None
        self.release: threading.Event | None = None
        self.saw_cancel = threading.Event()
        self.calls: list[tuple[CancelToken | None, threading.Thread]] = []

    def __call__(self, job: Job, executable: Path | None, cancel: CancelToken | None) -> Inspection:
        del job, executable
        self.calls.append((cancel, threading.current_thread()))
        gate, deadline = self.gate, time.monotonic() + WAIT_S
        while gate is not None and not gate.is_set() and time.monotonic() < deadline:
            if cancel is not None and cancel.cancelled:
                self.saw_cancel.set()
                release = self.release
                if release is not None:
                    release.wait(WAIT_S)
                raise Cancelled("Inspecting the .blend")
            gate.wait(0.01)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class GatedMapping(MappingService):
    """The real service, recording each save (with its thread), which may be held or fail."""

    def __init__(self, blender: GatedBlender, folder: Path) -> None:
        addon = folder / "add-on é" / ADDON_FOLDER
        addon.mkdir(parents=True, exist_ok=True)
        (addon / "__init__.py").write_text("# stand-in\n", encoding="utf-8")
        self.settings_path = folder / "settings é" / settings.FILE_NAME
        super().__init__(inspect=blender, settings_path=self.settings_path, addon=addon)
        self.blender = blender
        self.save_gate: threading.Event | None = None
        self.save_error: Exception | None = None
        self.saves: list[tuple[dict[Part, str | None], threading.Thread]] = []

    def save(self, project: Project, snapshot: DetailsSnapshot, chosen: Chosen) -> DetailsSnapshot:
        self.saves.append((dict(chosen), threading.current_thread()))
        gate = self.save_gate
        if gate is not None:
            assert gate.wait(WAIT_S)
        if self.save_error is not None:
            raise self.save_error
        return super().save(project, snapshot, chosen)


def mapping_project(
    folder: Path, *, saved: Mapping[Part, str | None] | None = None, blend: bool = True
) -> Project:
    """A writable project with a ``.blend`` (unless not ``blend``) and, when given, a saved
    mapping."""
    folder.mkdir(parents=True, exist_ok=True)
    project = Project.create(folder / "Mapping é 空", "Mapping é")
    (project.root / "track ü.blend").write_bytes(b"BLENDER stand-in")
    old = project.manifest
    collections = old.blender.collections
    if saved is not None:
        names = {part: saved[part] or "" for part in PARTS}
        collections = replace(collections, **names, reviewed=True)
    project.save(
        replace(
            old,
            project=replace(old.project, blend="track ü.blend" if blend else None),
            blender=replace(old.blender, collections=collections),
        )
    )
    return project


def release_all(work: GatedMapping) -> None:
    for gate in (work.blender.gate, work.blender.release, work.save_gate):
        if gate is not None:
            gate.set()


@contextmanager
def mapping(
    qtbot: QtBot,
    folder: Path,
    blender: GatedBlender | None = None,
    *,
    saved: Mapping[Part, str | None] | None = None,
    blend: bool = True,
    wait: bool = True,
) -> Generator[tuple[MappingDialog, AppServices, Project, GatedMapping]]:
    services = quiet_services()
    project = mapping_project(folder, saved=saved, blend=blend)
    services.adopt(project)
    work = GatedMapping(blender if blender is not None else GatedBlender(), folder)
    dialog = MappingDialog(services, service=work)
    qtbot.addWidget(dialog)
    dialog.open()
    try:
        if wait:
            qtbot.waitUntil(lambda: not dialog.busy)
        yield dialog, services, project, work
    finally:
        release_all(work)
        # settled, not waitUntil: a timeout here would hide the test's own failed assertion
        idle = settled(qtbot, lambda: not dialog.busy)
        dialog.reject()
        assert services.shutdown(10)
        assert idle, "the dialog was still busy at the end of the test"


def texts(dialog: MappingDialog, part: Part) -> list[str]:
    combo = dialog.combos[part]
    return [combo.itemText(index) for index in range(combo.count())]


def pick(dialog: MappingDialog, part: Part, name: str | None) -> None:
    """Choose the item holding ``name`` (None: "(none)"), as a user would."""
    combo = dialog.combos[part]
    found = [i for i in range(combo.count()) if combo.itemData(i) == name]
    assert len(found) == 1, f"{name!r} offered {len(found)} times for the {part}"
    combo.setCurrentIndex(found[0])


def plain(text: str) -> str:
    """A label's text without the invisible line-break chances added for long names."""
    return text.replace("\u200b", "")
