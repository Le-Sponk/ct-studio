"""P7-T06b1 with the real ABMatt 1.3.2: a project's command file on an rszst course model.

The fixture DAE is imported by the real rszst, then ``run_command_file`` runs files as a
user would write them: Notepad's byte-order mark and CRLF line ends, a comment; a line that
matches no material and an unknown command fail with ABMatt's own sentence and change
nothing; a file that changes nothing writes nothing.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from ctstudio.core.formats.brres import read_model
from ctstudio.core.tools.abmatt import runner
from ctstudio.core.tools.abmatt_commands import CommandFileError, run_command_file
from ctstudio.core.tools.riistudio import import_brres

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_paths as tp  # type: ignore[reportMissingImports] - scripts path inserted above

FIXTURES = ROOT / "tests" / "fixtures" / "generated"
pytestmark = [
    pytest.mark.integration,
    pytest.mark.timeout(180),
    pytest.mark.skipif(
        not (tp.ABMATT.is_file() and tp.WIMGT.is_file() and tp.RSZST.is_file())
        or not (FIXTURES / "course.dae").is_file(),
        reason="Requires ABMatt 1.3.2, wimgt, rszst and generated fixtures",
    ),
]


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> bytes:
    folder = tmp_path_factory.mktemp("Pistë é")
    for name in ("course.dae", "road.png", "grass.png", "water.png", "fence.png"):
        shutil.copyfile(FIXTURES / name, folder / name)
    model = folder / "course_model.brres"
    import_brres(folder / "course.dae", model, model_name="course", executable=tp.RSZST)
    return model.read_bytes()


def xlu(path: Path) -> dict[str, bool]:
    work = path.parent
    table = runner(tp.ABMATT, tp.WIMGT, 120, None).info(work, path, path.name)
    return {row.material: row.xlu for row in table}


def fresh(tmp_path: Path, data: bytes) -> Path:
    path = tmp_path / "Pistë é" / "course_model.brres"
    path.parent.mkdir()
    path.write_bytes(data)
    return path


def test_real_command_file_with_notepad_bom_and_crlf(tmp_path: Path, built: bytes) -> None:
    path = fresh(tmp_path, built)
    text = "\ufeff# make the water see-through\r\n\r\nset material xlu:true for water\r\n"
    assert run_command_file(path, text, "c.abmatt", executable=tp.ABMATT, wimgt=tp.WIMGT)
    assert xlu(path) == {"fence": False, "grass": False, "road": False, "water": True}
    assert {m.name for m in read_model(path).models[0].materials} == {
        "fence",
        "grass",
        "road",
        "water",
    }, "CT Studio's reader still reads it"


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (
            "set material xlu:true for water\nset material xlu:true for lava\n",
            "No items found in selection! (set material xlu:true for lava)",
        ),
        ("frobnicate water\n", "Failed to parse: 'frobnicate water' Unknown command 'frobnicate'"),
    ],
)
def test_real_failing_command_file_changes_nothing(
    tmp_path: Path, built: bytes, text: str, reason: str
) -> None:
    path = fresh(tmp_path, built)
    with pytest.raises(CommandFileError) as failed:
        run_command_file(path, text, "c.abmatt", executable=tp.ABMATT, wimgt=tp.WIMGT)
    assert (
        failed.value.user_message == f"Your ABMatt command file c.abmatt could not be run: {reason}"
    )
    assert path.read_bytes() == built


def test_real_save_line_is_refused_and_nothing_written(tmp_path: Path, built: bytes) -> None:
    path = fresh(tmp_path, built)
    elsewhere = tmp_path / "elsewhere.brres"
    text = f"set material xlu:true for water\nsave as {elsewhere.as_posix()}\n"
    with pytest.raises(CommandFileError) as failed:
        run_command_file(path, text, "c.abmatt", executable=tp.ABMATT, wimgt=tp.WIMGT)
    assert "line 2 (save as " in failed.value.user_message
    assert path.read_bytes() == built
    assert not elsewhere.exists()


def test_real_command_file_that_changes_nothing(tmp_path: Path, built: bytes) -> None:
    path = fresh(tmp_path, built)
    text = "set material xlu:false for road\n"
    assert not run_command_file(path, text, "c.abmatt", executable=tp.ABMATT, wimgt=tp.WIMGT)
    assert path.read_bytes() == built
