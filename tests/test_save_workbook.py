"""Tests of tableau_save_workbook: the saved file holds the workbook's own data in its format."""

import asyncio
import shutil
import tempfile
import zipfile
from pathlib import Path

import pytest
from conftest import MINIMAL_TWB
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools import calc_fields, workbook
from tableau_local_mcp.workbook_io import _check_path


def _add_double(path: Path) -> str:
    result: str = asyncio.run(
        calc_fields.tableau_add_calculated_field(
            calc_fields.AddCalculatedFieldInput(
                filepath=str(path), field_name="Double", formula="[Amount] * 2"
            )
        )
    )
    return result


def _save(path: Path, output: Path | None = None, backup: bool = True) -> str:
    result: str = asyncio.run(
        workbook.tableau_save_workbook(
            workbook.SaveWorkbookInput(
                filepath=str(path),
                output_path=str(output) if output is not None else None,
                create_backup=backup,
            )
        )
    )
    return result


def _formulas(xml: bytes) -> list[str | None]:
    root = etree.fromstring(xml)
    return [calc.get("formula") for calc in root.iter("calculation")]


def _extension_error(ext: str) -> str:
    return (
        f"Error: output_path must end in '{ext}', like the workbook. "
        "Nothing was written."
    )


@pytest.mark.parametrize(
    ("fixture", "output_name", "ext"),
    [
        ("twb_path", "out.twbx", ".twb"),
        ("twbx_path", "out.twb", ".twbx"),
        ("twbx_path", "out", ".twbx"),
    ],
)
def test_save_refuses_other_extension(
    request: pytest.FixtureRequest,
    tmp_path: Path,
    fixture: str,
    output_name: str,
    ext: str,
) -> None:
    source: Path = request.getfixturevalue(fixture)
    _add_double(source)
    output = tmp_path / output_name

    assert _save(source, output) == _extension_error(ext)
    assert not output.exists()
    assert not list(tmp_path.glob("*.bak"))
    assert _check_path(str(source)) in state.context.workbooks


def test_save_refuses_other_extension_keeps_existing_output(
    tmp_path: Path, twb_path: Path
) -> None:
    output = tmp_path / "out.twbx"
    output.write_bytes(b"old")
    _add_double(twb_path)

    assert _save(twb_path, output) == _extension_error(".twb")
    assert output.read_bytes() == b"old"
    assert not list(tmp_path.glob("*.bak"))


def test_twbx_saved_to_upper_case_extension_is_a_zip(
    tmp_path: Path, twbx_path: Path
) -> None:
    _add_double(twbx_path)
    output = tmp_path / "OUT.TWBX"

    assert _save(twbx_path, output).startswith("Workbook saved")
    assert zipfile.is_zipfile(output)
    with zipfile.ZipFile(output) as archive:
        assert _formulas(archive.read("sales.twb")) == ["[Amount] * 2"]


def _other_twbx_bytes(tmp_path: Path) -> bytes:
    """Bytes of another workbook's .twbx, with its own .twb name and logo."""
    path = tmp_path / "build" / "other.twbx"
    path.parent.mkdir()
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("other.twb", MINIMAL_TWB)
        archive.writestr("Image/logo.txt", "other logo")
    data = path.read_bytes()
    path.unlink()
    path.parent.rmdir()
    return data


@pytest.mark.parametrize("existing", ["other_twbx", "not_a_zip"])
def test_twbx_save_over_other_file_keeps_own_entries(
    tmp_path: Path, twbx_path: Path, existing: str
) -> None:
    old = _other_twbx_bytes(tmp_path) if existing == "other_twbx" else b"not a zip"
    output = tmp_path / "other.twbx"
    output.write_bytes(old)
    _add_double(twbx_path)

    assert _save(twbx_path, output).startswith("Workbook saved")
    with zipfile.ZipFile(output) as archive:
        assert archive.namelist() == ["sales.twb", "Image/logo.txt"]
        assert archive.read("Image/logo.txt") == b"keep me"
        assert _formulas(archive.read("sales.twb")) == ["[Amount] * 2"]
    backups = list(tmp_path.glob("*.bak"))
    assert len(backups) == 1
    assert backups[0].read_bytes() == old


def test_twbx_save_keeps_every_twb_entry(tmp_path: Path) -> None:
    path = tmp_path / "multi.twbx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("a.twb", MINIMAL_TWB)
        archive.writestr("b.twb", MINIMAL_TWB)
    _add_double(path)

    assert _save(path).startswith("Workbook saved")
    with zipfile.ZipFile(path) as archive:
        assert archive.namelist() == ["a.twb", "b.twb"]
        assert _formulas(archive.read("a.twb")) == ["[Amount] * 2"]
        assert archive.read("b.twb") == MINIMAL_TWB.encode()


def test_failed_twbx_save_leaves_no_files(
    tmp_path: Path, twbx_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _add_double(twbx_path)
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))

    assert _save(twbx_path, tmp_path / "missing" / "out.twbx").startswith("Error")
    assert list(temp.iterdir()) == []
    assert sorted(p.name for p in tmp_path.iterdir()) == ["sales.twbx", "temp"]


def test_failed_twbx_build_makes_no_backup(
    tmp_path: Path, twbx_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "out.twbx"
    output.write_bytes(b"old")
    _add_double(twbx_path)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "no_such_dir"))

    assert _save(twbx_path, output).startswith("Error")
    assert not list(tmp_path.glob("*.bak"))
    assert output.read_bytes() == b"old"


def test_twbx_save_without_backup_keeps_users_tmp_save_file(
    tmp_path: Path, twbx_path: Path
) -> None:
    own_file = tmp_path / "sales.twbx.tmp_save"
    own_file.write_bytes(b"mine")
    _add_double(twbx_path)

    assert _save(twbx_path, backup=False).startswith("Workbook saved")
    assert own_file.read_bytes() == b"mine"


def test_failed_twbx_move_keeps_backup(
    tmp_path: Path, twbx_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "out.twbx"
    output.write_bytes(b"old")
    _add_double(twbx_path)
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))

    def _raise(*_args: object, **_kwargs: object) -> None:
        raise OSError("move failed")

    monkeypatch.setattr(shutil, "move", _raise)

    assert _save(twbx_path, output).startswith("Error")
    backups = list(tmp_path.glob("*.bak"))
    assert len(backups) == 1
    assert backups[0].read_bytes() == b"old"
    assert list(temp.iterdir()) == []
