"""HTTPS downloads for scripts/bootstrap_tools.py, with archived copies as a fallback."""

from __future__ import annotations

import http.client
import shutil
import time
import urllib.request
from collections.abc import Callable, Sequence
from pathlib import Path

DOWNLOAD_TIMEOUT_S = 600
CHUNK = 1 << 20


class BootstrapError(RuntimeError):
    """A step failed in a way the user must act on."""


def download(url: str, dest: Path) -> None:
    """Fetch url to dest, writing to a temp file first so partials never look complete."""
    if not url.startswith("https://"):
        raise BootstrapError(f"Refusing to download over a non-HTTPS URL: {url}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "ct-studio-bootstrap"})  # noqa: S310
    started = time.monotonic()
    try:
        # S310: the https scheme is enforced above, so file:/custom schemes cannot reach here.
        with urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT_S) as response:  # noqa: S310
            if response.status != 200:
                raise BootstrapError(f"{url} returned HTTP {response.status}")
            with tmp.open("wb") as handle:
                shutil.copyfileobj(response, handle, CHUNK)
    except (OSError, http.client.HTTPException) as exc:
        # URLError (refused, DNS) is an OSError; so are timeouts and resets mid-download.
        tmp.unlink(missing_ok=True)
        reason = getattr(exc, "reason", exc)
        raise BootstrapError(f"Could not download {url}: {reason}") from exc
    tmp.replace(dest)
    size_mb = dest.stat().st_size / 1e6
    print(f"    downloaded {size_mb:.1f} MB in {time.monotonic() - started:.1f}s")


def download_first(
    urls: Sequence[str], dest: Path, fetch: Callable[[str, Path], None] = download
) -> None:
    """Fetch the first of ``urls`` that works (the publisher's, then archived copies).

    Only for archives with a pinned checksum: the caller verifies the file whichever URL gave
    it, so an archived copy is accepted only when it is byte-for-byte the pinned release.
    """
    problems: list[str] = []
    for index, url in enumerate(urls):
        if index:
            print(f"    trying an archived copy: {url}")
        try:
            fetch(url, dest)
        except BootstrapError as exc:
            problems.append(str(exc))
            print(f"    {exc}")
            continue
        return
    raise BootstrapError("\n".join(problems))
