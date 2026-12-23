"""Which project hook scripts the user allowed (P7-T06c1): ``hook_trust.json`` in the user
config folder, never in a project, so a project cannot allow its own scripts.

Each project folder maps each hook (``post_stage``, ``post_build``) to the fingerprint of the
script allowed for it (``hooks.HookScript.fingerprint``: its kind, full path and contents),
so a changed or different script is asked about again. A damaged or unknown file counts as
nothing allowed (the user is asked again); allowing writes it again, keeping a backup.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from ctstudio.core import platform as ct_platform
from ctstudio.core.errors import ProjectError
from ctstudio.core.fsutil import replace_with_backup

FILE_NAME = "hook_trust.json"
FORMAT = 1


@dataclass
class HookTrust:
    path: Path
    projects: dict[str, dict[str, str]]

    @classmethod
    def load(cls, path: Path | None = None) -> HookTrust:
        target = path if path is not None else ct_platform.user_directories().config / FILE_NAME
        try:
            data: object = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls(target, {})
        return cls(target, _projects(data))

    def allows(self, root: Path, kind: str, fingerprint: str) -> bool:
        return self.projects.get(_key(root), {}).get(kind) == fingerprint

    def allow(self, root: Path, fingerprints: Mapping[str, str]) -> None:
        """Allow these scripts (kind: fingerprint) for ``root``, and save."""
        self.projects.setdefault(_key(root), {}).update(fingerprints)
        text = json.dumps({"format": FORMAT, "projects": self.projects}, indent=2, sort_keys=True)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:  # P7-GATE review: a file in the way, no permission
            raise ProjectError(
                f"Could not make the folder for {self.path.name}, so the scripts were not allowed.",
                hint=f"Check that {self.path.parent} can be a folder you may write to.",
                details=f"path={self.path.parent}; error={exc}",
            ) from exc
        replace_with_backup(self.path, (text + "\n").encode("utf-8"))


def _projects(data: object) -> dict[str, dict[str, str]]:
    if not isinstance(data, dict):
        return {}
    table = cast(dict[str, object], data)
    projects = table.get("projects")
    if table.get("format") != FORMAT or not isinstance(projects, dict):
        return {}
    found: dict[str, dict[str, str]] = {}
    for key, value in cast(dict[str, object], projects).items():
        if isinstance(value, dict):
            items = cast(dict[str, object], value).items()
            found[key] = {kind: print_ for kind, print_ in items if isinstance(print_, str)}
    return found


def _key(root: Path) -> str:
    """The same folder however it was written (case on Windows, ``..``)."""
    return os.path.normcase(str(Path(root).resolve()))
