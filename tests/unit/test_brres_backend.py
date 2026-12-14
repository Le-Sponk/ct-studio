"""The BRRES backend interface (P7-T01a): import options, the typed \"not supported\" error
and which backend is used (ADR-004)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from ctstudio.core.errors import CTStudioError
from ctstudio.core.pipelines.brres_backend import (
    BACKEND_NAMES,
    BACKEND_TOOLS,
    POST_PROCESS_TOOLS,
    SET_UP_ABMATT,
    SET_UP_RSZST,
    SET_UP_WIIMM,
    TEXTURE_TOOLS,
    BackendId,
    BackendUnsupported,
    ImportOptions,
    NoBackend,
    Operation,
    TextureSpec,
    choose_backend,
)
from ctstudio.core.tools.registry import TOOL_BY_ID

NO_TOOLS: frozenset[str] = frozenset()


def outcome(call: Callable[[], object]) -> object:
    """What ``call`` returned, or the exception it raised."""
    try:
        return call()
    except Exception as exc:
        return exc


def raised(call: Callable[[], object]) -> Exception | None:
    result = outcome(call)
    return result if isinstance(result, Exception) else None


def test_import_options_default_to_no_mipmaps_and_no_captured_edits() -> None:
    options = ImportOptions()
    assert (options.mipmaps, options.min_mipmap_size, options.material_state) == (0, 8, None)
    assert ImportOptions(10, 1, Path("captured")).material_state == Path("captured")
    assert ImportOptions(mipmaps=3, min_mipmap_size=1024).min_mipmap_size == 1024


@pytest.mark.parametrize(
    ("mipmaps", "size", "reason"),
    [
        (-1, 8, "mipmaps must be a whole number from 0 to 10, not -1"),
        (11, 8, "mipmaps must be a whole number from 0 to 10, not 11"),
        (True, 8, "mipmaps must be a whole number from 0 to 10, not True"),
        (2, 0, "min_mipmap_size must be a power of two from 1 to 1024, not 0"),
        (2, 12, "min_mipmap_size must be a power of two from 1 to 1024, not 12"),
        (2, 2048, "min_mipmap_size must be a power of two from 1 to 1024, not 2048"),
        (2, True, "min_mipmap_size must be a power of two from 1 to 1024, not True"),
    ],
)
def test_import_options_refuse_counts_no_backend_can_make(
    mipmaps: int, size: int, reason: str
) -> None:
    error = raised(lambda: ImportOptions(mipmaps=mipmaps, min_mipmap_size=size))
    assert isinstance(error, ValueError), error
    assert str(error) == reason


@pytest.mark.parametrize(
    ("available", "chosen"),
    [
        (frozenset({"rszst"}), "rszst"),
        (frozenset({"rszst", "abmatt", "wimgt"}), "rszst"),
        (frozenset({"abmatt", "wimgt"}), "abmatt"),
        (frozenset({"abmatt", "wimgt", "wszst"}), "abmatt"),
    ],
)
def test_rszst_imports_when_it_is_there_else_abmatt(
    available: frozenset[str], chosen: BackendId
) -> None:
    assert outcome(lambda: choose_backend(available)) == chosen


@pytest.mark.parametrize(
    "available",
    [NO_TOOLS, frozenset({"abmatt"}), frozenset({"wimgt"}), frozenset({"wszst", "blender"})],
)
def test_no_backend_is_a_typed_error_naming_both_ways_out(available: frozenset[str]) -> None:
    error = raised(lambda: choose_backend(available))
    assert isinstance(error, NoBackend), error
    assert isinstance(error, CTStudioError)
    assert error.user_message == "No program that makes course models is set up."
    assert error.hint == (
        "Set up RiiStudio CLI, or ABMatt with Wiimms Image Tool, in Settings → Tools; from a "
        "terminal, `ctstudio setup rszst` sets up RiiStudio CLI."
    )


def test_each_backend_names_the_tools_it_needs_as_the_tools_page_does() -> None:
    assert BACKEND_TOOLS == {"rszst": frozenset({"rszst"}), "abmatt": {"abmatt", "wimgt"}}
    assert POST_PROCESS_TOOLS == frozenset({"abmatt", "wimgt"})
    assert BACKEND_NAMES == {"rszst": "RiiStudio CLI", "abmatt": "ABMatt"}
    names = {tool: TOOL_BY_ID[tool].name for tool in ("rszst", "abmatt", "wimgt")}
    assert names == {"rszst": "RiiStudio CLI", "abmatt": "ABMatt", "wimgt": "Wiimms Image Tool"}


@pytest.mark.parametrize(
    ("operation", "words"),
    [
        ("set_texture_formats", "change texture formats"),
        ("capture_material_state", "capture material edits to reapply after the next export"),
        ("apply_material_settings", "change material settings (translucency and cull mode)"),
        ("reapply_material_state", "reapply captured material edits"),
    ],
)
def test_unsupported_says_which_backend_cannot_do_what(operation: Operation, words: str) -> None:
    error = BackendUnsupported("abmatt", operation, hint=SET_UP_RSZST)
    assert isinstance(error, CTStudioError)
    assert (error.backend, error.operation) == ("abmatt", operation)
    assert error.user_message == f"The ABMatt model backend cannot {words}."
    assert error.hint == SET_UP_RSZST
    other = BackendUnsupported("rszst", operation, hint="Open it in BrawlCrate.")
    assert other.user_message == f"The RiiStudio CLI model backend cannot {words}."


def test_the_set_up_hints_name_both_ways_out() -> None:
    assert SET_UP_RSZST == (
        "Set up RiiStudio CLI in Settings → Tools (CT Studio then uses it for course models), "
        "or make this change by hand in BrawlCrate or RiiStudio."
    )
    assert SET_UP_ABMATT == (
        "Set up ABMatt and Wiimms Image Tool in Settings → Tools (CT Studio changes materials "
        "with them), or make this change by hand in BrawlCrate or RiiStudio."
    )
    assert SET_UP_WIIMM == (
        "Set up Wiimms SZS Tool and Wiimms Image Tool in Settings → Tools (CT Studio changes "
        "texture formats with them), or make this change by hand in BrawlCrate or RiiStudio."
    )


def test_texture_formats_need_the_wiimm_tools_the_hint_names() -> None:
    assert TEXTURE_TOOLS == frozenset({"wszst", "wimgt"})
    names = {TOOL_BY_ID[tool].name for tool in TEXTURE_TOOLS}
    assert names == {"Wiimms SZS Tool", "Wiimms Image Tool"}


def test_a_texture_spec_holds_a_format_mipmaps_and_its_picture() -> None:
    spec = TextureSpec("road", "IA8", 10, Path("road.png"))
    assert (spec.name, spec.format, spec.mipmaps, spec.image) == (
        "road",
        "IA8",
        10,
        Path("road.png"),
    )
    assert TextureSpec("road", "CMPR", 0, Path("road.png")).mipmaps == 0


@pytest.mark.parametrize("fmt", ["C8", "cmpr", "TEX.CMPR", ""])
def test_a_texture_spec_refuses_a_format_wimgt_cannot_make(fmt: str) -> None:
    error = raised(lambda: TextureSpec("road", fmt, 0, Path("road.png")))  # type: ignore[arg-type]
    assert isinstance(error, ValueError), error
    assert str(error) == (
        f"format must be one of CMPR, I4, I8, IA4, IA8, RGB565, RGB5A3, RGBA32, not {fmt!r}"
    )


@pytest.mark.parametrize("mipmaps", [-1, 11, True, 2.0])
def test_a_texture_spec_refuses_counts_no_backend_can_make(mipmaps: int) -> None:
    error = raised(lambda: TextureSpec("road", "IA8", mipmaps, Path("road.png")))
    assert isinstance(error, ValueError), error
    assert str(error) == f"mipmaps must be a whole number from 0 to 10, not {mipmaps!r}"


def test_rszst_without_abmatt_cannot_change_materials() -> None:
    """RiiStudio CLI imports, ABMatt changes materials (ADR-004): with rszst alone the default
    backend is chosen, and its material step says what to set up (P7-T01b raises this)."""
    assert outcome(lambda: choose_backend(frozenset({"rszst"}))) == "rszst"
    assert not POST_PROCESS_TOOLS <= frozenset({"rszst"})
    error = BackendUnsupported("rszst", "apply_material_settings", hint=SET_UP_ABMATT)
    assert error.user_message == (
        "The RiiStudio CLI model backend cannot change material settings (translucency and "
        "cull mode)."
    )
