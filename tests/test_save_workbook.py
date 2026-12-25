"""Tests of tableau_save_workbook: the saved file holds the workbook's own data in its format."""

import asyncio
import zipfile
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools import calc_fields, workbook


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
    assert str(source) in state._workbook_cache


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
