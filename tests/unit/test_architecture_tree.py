"""ARCHITECTURE §3 names every module under ``src/ctstudio`` in its own package (P7-GATE
review): a new module missing from the source tree fails here, so the tree cannot fall behind
again. Paths are compared, not file names, because some names (``capture.py``, ``forget.py``,
``status.py``…) live in more than one package.

§3's code block is read as a tree: a line starting with ``name/`` opens that package at its
indent, and the ``.py`` names after it, or on the lines below indented deeper, are its files.
``a_{b,c}.py`` stands for ``a_b.py`` and ``a_c.py``; ``# …`` comments (where planned modules
are named) are ignored.
``__init__.py`` files are not listed (except where a package's is meaningful).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _names(word: str) -> list[str]:
    if match := re.fullmatch(r"(\w*)\{([\w,]+)\}(\w*)\.py", word):
        head, parts, tail = match.groups()
        return [f"{head}{part}{tail}.py" for part in parts.split(",")]
    return [word]


def _block() -> str:
    """§3's code block, ``src/`` part only."""
    text = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    section = text.split("## 3. Source tree", 1)[1].split("\n## ", 1)[0]
    return section.split("```", 2)[1].split("\nvendor/", 1)[0]


def _package(stack: list[tuple[int, str]], indent: int, words: list[str]) -> list[str]:
    """Close the packages this line is not inside; open the one it starts, if any. Returns
    the line's remaining words; ``stack[-1]`` is then the package they belong to."""
    while stack and stack[-1][0] >= indent:
        stack.pop()
    if words[0].endswith("/"):
        stack.append((indent, f"{stack[-1][1] if stack else ''}{words[0]}"))
        return words[1:]
    return words


def tree_paths() -> set[str]:
    """Each module §3 lists, as a path under ``src/ctstudio`` with "/"."""
    stack: list[tuple[int, str]] = []  # (indent, package path) of the open packages
    paths: set[str] = set()
    for raw in _block().splitlines():
        line = re.sub(r"\s#.*", "", raw).rstrip()
        if not line.strip() or line.startswith("src/ctstudio/"):
            continue
        words = _package(stack, len(line) - len(line.lstrip()), line.split())
        package = stack[-1][1] if stack else ""
        paths.update(f"{package}{n}" for w in words if w.endswith(".py") for n in _names(w))
    return paths


def modules() -> set[str]:
    source = ROOT / "src" / "ctstudio"
    return {
        p.relative_to(source).as_posix() for p in source.rglob("*.py") if p.name != "__init__.py"
    }


def test_every_module_is_in_its_package_in_the_source_tree() -> None:
    missing = sorted(modules() - tree_paths())
    assert missing == [], f"add to ARCHITECTURE §3 under its package: {missing}"


def test_the_tree_names_no_module_that_is_gone() -> None:
    listed = {p for p in tree_paths() if not p.endswith("__init__.py")}
    assert sorted(listed - modules()) == []  # planned modules are named in comments only
