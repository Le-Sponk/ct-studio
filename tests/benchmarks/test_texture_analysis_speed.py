"""P7-T02 timing: 100 different 1024x1024 RGBA pictures analysed in under 3 s.

The pictures are generated (a colour ramp with noise, each one different so the content-hash
cache cannot answer) and written before the clock starts; the time covers reading, hashing,
decoding and measuring every one through the thread pool. A second pass is answered from the
cache. The limit is the phase file's; timings print for docs/dev/BENCHMARKS.md.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from ctstudio.core.textures.analyze import TextureAnalysis, TextureAnalyzer

COUNT = 100
SIDE = 1024
LIMIT_S = 3.0


def _pictures(folder: Path) -> list[Path]:
    rng = np.random.default_rng(2026)
    ramp = np.broadcast_to(np.linspace(0, 200, SIDE).astype(np.uint8), (SIDE, SIDE))
    paths: list[Path] = []
    for n in range(COUNT):
        noise = rng.integers(0, 24, (SIDE, SIDE), dtype=np.uint8)
        alpha = np.full((SIDE, SIDE), 255 if n % 2 else 255 - n, np.uint8)
        pixels = np.dstack([ramp + noise, ramp.T, np.full_like(noise, n), alpha])
        path = folder / f"texture {n:03d}.png"
        Image.fromarray(pixels).save(path, compress_level=1)
        paths.append(path)
    return paths


@pytest.mark.slow
@pytest.mark.benchmark
@pytest.mark.timeout(600)
def test_100_textures_of_1024_px_in_under_3_s(tmp_path: Path) -> None:
    paths = _pictures(tmp_path)
    analyzer = TextureAnalyzer()
    start = time.perf_counter()
    results = analyzer.analyze_all(paths)
    cold = time.perf_counter() - start
    start = time.perf_counter()
    again = analyzer.analyze_all(paths)
    warm = time.perf_counter() - start
    print(f"\n{COUNT} x {SIDE}x{SIDE}: cold {cold:.3f} s, cached {warm:.3f} s")
    analysed = [r for r in results if isinstance(r, TextureAnalysis)]
    assert len(analysed) == COUNT, results
    assert {(r.width, r.height) for r in analysed} == {(SIDE, SIDE)}
    assert {r.alpha for r in analysed} == {"none", "translucent"}
    assert again == results
    assert cold < LIMIT_S
