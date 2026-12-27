"""`_check_path` refuses a wrong file type, read from the resolved path in any letter case."""

import asyncio
import sys
import zipfile
from pathlib import Path

import pytest
from conftest import MINIMAL_TWB
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.hyper_engine import _HYPER_TYPES
from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools.workbook import tableau_list_fields
from tableau_local_mcp.workbook_io import _check_path

NOT_A_WORKBOOK = "'{}' is not a workbook: a .twb or .twbx file is needed"


@pytest.mark.parametrize("name", ["demo", "sub"])
def test_no_workbook_type_is_refused(tmp_path: Path, name: str) -> None:
    """A name without an extension and a folder are no workbooks."""
    (tmp_path / "sub").mkdir()

    with pytest.raises(ToolFailure) as info:
        _check_path(name)

    assert str(info.value) == NOT_A_WORKBOOK.format(name)


def test_workbook_is_not_an_extract() -> None:
    with pytest.raises(ToolFailure) as info:
        _check_path("demo.twb", _HYPER_TYPES)

    assert str(info.value) == (
        "'demo.twb' is not an extract: a .hyper or .twbx file is needed"
    )


@pytest.mark.parametrize(
    ("name", "types"),
    [
        ("UPPER.TWB", (".twb", ".twbx")),
        ("UPPER.TWBX", (".twb", ".twbx")),
        ("CREDIT.HYPER", _HYPER_TYPES),
        ("UPPER.TWBX", _HYPER_TYPES),
    ],
)
def test_type_in_any_letter_case_is_accepted(name: str, types: tuple[str, ...]) -> None:
    _check_path(name, types)


NOT_A_DATA_FILE = "'{}' is not a data file: a .csv file is needed"


@pytest.mark.parametrize("name", ["notes.txt", "a.csv.bak"])
def test_wrong_type_is_not_a_data_file(name: str) -> None:
    """For a CSV path a `.bak` gets the type message too, not the backup message."""
    with pytest.raises(ToolFailure) as info:
        _check_path(name, (".csv",))

    assert str(info.value) == NOT_A_DATA_FILE.format(name)
    assert "backup" not in str(info.value)


def test_csv_in_any_letter_case_is_accepted(tmp_path: Path) -> None:
    """A missing file is fine: whether it exists is left to the caller."""
    resolved = _check_path("A.CSV", (".csv",))

    assert Path(resolved).name == "A.CSV"
    assert Path(resolved).parent == tmp_path.resolve()


def test_csv_is_not_a_twbx_workbook() -> None:
    with pytest.raises(ToolFailure) as info:
        _check_path("x.csv", (".twbx",))

    assert str(info.value) == "'x.csv' is not a workbook: a .twbx file is needed"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows drops a trailing dot")
def test_type_is_read_from_the_resolved_path(tmp_path: Path) -> None:
    """Windows resolves `ok.TWB.` to `ok.TWB`; the refusal names the spelling the caller gave."""
    (tmp_path / "ok.TWB").write_text("<workbook />", encoding="utf-8")
    (tmp_path / "ok.csv").write_text("a,b", encoding="utf-8")

    _check_path("ok.TWB.")
    with pytest.raises(ToolFailure) as info:
        _check_path("ok.CSV.")

    assert str(info.value) == NOT_A_WORKBOOK.format("ok.CSV.")


def test_twb_entry_in_any_letter_case_is_read(tmp_path: Path) -> None:
    """A .twbx whose workbook entry is `DEMO.TWB` is read like one with `demo.twb`."""
    path = tmp_path / "demo.twbx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("DEMO.TWB", MINIMAL_TWB)

    reply = asyncio.run(tableau_list_fields(DatasourceSelector(filepath=str(path))))

    assert "Amount" in reply
