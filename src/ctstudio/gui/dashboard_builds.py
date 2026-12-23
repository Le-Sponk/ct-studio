"""Coordinate dashboard presentation through the existing application build owner.

A run that only exports the .blend (Export now, or a save of the .blend) keeps the last
build's output in the log and its results on the cards (P7-T05e2, owner decision
2026-12-23): a save after a failed build must not hide the failure. The first export after
a build adds a line saying so (none when no build is shown); the exports' output follows.
A build clears both, as does showing a project again.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, cast

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QWidget

from ctstudio.core.build.blender_export import STEP_ID as EXPORT_STEP
from ctstudio.core.build.events import (
    BuildEvent,
    BuildStarted,
    BuildSummary,
    CommandRun,
    LogLine,
    NodeFailed,
    NodeFinished,
    NodeSkipped,
    NodeStarted,
)
from ctstudio.core.build.hook_trust import HookTrust
from ctstudio.core.build.hooks import HookScript, HooksNotAllowed, ShownText, shown_text
from ctstudio.core.errors import CTStudioError
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.project.project import Project
from ctstudio.gui.hook_question import ask_hooks
from ctstudio.gui.views.build_controls import BuildControls
from ctstudio.gui.views.build_log import BuildLogPanel
from ctstudio.gui.views.dashboard_follow import DashboardFollower

if TYPE_CHECKING:
    from ctstudio.gui.views.dashboard import Dashboard


type AskHooks = Callable[[QWidget | None, Sequence[tuple[HookScript, ShownText]]], bool]


class _Stopped(CTStudioError):
    """The user chose not to build: shown without "failed"."""


_REFUSED = _Stopped(
    "Nothing was built: you chose not to run this project's scripts.",
    hint="Build again to be asked again, or empty the [hooks] paths in ctstudio.toml.",
)
KEPT = "Export only: the last build's output above and its results on the cards are kept."
_CHANGING = CTStudioError(
    "A script of this project kept changing while CT Studio read it, so nothing was built.",
    hint="Wait until the scripts are saved, then build again.",
)


@dataclass(frozen=True)
class _Run:
    project: Project
    root: Path
    manifest: Manifest


class DashboardBuilds(QObject):
    """No work or project ownership: just requests and matching run presentation."""

    run_started = Signal()  # ``start`` began a run (P6-T05b)
    run_planned = Signal(object)  # the steps of the page's run (a tuple), when it starts

    def __init__(self, page: Dashboard) -> None:
        super().__init__(page)
        self.page = page
        self._services = page.services
        self.log = BuildLogPanel(page)
        self.controls = BuildControls(page)
        self.follow = DashboardFollower(self)
        self.can_start: Callable[[], bool] = lambda: True
        self.closing = False  # the window is closing: ``ready`` says no (P6-T05b)
        self.ask_hooks: AskHooks = ask_hooks  # the question about the project's scripts
        self.trust_path: Path | None = None  # None: the user's hook_trust.json
        self._release = False
        self._again: bool | None = None  # a build to start again once ready (its release flag)
        self._changing = False  # a script changed while being read: read again only once
        self._run: _Run | None = None
        self._steps: set[str] = set()
        self._terminal: set[str] = set()
        self._working: set[str] = set()
        self._cancelled = False
        self._kept = False  # the log shows a build's output, not yet followed by KEPT
        self.controls.build_requested.connect(self.start)
        self.controls.cancel_requested.connect(self.cancel)
        controller = page.services.build
        controller.build_event.connect(self._event)
        controller.finished.connect(self._finished)
        controller.failed.connect(self._failed)
        controller.notice.connect(self._notice)
        controller.running_changed.connect(self.sync)

    def sync(self, _running: bool = False) -> None:
        if self._again is not None and self.ready():  # the scripts were just allowed
            release, self._again = self._again, None
            self.start(release)
            return
        self.controls.set_state(
            enabled=self._eligible(), running=self._matches() and self.page.services.build.running
        )

    def _eligible(self) -> bool:
        project = self.page.bound_project
        return (
            self.page.services is self._services
            and self.page.is_idle()
            and project is not None
            and not project.read_only
            and not self.page.services.status.busy
        )

    def _matches(self) -> bool:
        run = self._run
        return (
            run is not None
            and self.page.services is self._services
            and self.page.is_current()
            and self.page.bound_project is run.project
            and run.project.root == run.root
            and run.project.manifest is run.manifest
        )

    def ready(self) -> bool:
        """Whether ``start`` would start a run now (P6-T05b queues an export until then);
        never while the window closes."""
        return not self.closing and self._eligible() and self.can_start()

    def start(self, release: bool = False, *, export: bool = False, saved: bool = False) -> None:
        """A test or release build, or with ``export`` just the Blender export (P6-T05a);
        ``saved``: a save of the .blend started it (P6-T05b), which the bar says."""
        project = self.page.bound_project
        if not self._eligible() or project is None or not self.can_start():
            return
        self._run = _Run(project, project.root, project.manifest)
        self._release = release
        self.controls.clear()
        self._reset(export)
        self.controls.begin(release, export=export, saved=saved)
        self.follow.start()
        try:
            services = self.page.services
            if export:
                started = services.start_build(release=release, only=EXPORT_STEP)
            else:
                started = services.start_build(release=release)
        except CTStudioError as exc:
            self._failed(exc)
        else:
            if started:
                self.run_started.emit()
            elif not self.page.services.build.running and self._matches():
                self._failed(RuntimeError("The build did not start. Try again."))
        self.sync()

    def _reset(self, export: bool) -> None:
        """A build starts the log and the cards' results afresh; an export keeps them."""
        if export:  # the last build stays readable (P7-T05e2)
            self._forget_steps()
            if self._kept:  # once, and only after a build's output
                self.log.append(LogLine(EXPORT_STEP, KEPT))
            self._kept = False
        else:
            self.log.clear()
            self._clear_cards()
            self._kept = True

    def cancel(self) -> None:
        """Cancellation is a request, never a shutdown or project release."""
        if self._matches() and self.page.services.build.running and not self._cancelled:
            self._cancelled = True
            self.page.services.build.cancel()

    def _notice(self, text: str) -> None:
        if self._matches():
            self.controls.show_notice(text)

    def _failed(self, payload: object) -> None:
        if self._matches() and isinstance(payload, HooksNotAllowed):
            payload = self._hooks(payload)
        if payload is None:  # handled: _again says whether it starts again once ready
            self._run = None
            self.sync()
            return
        self._changing = False  # the run ended: the next request may read scripts again
        if self._matches() and isinstance(payload, _Stopped):
            self._end_unfinished("not run")
            self.controls.show_stopped(str(payload))
        elif self._matches() and isinstance(payload, BaseException):
            text = "failed" if isinstance(payload, Exception) else "cancelled"
            self._end_unfinished(text)
            self.controls.show_error(payload)
        self._run = None
        self.sync()

    def _hooks(self, refused: HooksNotAllowed) -> BaseException | None:
        """Ask about the project's scripts (P7-T06c2): None when handled without an error
        (``_again`` set when the build starts again: allowed now, or a script changed while
        it was being read, read again once)."""
        run = self._run
        if run is None:  # not after _matches(); kept for the type checker
            return refused
        texts = [(script, shown_text(script)) for script in refused.scripts]
        shown = [(script, text) for script, text in texts if text is not None]
        if len(shown) != len(texts):
            return self._read_again()
        if not self.ask_hooks(self.page, shown):
            return _REFUSED
        return self._remember(run, refused)

    def _read_again(self) -> BaseException | None:
        """A script changed after the plan read it: start again once, then give up."""
        if self._changing:
            return _CHANGING
        self._changing, self._again = True, self._release
        return None

    def _remember(self, run: _Run, refused: HooksNotAllowed) -> BaseException | None:
        """Save the allowed scripts; start again if the page is still on this run."""
        allowed = {script.kind: script.fingerprint for script in refused.scripts}
        try:
            HookTrust.load(self.trust_path).allow(run.root, allowed)
        except CTStudioError as error:
            return error
        if self._run is run and self._matches():  # still this page's run
            self._again = self._release
        return None

    def _end_unfinished(self, text: str) -> None:
        for step in self._steps - self._terminal:
            self._show_step(step, text if step in self._working else "not run")
        self._working.clear()

    def _event(self, payload: object) -> None:
        if self._matches():
            self.controls.show_event(cast(BuildEvent, payload))
            self._card_event(payload)
            if isinstance(payload, (LogLine, CommandRun)):
                self.log.append(payload)

    def _card_event(self, event: object) -> None:
        if isinstance(event, BuildStarted):
            self._steps = set(event.steps)
            self.run_planned.emit(tuple(event.steps))
            return
        if not isinstance(event, (NodeStarted, NodeFinished, NodeSkipped, NodeFailed)):
            return
        if event.node_id not in self._steps or event.node_id in self._terminal:
            return
        text = "working"
        if isinstance(event, NodeFinished):
            text = "done"
        elif isinstance(event, NodeSkipped):
            text = "unchanged"
        elif isinstance(event, NodeFailed):
            text = "cancelled" if event.cancelled else "failed"
        if not isinstance(event, NodeStarted):
            self._terminal.add(event.node_id)
            self._working.discard(event.node_id)
        else:
            self._working.add(event.node_id)
        self._show_step(event.node_id, text)

    def _show_step(self, step: str, text: str) -> None:
        prefix, _, component = step.partition(":")
        if prefix == "stage" and component in self.page.cards:
            self.page.cards[component].show_build_state(f"Build: {text}")

    def _forget_steps(self) -> None:
        self._steps.clear()
        self._terminal.clear()
        self._working.clear()
        self._cancelled = False

    def _clear_cards(self) -> None:
        self._forget_steps()
        for card in self.page.cards.values():
            card.show_build_state("")

    def clear(self) -> None:
        """Rebinding forgets presentation, never cancels/releases a build owner."""
        self._run, self._again, self._changing = None, None, False
        self._kept = False
        self.follow.stop()
        self.log.clear(collapse=True)
        self.controls.clear()
        self._clear_cards()

    def _finished(self, payload: object) -> None:
        self._changing = False
        if self._matches() and isinstance(payload, BuildSummary):
            for steps, text in (
                (payload.ran, "done"),
                (payload.skipped, "unchanged"),
                (payload.failed, "failed"),
                (payload.cancelled, "cancelled"),
                (payload.not_run, "not run"),
            ):
                for step in steps:
                    self._show_step(step, text)
                    self._terminal.add(step)
            self._end_unfinished("cancelled" if payload.outcome == "cancelled" else "failed")
            self.controls.show_summary(payload)
            self._run = None
            self.sync()
