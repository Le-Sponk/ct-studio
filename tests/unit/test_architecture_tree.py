"""ARCHITECTURE §3 names every module under ``src/ctstudio`` (P7-GATE review): a new module
missing from the source tree fails here, so the tree cannot fall behind again.

Names are matched per file name inside §3's code block; ``a_{b,c}.py`` stands for ``a_b.py``
and ``a_c.py``. ``__init__.py`` files are not listed (except where a package's is meaningful).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def tree_names() -> set[str]:
    text = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    section = text.split("## 3. Source tree", 1)[1].split("\n## ", 1)[0]
    block = section.split("```", 2)[1].split("\nvendor/", 1)[0]  # src/ only
    names: set[str] = set()
    for word in re.findall(r"[\w{},.]+\.py", block):
        if match := re.fullmatch(r"(\w*)\{([\w,]+)\}(\w*)\.py", word):
            head, parts, tail = match.groups()
            names.update(f"{head}{part}{tail}.py" for part in parts.split(","))
        else:
            names.add(word.split("/")[-1])
    return names


def modules() -> list[Path]:
    source = ROOT / "src" / "ctstudio"
    return sorted(p for p in source.rglob("*.py") if p.name != "__init__.py")


def test_every_module_is_in_the_source_tree() -> None:
    listed = tree_names()
    missing = [p.relative_to(ROOT / "src").as_posix() for p in modules() if p.name not in listed]
    assert missing == [], f"add to ARCHITECTURE §3: {missing}"


def test_the_tree_names_no_module_that_is_gone() -> None:
    have = {p.name for p in modules()} | {"__init__.py"}
    planned = {"dolphin.py", "kcl.py", "kmp.py", "kmp_rules.py"}  # marked "planned" there
    assert sorted(tree_names() - have - planned) == []
