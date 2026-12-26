"""Tests on the sample workbook Tableau saved: a save changes only what was edited."""

import asyncio
import difflib
import shutil
import zipfile
from pathlib import Path

import pytest

from tableau_local_mcp.tools import calc_fields, workbook
from tableau_local_mcp.twb_writer import workbook_bytes
from tableau_local_mcp.workbook_io import _parse_workbook

SAMPLE = Path(__file__).parent / "sample_workbooks" / "basic" / "demo.twbx"
TWB_ENTRY = "demo.twb"


@pytest.fixture
def sample_copy(tmp_path: Path) -> Path:
    """A copy of the sample .twbx in the project folder."""
    path = tmp_path / "demo.twbx"
    shutil.copyfile(SAMPLE, path)
    return path


def _twb_bytes(path: Path) -> bytes:
    with zipfile.ZipFile(path) as archive:
        return archive.read(TWB_ENTRY)


def _add_field(path: Path) -> None:
    reply = asyncio.run(
        calc_fields.tableau_add_calculated_field(
            calc_fields.AddCalculatedFieldInput(
                filepath=str(path), field_name="Double Amount", formula="[Amount] * 2"
            )
        )
    )
    assert reply.startswith("Successfully added"), reply


def _remove_field(path: Path) -> None:
    reply = asyncio.run(
        calc_fields.tableau_remove_calculated_field(
            calc_fields.RemoveCalculatedFieldInput(
                filepath=str(path), field_name="Double Amount"
            )
        )
    )
    assert reply.startswith("Removed"), reply


def _save(path: Path) -> None:
    reply = asyncio.run(
        workbook.tableau_save_workbook(
            workbook.SaveWorkbookInput(filepath=str(path), create_backup=False)
        )
    )
    assert reply.startswith("Workbook saved"), reply


def test_sample_round_trip_is_byte_identical(sample_copy: Path) -> None:
    source = _twb_bytes(sample_copy)

    assert workbook_bytes(_parse_workbook(str(sample_copy)), source) == source


def test_adding_a_calculated_field_only_adds_lines(sample_copy: Path) -> None:
    before = _twb_bytes(sample_copy).decode("utf-8").splitlines(keepends=True)

    _add_field(sample_copy)
    _save(sample_copy)

    after = _twb_bytes(sample_copy).decode("utf-8").splitlines(keepends=True)
    diff = list(difflib.ndiff(before, after))
    assert not [line for line in diff if line.startswith("- ")]
    assert [line for line in diff if line.startswith("+ ")]


def test_add_then_remove_is_identical(sample_copy: Path) -> None:
    original = _twb_bytes(sample_copy)

    _add_field(sample_copy)
    _save(sample_copy)
    _remove_field(sample_copy)
    _save(sample_copy)

    assert _twb_bytes(sample_copy) == original
