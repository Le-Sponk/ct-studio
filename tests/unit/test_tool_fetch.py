"""Archived copies as a download fallback (scripts/tool_fetch.py, HC1 repair 2026-11-30).

szs.wiimm.de refused connections on 2026-11-30; the bootstrap now tries the Internet Archive's
copy, but only for archives with a pinned checksum, which is checked whichever URL gave it.
"""

from __future__ import annotations

import dataclasses
import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import bootstrap_tools as bt  # type: ignore[reportMissingImports] - scripts path inserted above
import tool_catalogue as tc  # type: ignore[reportMissingImports]
import tool_fetch  # type: ignore[reportMissingImports]

PAYLOAD = b"pinned release" * 100
PINNED = hashlib.sha256(PAYLOAD).hexdigest()
MAIN = "https://example.invalid/tool.tar.gz"
COPY = "https://web.archive.org/web/1id_/https://example.invalid/tool.tar.gz"


def _network(monkeypatch: pytest.MonkeyPatch, answers: dict[str, bytes | None]) -> list[str]:
    """Stub bootstrap's download: a URL gives its bytes, or fails when mapped to None."""
    calls: list[str] = []

    def fake(url: str, dest: Path) -> None:
        calls.append(url)
        body = answers[url]
        if body is None:
            raise bt.BootstrapError(f"Could not download {url}: [Errno 111] Connection refused")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)

    monkeypatch.setattr(bt, "download", fake)
    return calls


def _spec(**fields: object) -> tc.Download:
    values: dict[str, object] = {"url": MAIN, "archive": "tool.tar.gz", "mirrors": (COPY,)}
    values.update(fields)
    return tc.Download(**values)  # type: ignore[arg-type]


@pytest.fixture(autouse=True)
def _tools_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bt, "TOOLS_DIR", tmp_path / ".tools")


def test_a_site_that_is_down_falls_back_to_the_archived_copy(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = _network(monkeypatch, {MAIN: None, COPY: PAYLOAD})
    path, digest = bt.fetch_verified(_spec(sha256=PINNED), "tool", force=False)
    assert calls == [MAIN, COPY]
    assert (path.read_bytes(), digest) == (PAYLOAD, PINNED)
    out = capsys.readouterr().out
    assert "Connection refused" in out and f"trying an archived copy: {COPY}" in out
    assert "sha256 matches the pinned checksum" in out


def test_the_publisher_is_tried_first_and_the_copy_only_when_needed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _network(monkeypatch, {MAIN: PAYLOAD, COPY: PAYLOAD})
    bt.fetch_verified(_spec(sha256=PINNED), "tool", force=False)
    assert calls == [MAIN]


def test_an_archived_copy_that_differs_from_the_pin_is_refused_and_deleted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _network(monkeypatch, {MAIN: None, COPY: b"something else"})
    refused = None
    try:
        bt.fetch_verified(_spec(sha256=PINNED), "tool", force=False)
    except bt.BootstrapError as exc:
        refused = exc
    assert refused is not None and "checksum mismatch" in str(refused)
    assert not (bt.TOOLS_DIR / "_downloads" / "tool.tar.gz").exists()


def test_without_a_pinned_checksum_no_copy_is_tried(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _network(monkeypatch, {MAIN: None, COPY: PAYLOAD})
    refused = None
    try:
        bt.fetch_verified(_spec(sha256=None), "tool", force=False)
    except bt.BootstrapError as exc:
        refused = exc
    assert calls == [MAIN]
    assert refused is not None and str(refused) == (
        f"Could not download {MAIN}: [Errno 111] Connection refused"
    )


def test_when_every_url_fails_the_error_names_each(monkeypatch: pytest.MonkeyPatch) -> None:
    _network(monkeypatch, {MAIN: None, COPY: None})
    refused = None
    try:
        bt.fetch_verified(_spec(sha256=PINNED), "tool", force=False)
    except bt.BootstrapError as exc:
        refused = exc
    assert refused is not None and str(refused) == (
        f"Could not download {MAIN}: [Errno 111] Connection refused\n"
        f"Could not download {COPY}: [Errno 111] Connection refused"
    )


def test_download_first_uses_the_real_downloader_by_default(tmp_path: Path) -> None:
    refused = None
    try:
        tool_fetch.download_first(["http://example.invalid/a"], tmp_path / "a")
    except tool_fetch.BootstrapError as exc:
        refused = exc
    assert refused is not None and "non-HTTPS" in str(refused)
    assert bt.BootstrapError is tool_fetch.BootstrapError


@pytest.mark.parametrize(
    "problem",
    [TimeoutError("timed out"), ConnectionResetError("reset by peer")],
    ids=["timeout", "reset"],
)
def test_a_download_that_breaks_off_is_reported_and_leaves_no_partial_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, problem: OSError
) -> None:
    def urlopen(*_args: object, **_kwargs: object) -> object:
        (tmp_path / "a.tar.gz.part").write_bytes(b"half")
        raise problem

    monkeypatch.setattr(tool_fetch.urllib.request, "urlopen", urlopen)
    refused: Exception | None = None
    try:
        tool_fetch.download("https://example.invalid/a.tar.gz", tmp_path / "a.tar.gz")
    except Exception as exc:  # anything but BootstrapError must fail the asserts below
        refused = exc
    assert type(refused) is tool_fetch.BootstrapError
    assert str(refused) == f"Could not download https://example.invalid/a.tar.gz: {problem}"
    assert sorted(path.name for path in tmp_path.iterdir()) == []


def test_every_archived_copy_is_https_and_backed_by_a_pinned_checksum() -> None:
    with_copies = [
        (tool.name, plat, spec)
        for tool in tc.ALL_TOOLS.values()
        for plat, spec in tool.downloads.items()
        if spec.mirrors
    ]
    assert {(name, plat) for name, plat, _ in with_copies} >= {
        ("wiimms-szs-tools", "linux-x86_64"),
        ("wiimms-szs-tools", "windows-x86_64"),
    }
    for name, plat, spec in with_copies:
        assert spec.sha256 and len(spec.sha256) == 64, (name, plat)
        for mirror in spec.mirrors:
            assert mirror.startswith("https://web.archive.org/web/"), mirror
            assert mirror.endswith(spec.url), (mirror, spec.url)


def test_the_catalogue_s_download_type_defaults_to_no_copies() -> None:
    plain = tc.Download(url=MAIN, archive="tool.tar.gz")
    assert plain.mirrors == ()
    assert dataclasses.replace(plain, sha256=PINNED).mirrors == ()
