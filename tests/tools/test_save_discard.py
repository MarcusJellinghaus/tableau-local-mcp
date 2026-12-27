"""Tests of discard_edits on tableau_save_workbook: the edits go, the file stays as it is."""

import asyncio
import os
from pathlib import Path

import pytest

from tableau_local_mcp import state
from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import calc_fields, workbook
from tableau_local_mcp.workbook_io import _check_path

DISCARDED = "Discarded all edits since the last save."
NO_EDITS = "No unsaved edits."


def _add_tax(path: Path) -> None:
    reply = asyncio.run(
        calc_fields.tableau_add_calculated_field(
            calc_fields.AddCalculatedFieldInput(
                filepath=str(path), field_name="Tax", formula="[Amount] * 0.19"
            )
        )
    )
    assert "Tax" in reply


def _discard(path: Path, **fields: object) -> str:
    params = workbook.SaveWorkbookInput.model_validate(
        {"filepath": str(path), "discard_edits": True, **fields}
    )
    result: str = asyncio.run(workbook.tableau_save_workbook(params))
    return result


def _list_fields(path: Path) -> str:
    result: str = asyncio.run(
        workbook.tableau_list_fields(DatasourceSelector(filepath=str(path)))
    )
    return result


def _backups(folder: Path) -> list[Path]:
    return list(folder.glob("*.bak"))


@pytest.fixture(params=["twb_path", "twbx_path"])
def workbook_path(request: pytest.FixtureRequest) -> Path:
    """The minimal workbook, once as .twb and once as .twbx."""
    path: Path = request.getfixturevalue(request.param)
    return path


def test_discard_drops_the_edits_and_leaves_the_file(workbook_path: Path) -> None:
    before = workbook_path.read_bytes()
    mtime = os.stat(workbook_path).st_mtime_ns
    _add_tax(workbook_path)
    assert "Tax" in _list_fields(workbook_path)

    assert _discard(workbook_path) == DISCARDED

    assert workbook_path.read_bytes() == before
    assert os.stat(workbook_path).st_mtime_ns == mtime
    assert _backups(workbook_path.parent) == []
    assert _check_path(str(workbook_path)) not in state.context.workbooks
    assert "Tax" not in _list_fields(workbook_path)


def test_discard_ignores_create_backup(twb_path: Path) -> None:
    _add_tax(twb_path)
    assert _discard(twb_path, create_backup=True) == DISCARDED
    assert _backups(twb_path.parent) == []


def test_discard_without_cache_has_no_edits(twb_path: Path) -> None:
    assert _discard(twb_path) == NO_EDITS


def test_discard_of_an_unedited_read_has_no_edits(twb_path: Path) -> None:
    _list_fields(twb_path)
    assert _discard(twb_path) == NO_EDITS
    assert _check_path(str(twb_path)) not in state.context.workbooks


def test_discard_after_the_file_was_rewritten(twb_path: Path) -> None:
    _add_tax(twb_path)
    rewritten = twb_path.read_text(encoding="utf-8").replace("Region", "Area")
    twb_path.write_text(rewritten, encoding="utf-8")
    os.utime(twb_path, ns=(1, 1))

    assert _discard(twb_path) == DISCARDED
    assert twb_path.read_text(encoding="utf-8") == rewritten
    fields = _list_fields(twb_path)
    assert "Area" in fields
    assert "Tax" not in fields


def test_discard_after_the_file_was_removed(twb_path: Path) -> None:
    _add_tax(twb_path)
    twb_path.unlink()

    assert _discard(twb_path) == DISCARDED
    assert not twb_path.exists()
    assert _check_path(str(twb_path)) not in state.context.workbooks


def test_discard_is_off_by_default(twb_path: Path) -> None:
    assert workbook.SaveWorkbookInput(filepath=str(twb_path)).discard_edits is False
    _add_tax(twb_path)
    reply = asyncio.run(
        workbook.tableau_save_workbook(
            workbook.SaveWorkbookInput(filepath=str(twb_path))
        )
    )
    assert reply.startswith("Workbook saved.")
    assert "Tax" in twb_path.read_text(encoding="utf-8")
