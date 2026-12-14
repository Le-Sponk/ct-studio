"""The BRRES backend for one build run (P7-T01d): the one ``choose_backend`` picks.

rszst when it is there, else ABMatt with wimgt (ADR-004), built from the run's found tool
paths and its ``CancelToken``, which every tool the backend starts receives.
"""

from __future__ import annotations

from collections.abc import Mapping

from ctstudio.core.pipelines.abmatt_backend import AbmattBackend
from ctstudio.core.pipelines.brres_backend import BrresBackend, choose_backend
from ctstudio.core.pipelines.rszst_backend import RszstBackend
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken


def backend_for(tools: Mapping[str, ToolLocation], cancel: CancelToken) -> BrresBackend:
    """The run's backend; ``NoBackend`` when neither backend's tools were found."""
    if choose_backend(frozenset(tools)) == "rszst":
        return RszstBackend(tools, cancel)
    return AbmattBackend(tools, cancel)
