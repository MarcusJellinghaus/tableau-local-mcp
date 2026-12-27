"""tableau_save_workbook removes Tableau's fingerprint whenever it writes, and only then."""

import asyncio
import os
import shutil
from pathlib import Path

import pytest
from check_samples import FINGERPRINT_ID, SAMPLE, Damage, fingerprint
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.fingerprints import fingerprint_names
from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import calc_fields, workbook
from tableau_local_mcp.workbook_io import _check_path, _parse_file, find_fingerprints

_NOTE = "Tableau's fingerprint was removed."


def _add_field(path: Path) -> None:
    asyncio.run(
        calc_fields.tableau_add_calculated_field(
            calc_fields.AddCalculatedFieldInput(
                filepath=str(path), field_name="Double Amount", formula="[Amount] * 2"
            )
        )
    )


def _save(path: Path) -> str:
    result: str = asyncio.run(
        workbook.tableau_save_workbook(
            workbook.SaveWorkbookInput(filepath=str(path), create_backup=False)
        )
    )
    return result


def _formulas(root: etree._Element) -> list[str | None]:
    return [calc.get("formula") for calc in root.iter("calculation")]


def test_save_with_edits_strips_fingerprint(damage: Damage) -> None:
    path = damage(*fingerprint())
    _add_field(path)

    reply = _save(path)

    assert reply.startswith("Workbook saved")
    assert _NOTE in reply
    assert FINGERPRINT_ID not in reply
    assert find_fingerprints(path) == []
    assert "[Amount] * 2" in _formulas(_parse_file(path).getroot())


def test_save_without_edits_writes_nothing(damage: Damage) -> None:
    path = damage(*fingerprint())
    before = path.read_bytes()
    mtime_ns = path.stat().st_mtime_ns
    asyncio.run(workbook.tableau_list_fields(DatasourceSelector(filepath=str(path))))

    reply = _save(path)

    assert reply.startswith("No changes")
    assert path.read_bytes() == before
    assert path.stat().st_mtime_ns == mtime_ns
    assert len(find_fingerprints(path)) == 9


def test_failed_save_keeps_fingerprint_in_memory(
    damage: Damage, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = damage(*fingerprint())
    _add_field(path)

    def _fail(*_args: object) -> None:
        raise OSError("replace refused")

    # The save is the only caller of os.replace while it runs.
    monkeypatch.setattr(os, "replace", _fail)
    with pytest.raises(ToolFailure):
        _save(path)
    monkeypatch.undo()

    root = state.context.workbooks[_check_path(str(path))].getroot()
    assert len(fingerprint_names(root)) == 9
    assert "[Amount] * 2" in _formulas(root)
    assert len(find_fingerprints(path)) == 9


def test_save_of_clean_workbook_has_no_note(tmp_path: Path) -> None:
    path = tmp_path / "clean.twbx"
    shutil.copyfile(SAMPLE, path)
    _add_field(path)

    reply = _save(path)

    assert reply.startswith("Workbook saved")
    assert "fingerprint" not in reply
