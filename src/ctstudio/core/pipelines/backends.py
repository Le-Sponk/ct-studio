"""Which BRRES backend a build uses, and with which tools (P7-T01d, P7-T05b1/b2).

``backend_for``: the backend ``choose_backend`` picks from a run's found tools (rszst when it
is there, else ABMatt with wimgt, ADR-004). ``chosen_backend``: the project file's backend
when it names one, else the same preference; the build plan (``course_model_step``) and the
course model's status (``components.status``) both use it, so the card names the tools the
build would need. ``backend_tools`` lists them: the backend's own and wimgt with wszst (texture
formats: a run that cannot re-encode a texture stops, P7-T05a3), then the optional ones that
were found. On the rszst route ABMatt is optional: without it the run builds the model without
material settings and says so (``course_model``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from ctstudio.core.pipelines.abmatt_backend import AbmattBackend
from ctstudio.core.pipelines.brres_backend import BackendId, BrresBackend, choose_backend
from ctstudio.core.pipelines.rszst_backend import RszstBackend
from ctstudio.core.project.manifest import Backend
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import CancelToken

REQUIRED: Mapping[BackendId, tuple[str, ...]] = {
    "rszst": ("rszst", "wimgt", "wszst"),
    "abmatt": ("abmatt", "wimgt", "wszst"),
}
OPTIONAL: Mapping[BackendId, tuple[str, ...]] = {"rszst": ("abmatt",), "abmatt": ()}

type Found = Callable[[str], bool]  # whether a tool can be used (by id)


def backend_for(tools: Mapping[str, ToolLocation], cancel: CancelToken) -> BrresBackend:
    """The run's backend; ``NoBackend`` when neither backend's tools were found."""
    return make_backend(choose_backend(frozenset(tools)), tools, cancel)


def chosen_backend(named: Backend, found: Found) -> BackendId:
    """The project file's backend when it names one, else rszst when found, else ABMatt."""
    if named != "default":
        return named
    return "rszst" if found("rszst") else "abmatt"


def backend_tools(backend: BackendId, found: Found) -> tuple[str, ...]:
    """``backend``'s own tools, then its optional ones that were found."""
    return (*REQUIRED[backend], *(tool for tool in OPTIONAL[backend] if found(tool)))


def make_backend(
    backend: BackendId, tools: Mapping[str, ToolLocation], cancel: CancelToken
) -> BrresBackend:
    return RszstBackend(tools, cancel) if backend == "rszst" else AbmattBackend(tools, cancel)
