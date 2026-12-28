"""Tests of tableau_create_workbook: a new .twbx from a CSV file, written at once."""

import asyncio
import builtins
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from hyper_stand_ins import FailingInserter
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import hyper_engine
from tableau_local_mcp.checks.run import check_file
from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import (
    describe_workbook,
    hyper,
    workbook,
    workbook_create,
)
from tableau_local_mcp.tools.calc_fields import (
    AddCalculatedFieldInput,
    tableau_add_calculated_field,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.workbook_create import (
    CreateWorkbookInput,
    tableau_create_workbook,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _parse_workbook

SALES = (
    b"Order Date,Region,Product,Amount,Price\n"
    b'2025-01-14,North,Chair,1846.50,"1.846,50"\n'
    b'2025-01-15,South,Table,12,"12,00"\n'
)


def _create(run_tool: Callable[..., str], filepath: str, csv_path: str) -> str:
    return run_tool(
        tableau_create_workbook,
        CreateWorkbookInput,
        filepath=filepath,
        csv_path=csv_path,
    )


def _refused(filepath: str, csv_path: str) -> str:
    """Run the tool, expect a refusal and return its message."""
    params = CreateWorkbookInput(filepath=filepath, csv_path=csv_path)
    with pytest.raises(ToolFailure) as info:
        asyncio.run(tableau_create_workbook(params))
    return str(info.value)


def test_end_to_end(tmp_path: Path, run_tool: Callable[..., str]) -> None:
    (tmp_path / "sales.csv").write_bytes(SALES)
    path = tmp_path / "sales.twbx"

    _create(run_tool, "sales.twbx", "sales.csv")

    assert check_file(path) == []
    with zipfile.ZipFile(path) as archive:
        assert archive.namelist() == [
            "sales.twb",
            "Data/sales.csv",
            "Data/Extracts/sales.hyper",
        ]
        assert archive.read("Data/sales.csv") == SALES

    created = run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="Amount by Region",
        rows=["Amount"],
        cols=["Region"],
    )
    assert "Created worksheet" in created, created
    run_tool(
        tableau_add_calculated_field,
        AddCalculatedFieldInput,
        filepath=str(path),
        field_name="Double",
        formula="[Amount] * 2",
    )
    run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="Overview",
        worksheets=[{"worksheet_name": "Amount by Region"}],
    )
    saved = run_tool(
        workbook.tableau_save_workbook,
        workbook.SaveWorkbookInput,
        filepath=str(path),
        create_backup=False,
    )
    assert saved.startswith("Workbook saved"), saved

    assert check_file(path) == []
    overview = run_tool(
        describe_workbook.tableau_describe_workbook,
        describe_workbook.DescribeWorkbookInput,
        filepath=str(path),
    )
    fields = run_tool(
        workbook.tableau_list_fields, DatasourceSelector, filepath=str(path)
    )
    groups = overview.split("\n\n")
    assert groups[1].startswith("Dashboard Overview, "), overview
    assert [line.split(":")[0] for line in groups[2].splitlines()] == [
        "Sheet 1",
        "Amount by Region",
    ], overview
    assert "calculated measures, real (1): Double" in fields, fields


