"""The user guide describes every Project menu item (P7-GATE review: Course materials… had no
section of its own). Each ``_action(owner, "…")`` text in ``gui/project_menu.py`` under the
Project menu must open a section (its first sentence says "Project → <text>") of
``docs/user/PROJECT_NAVIGATION.md``.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def project_menu_items() -> list[str]:
    tree = ast.parse((ROOT / "src/ctstudio/gui/project_menu.py").read_text(encoding="utf-8"))
    menu = next(
        f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and f.name == "project_menu"
    )
    texts: list[str] = []
    for call in ast.walk(menu):
        if (
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == "_action"
            and isinstance(text := call.args[1], ast.Constant)
            and isinstance(text.value, str)
        ):
            texts.append(text.value.replace("&", ""))
    return texts


def section_openings() -> list[str]:
    """The first sentence of each ``##`` section of the guide, on one line."""
    guide = (ROOT / "docs/user/PROJECT_NAVIGATION.md").read_text(encoding="utf-8")
    sections = (part.partition("\n")[2] for part in guide.split("\n## ")[1:])
    return [" ".join(body.split()).split(". ")[0] for body in sections]


def test_every_project_menu_item_has_its_own_section() -> None:
    items = project_menu_items()
    assert items == ["Blender collections…", "Course textures…", "Course materials…"]
    openings = section_openings()
    missing = [i for i in items if not any(f"Project → {i}" in s for s in openings)]
    assert missing == [], f"give each its own section in PROJECT_NAVIGATION.md: {missing}"
