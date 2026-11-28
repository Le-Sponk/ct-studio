"""TD-014: a NaN kept from ctstudio.toml must not make an unchanged manifest look changed."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
import tomli_w

from ctstudio.core.project import manifest_io
from ctstudio.core.project.manifest import Manifest
from ctstudio.core.project.project import Project

NAN_TABLE = """
[future_nan]
values = [1.0, nan, -nan]
inner = { x = nan, deeper = { y = [nan] } }
"""


def _with(tmp_path: Path, top: str, name: str = "a", tables: str = "") -> Manifest:
    """A real project's manifest with top-level keys ``top`` and the tables ``tables`` added.

    Every manifest gets the same project name, so only the added keys can differ."""
    with Project.create(tmp_path / f"NaN {name} é", "NaN é") as project:
        raw = project.manifest_path.read_text(encoding="utf-8")
    path = tmp_path / f"{name}.toml"
    path.write_text(top + raw + tables, encoding="utf-8")
    return manifest_io.load(path)


def test_two_reads_of_one_file_with_nan_are_the_same(tmp_path: Path) -> None:
    top = "odd_top = nan\n"
    first = _with(tmp_path, top, "a", NAN_TABLE)
    second = _with(tmp_path, top, "b", NAN_TABLE)
    assert first != second, "the trap this guards against: nan != nan"
    assert manifest_io.same(first, second)


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("odd_top = nan\n", "odd_top = 1.0\n"),
        ("odd_top = [nan]\n", "odd_top = [nan, nan]\n"),
        ("odd_top = [nan]\n", "odd_top = { a = nan }\n"),
        ("odd_top = { a = nan }\n", "odd_top = { b = nan }\n"),
        ("odd_top = nan\n", "odd_top = 'nan'\n"),
        ("odd_top = nan\nb = 1\n", "odd_top = nan\nb = 1.0\n"),  # written differently
    ],
)
def test_a_real_difference_next_to_nan_still_counts(tmp_path: Path, left: str, right: str) -> None:
    assert not manifest_io.same(_with(tmp_path, left, "a"), _with(tmp_path, right, "b"))


def test_the_sign_of_nan_is_ignored_since_a_save_writes_plain_nan(tmp_path: Path) -> None:
    a, b = _with(tmp_path, "odd_top = nan\n", "a"), _with(tmp_path, "odd_top = -nan\n", "b")
    assert manifest_io.same(a, b)
    data = manifest_io.as_data(b)
    assert "odd_top = nan" in tomli_w.dumps(data), "tomli-w now keeps the sign: revisit TD-014"


def test_a_changed_known_setting_still_counts_with_nan_present(tmp_path: Path) -> None:
    a = _with(tmp_path, "odd_top = nan\n")
    changed = replace(a, build=replace(a.build, auto_add=not a.build.auto_add))
    assert not manifest_io.same(a, changed)


def test_without_nan_it_is_plain_equality(tmp_path: Path) -> None:
    a = _with(tmp_path, "odd_top = [1, 'x']\n")
    assert manifest_io.same(a, a) and manifest_io.same(a, replace(a))
    assert not manifest_io.same(a, replace(a, project=replace(a.project, author="someone")))
