"""A Blender stand-in for the ``blender_export`` step tests (replaces ``run_script``).

It does what ``run_job.py`` does with a job: writes each export's file (bytes the test
chooses), the preview when asked and a manifest listing the image files it was told about.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from ctstudio.core.bridge.files import MANIFEST_NAME
from ctstudio.core.bridge.job import ExportRequest, Job, read_job
from ctstudio.core.bridge.result import ExportManifest, ExportResult, write_manifest
from ctstudio.core.project.manifest import Manifest, ProjectInfo
from ctstudio.core.tools.discovery import ToolLocation
from ctstudio.core.tools.process import RunResult

VERSIONS = {"blender": "5.2.2", "wkclt": "2.42a", "abmatt": "1.3.2"}


def tools(tmp_path: Path) -> dict[str, ToolLocation]:
    def where(folder: str, name: str) -> ToolLocation:
        return ToolLocation(tmp_path / "apps" / folder / name, None, "setting", "direct")

    return {
        "blender": where("blender", "blender.exe"),
        "wkclt": where("wiimm", "wkclt.exe"),
        "abmatt": where("abmatt", "abmatt.exe"),
        "wszst": where("wiimm", "wszst.exe"),
    }


def project(root: Path, blend: str | None = "course.blend") -> Manifest:
    """The default manifest (course, collision and skybox from Blender) with ``blend``."""
    if blend is not None and not Path(blend).is_absolute():
        (root / blend).parent.mkdir(parents=True, exist_ok=True)
        (root / blend).write_bytes(b"BLENDER-v1")
    return Manifest(project=ProjectInfo(name="T", blend=blend))


def changed(
    manifest: Manifest, collections: dict[str, str] | None = None, **parts: Mapping[str, object]
) -> Manifest:
    """``manifest`` with some ``[blender.collections]`` names and part tables changed."""
    components = manifest.components
    for part, fields in parts.items():
        components = replace(components, **{part: replace(getattr(components, part), **fields)})
    names = replace(manifest.blender.collections, **(collections or {}))
    blender = replace(manifest.blender, collections=names)
    return replace(manifest, components=components, blender=blender)


def addon(tmp_path: Path) -> Path:
    folder = tmp_path / "addon"
    folder.mkdir(exist_ok=True)
    (folder / "__init__.py").write_text("bl_info = {}\n", encoding="utf-8")
    return folder


def _calls() -> list[dict[str, object]]:
    return []


@dataclass
class ExportingBlender:
    """``textures``: per export file, the image files it copies beside itself (as the add-on's
    Collada export does), listed with their digests in the manifest."""

    contents: dict[str, bytes] = field(default_factory=lambda: {})
    images: tuple[str, ...] = ()
    textures: dict[str, tuple[Path, ...]] = field(default_factory=lambda: {})
    error: BaseException | None = None
    calls: list[dict[str, object]] = field(default_factory=_calls)

    def __call__(
        self, blend: Path | None, script: Path, args: Sequence[str] = (), **kwargs: object
    ) -> RunResult:
        job = read_job(Path(args[0]))
        self.calls.append({"blend": blend, "job": job, **kwargs})
        if self.error is not None:
            raise self.error
        results = tuple(self._export(job, export) for export in job.exports)
        if job.preview:
            (job.out_dir / "preview_mesh.npz").write_bytes(b"preview")
        made = ExportManifest("5.2.2", "1.12.0", job.addon_commit, results, 0.5, images=self.images)
        made = replace(made, preview="preview_mesh.npz" if job.preview else None)
        write_manifest(job.out_dir / MANIFEST_NAME, made)
        return RunResult(0, 0.1, "", "", None)

    def _export(self, job: Job, export: ExportRequest) -> ExportResult:
        (job.out_dir / export.file).write_bytes(self.contents.get(export.file, b"export"))
        digests: dict[str, str] = {}
        for source in self.textures.get(export.file, ()):
            data = source.read_bytes()
            (job.out_dir / source.name).write_bytes(data)
            digests[source.name] = hashlib.sha256(data).hexdigest()
        objects = 1 if export.kind == "kcl" else 4
        return ExportResult(
            export.kind,
            export.file,
            objects,
            2,
            0.1,
            textures=tuple(digests),
            texture_sha256=digests,
        )

    def job(self) -> Job:
        last = self.calls[-1]["job"]
        assert isinstance(last, Job)
        return last