def test_reply_lists_fields_and_names_unrecognised_columns(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    (tmp_path / "sales.csv").write_bytes(SALES)

    reply = _create(run_tool, "sales.twbx", "sales.csv")

    assert reply == (
        "Created 'sales.twbx' from 'sales.csv': datasource 'sales', sheet 'Sheet 1'. "
        "The CSV was copied into the workbook; later changes to it don't reach it. "
        "Kept as text, number or date format not recognised: Price.\n"
        "sales: 5 fields\n"
        "dimensions, date (1): Order Date\n"
        "dimensions, string (3): Region, Product, Price\n"
        "measures, real (1): Amount"
    ), reply


def test_reply_names_no_column_when_all_are_recognised(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    (tmp_path / "sales.csv").write_bytes(b"Region,Amount\nNorth,12\n")

    reply = _create(run_tool, "sales.twbx", "sales.csv")

    assert "Kept as text" not in reply, reply
    assert reply.endswith(
        "don't reach it.\nsales: 2 fields\n"
        "dimensions, string (1): Region\nmeasures, real (1): Amount"
    ), reply


def test_reply_names_at_most_ten_unrecognised_columns(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    names = [f"col{i:02}" for i in range(1, 31)]
    data = ";".join(names) + "\n" + ";".join(["1,5"] * 30) + "\n"
    (tmp_path / "wide.csv").write_bytes(data.encode())

    reply = _create(run_tool, "wide.twbx", "wide.csv")

    first = reply.split("\n", 1)[0]
    assert first.endswith(f"not recognised: {', '.join(names[:10])} and 20 more."), (
        first
    )
    assert "col11" not in first, first


def test_new_file_replaces_a_stale_cached_tree(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    """Unsaved edits cached for a removed file must not hide the new file."""
    (tmp_path / "old.csv").write_bytes(b"Region,Amount\nNorth,12\n")
    (tmp_path / "new.csv").write_bytes(b"City,Size\nBonn,3\n")
    _create(run_tool, "x.twbx", "old.csv")
    run_tool(
        tableau_add_calculated_field,
        AddCalculatedFieldInput,
        filepath="x.twbx",
        field_name="Double",
        formula="[Amount] * 2",
    )
    (tmp_path / "x.twbx").unlink()

    _create(run_tool, "x.twbx", "new.csv")

    ds = _parse_workbook("x.twbx").getroot().find("datasources/datasource")
    assert ds is not None and ds.get("caption") == "new"


def test_semicolons_empty_cells_and_postcodes(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    data = b"Postcode;City;Amount\n01234;Bonn;12\n80331;;\n;Wien;3.5\n"
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "Places 2025.csv").write_bytes(data)
    path = tmp_path / "places.twbx"

    reply = _create(run_tool, "places.twbx", "data/Places 2025.csv")

    assert check_file(path) == []
    assert "datasource 'Places 2025'" in reply, reply
    assert "dimensions, string (2): Postcode, City" in reply, reply
    assert "measures, real (1): Amount" in reply, reply
    assert "Kept as text" not in reply, reply
    with zipfile.ZipFile(path) as archive:
        assert archive.read("Data/Places 2025.csv") == data
        twb = archive.read("places.twb").decode()
    assert "separator=';'" in twb


# Within the first 3 data rows: a cell of only spaces in a number and in a text column,
# and empty cells; then a blank line.
_ROUND_TRIP = (
    "Order Date;Size [cm];Größe €;Note\n"
    "2025-01-14;  ;x;  \n"
    ";12.5;y;North\n"
    "2025-01-16;3;x;\n"
    "\n"
    "2025-01-17;4;z;South\n"
).encode()


def test_extract_round_trip(tmp_path: Path, run_tool: Callable[..., str]) -> None:
    (tmp_path / "data.csv").write_bytes(_ROUND_TRIP)
    path = tmp_path / "data.twbx"

    _create(run_tool, "data.twbx", "data.csv")

    assert check_file(path) == []
    tables = run_tool(
        hyper.tableau_list_hyper_tables, hyper.HyperFileInput, filepath="data.twbx"
    )
    described = run_tool(
        hyper.tableau_describe_hyper_table,
        hyper.HyperTableInput,
        filepath="data.twbx",
    )
    values = run_tool(
        hyper.tableau_describe_hyper_table,
        hyper.HyperTableInput,
        filepath="data.twbx",
        field="Größe €",
    )

    assert tables.startswith('"Extract"."Extract": 4 columns, 4 rows\n'), tables
    lines = described.splitlines()
    assert lines[:5] == [
        '"Extract"."Extract": 4 rows, 4 columns',
        "Order Date: DATE, nullable",
        "Size (cm): DOUBLE, nullable",
        "Größe €: TEXT, nullable",
        "Note: TEXT, nullable",
    ], described
    assert lines[5:9] == [
        "samples (first 3 rows):",
        "Order Date | Size (cm) | Größe € | Note",
        "2025-01-14 | NULL | x |   ",
        "NULL | 12.5 | y | North",
    ], described
    assert lines[9] == "2025-01-16 | 3.0 | x | NULL", described
    assert values == "Größe €: values 1-3 of 3, most rows first\nx\ny\nz", values


def _twb(path: Path) -> etree._Element:
    """Return the root of the workbook inside the package at `path`."""
    with zipfile.ZipFile(path) as archive:
        return etree.fromstring(archive.read(f"{path.stem}.twb"))


@pytest.mark.parametrize(
    ("header", "inner"),
    [
        ("Size [cm]", "Size (cm)"),
        ("line\nbreak", "line_break"),
        ("cr\r\nlf", "cr__lf"),
        ("a\tb", "a_b"),
    ],
    ids=["brackets", "line break", "cr lf", "tab"],
)
def test_inner_names_in_every_place(
    tmp_path: Path, run_tool: Callable[..., str], header: str, inner: str
) -> None:
    """Tableau looks the column up by its inner name; the caption shows the header."""
    data = f'"{header}",Region\n1,North\n'.encode()
    (tmp_path / "data.csv").write_bytes(data)
    path = tmp_path / "data.twbx"

    _create(run_tool, "data.twbx", "data.csv")

    described = run_tool(
        hyper.tableau_describe_hyper_table,
        hyper.HyperTableInput,
        filepath="data.twbx",
    )
    assert described.splitlines()[1] == f"{inner}: DOUBLE, nullable", described
    ds = _twb(path).find("datasources/datasource")
    assert ds is not None
    relations = [r for r in ds.iter("relation") if r.find("columns") is not None]
    assert len(relations) == 2
    for relation in relations:
        first = relation.find("columns/column")
        assert first is not None and first.get("name") == inner
    records = [
        r
        for r in ds.iter("metadata-record")
        if r.get("class") == "column" and r.findtext("ordinal") == "0"
    ]
    assert len(records) == 2
    for record in records:
        assert record.findtext("remote-name") == inner
        assert record.findtext("remote-alias") == inner
        assert record.findtext("local-name") == f"[{inner}]"
    fields = [c for c in ds.findall("column") if c.get("datatype") != "table"]
    assert [dict(c.attrib) for c in fields] == [
        {
            "caption": header,
            "datatype": "real",
            "name": f"[{inner}]",
            "role": "measure",
            "type": "quantitative",
        }
    ]
    with zipfile.ZipFile(path) as archive:
        assert archive.read("Data/data.csv") == data
    assert check_file(path) == []


def test_sheet_refers_to_the_inner_name(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    (tmp_path / "data.csv").write_bytes(b"Size [cm],Region\n1,North\n")
    path = tmp_path / "data.twbx"
    _create(run_tool, "data.twbx", "data.csv")

    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="Size by Region",
        rows=["Size [cm]"],
        cols=["Region"],
    )
    saved = run_tool(
        workbook.tableau_save_workbook,
        workbook.SaveWorkbookInput,
        filepath=str(path),
        create_backup=False,
    )
    assert saved.startswith("Workbook saved"), saved

    rows = _twb(path).findtext(
        "worksheets/worksheet[@name='Size by Region']/table/rows"
    )
    assert rows is not None
    assert "[sum:Size (cm):qk]" in rows, rows
    assert "Size [cm]" not in rows, rows


def test_header_only_csv_gives_an_empty_extract(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    (tmp_path / "empty.csv").write_bytes(b"Region,Amount\n")
    path = tmp_path / "empty.twbx"

    _create(run_tool, "empty.twbx", "empty.csv")

    assert check_file(path) == []
    tables = run_tool(
        hyper.tableau_list_hyper_tables, hyper.HyperFileInput, filepath="empty.twbx"
    )
    assert tables.startswith('"Extract"."Extract": 2 columns, 0 rows\n'), tables


def test_failed_extract_build_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "sales.csv").write_bytes(SALES)
    monkeypatch.setattr(hyper_engine, "Inserter", FailingInserter)

    message = _refused("new.twbx", "sales.csv")

    assert message == "Could not build the extract for 'new.twbx'; nothing was written."
    assert hyper_engine._server_temp_dir() not in message
    assert not (tmp_path / "new.twbx").exists()


def test_existing_target_is_left_unchanged(tmp_path: Path) -> None:
    (tmp_path / "sales.csv").write_bytes(SALES)
    target = tmp_path / "sales.twbx"
    target.write_bytes(b"old content")

    message = _refused("sales.twbx", "sales.csv")

    assert message == (
        "'sales.twbx' exists already: nothing was written. Choose a new name."
    )
    assert target.read_bytes() == b"old content"


@pytest.mark.parametrize(
    ("csv_name", "data", "expected"),
    [
        ("missing.csv", None, "File not found: missing.csv"),
        ("latin.csv", "Größe,b\n1,2\n".encode("latin-1"), "'latin.csv' is not UTF-8"),
        ("empty.csv", b"Region,,Amount\nNorth,x,1\n", "an empty column name"),
        ("dupes.csv", b"Amount,amount\n1,2\n", "duplicate column names"),
        ("sales.txt", SALES, "'sales.txt' is not a data file: a .csv file is needed"),
    ],
    ids=["missing", "latin-1", "empty name", "duplicate names", "not csv"],
)
def test_bad_csv_is_refused(
    tmp_path: Path, csv_name: str, data: bytes | None, expected: str
) -> None:
    if data is not None:
        (tmp_path / csv_name).write_bytes(data)

    message = _refused("new.twbx", csv_name)

    assert expected in message, message
    assert not (tmp_path / "new.twbx").exists()


def test_paths_outside_the_project_folder_are_refused(
    tmp_path: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    outside = tmp_path_factory.mktemp("outside")
    (outside / "sales.csv").write_bytes(SALES)
    (tmp_path / "sales.csv").write_bytes(SALES)

    csv_message = _refused("new.twbx", str(outside / "sales.csv"))
    target_message = _refused(str(outside / "new.twbx"), "sales.csv")

    assert "refused" in csv_message, csv_message
    assert "refused" in target_message, target_message
    assert not (tmp_path / "new.twbx").exists()
    assert not (outside / "new.twbx").exists()


def test_twb_target_is_refused(tmp_path: Path) -> None:
    (tmp_path / "sales.csv").write_bytes(SALES)

    message = _refused("new.twb", "sales.csv")

    assert message == "'new.twb' is not a workbook: a .twbx file is needed"
    assert not (tmp_path / "new.twb").exists()


class _FailingFile:
    """A real, open file whose write fails, as on a full disk."""

    def __init__(self, real: Any) -> None:
        self._real = real

    def __enter__(self) -> "_FailingFile":
        return self

    def __exit__(self, *exc: object) -> None:
        self._real.close()

    def write(self, data: bytes) -> int:
        raise OSError(28, "No space left on device")


def test_write_error_leaves_no_partial_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "sales.csv").write_bytes(SALES)

    def failing_open(path: str, mode: str) -> _FailingFile:
        return _FailingFile(builtins.open(path, mode))

    monkeypatch.setattr(workbook_create, "open", failing_open, raising=False)

    message = _refused("new.twbx", "sales.csv")

    assert message == "Could not write 'new.twbx': No space left on device"
    assert not (tmp_path / "new.twbx").exists()
