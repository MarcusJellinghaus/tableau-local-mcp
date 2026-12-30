"""Tests for the chart of several measures in tableau_create_worksheet."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.tools.worksheets_modify import (
    ModifyWorksheetInput,
    tableau_modify_worksheet,
)
from tableau_local_mcp.workbook_io import _parse_workbook

RunTool = Callable[..., str]

_DS = "[federated.sales]."
_AMOUNT = f'"{_DS}[sum:Amount:qk]"'
_RATIO = f'"{_DS}[usr:Calculation_1:qk]"'
_MEASURE_NAMES = f"{_DS}[:Measure Names]"
_VALUES = f"{_DS}[Multiple Values]"
_REGION = f"{_DS}[none:Region:nk]"
_MONTH = f"{_DS}[tmn:Order Date:qk]"

# BASE_TWB with a continuous number dimension, Discount
_WORKBOOK = BASE_TWB.replace(
    "<column caption='Region' ",
    "<column caption='Discount' datatype='real' name='[Discount]' role='dimension'"
    " type='quantitative' />\n      <column caption='Region' ",
    1,
)


def _create(run_tool: RunTool, path: Path, **fields: object) -> str:
    args: dict[str, object] = {
        "mark_type": "Bar",
        "measure_filter": ["Amount", "Profit Ratio"],
        **fields,
    }
    return run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="Chart",
        **args,
    )


def _root(path: Path) -> etree._Element:
    return _parse_workbook(str(path)).getroot()


def _table(path: Path) -> etree._Element:
    table = _root(path).find("worksheets/worksheet[@name='Chart']/table")
    assert table is not None
    return table


def _shelves(path: Path) -> tuple[str | None, str | None]:
    table = _table(path)
    return table.findtext("rows"), table.findtext("cols")


def _encodings(path: Path) -> list[tuple[str, str | None]]:
    return [
        (e.tag, e.get("column")) for e in _table(path).findall("panes/pane/encodings/*")
    ]


def _members(path: Path) -> list[str | None]:
    view = _table(path).find("view")
    assert view is not None
    return [g.get("member") for g in view.findall("filter/groupfilter/groupfilter")]


def _buckets(path: Path) -> list[str | None]:
    view = _table(path).find("view")
    assert view is not None
    return [b.text for b in view.findall("manual-sort/dictionary/bucket")]


@pytest.mark.parametrize("mark", ["Bar", "Line", "Area"])
def test_chart_notation(
    write_twb: Callable[[str], Path], run_tool: RunTool, mark: str
) -> None:
    path = write_twb(BASE_TWB)

    reply = _create(run_tool, path, mark_type=mark, cols=["Region"])

    assert reply == "Created worksheet 'Chart'."
    table = _table(path)
    panes = table.findall("panes/pane")
    assert len(panes) == 1
    mark_elem = panes[0].find("mark")
    assert mark_elem is not None
    assert mark_elem.get("class") == mark
    assert _encodings(path) == [("color", _MEASURE_NAMES)]
    assert _members(path) == [_AMOUNT, _RATIO]
    assert _buckets(path) == [_AMOUNT, _RATIO]
    assert _shelves(path) == (_VALUES, _REGION)


@pytest.mark.parametrize(
    ("rows", "cols", "shelves"),
    [
        ([], [], (_VALUES, "")),
        ([], ["Region"], (_VALUES, _REGION)),
        (["Region"], [], (_REGION, _VALUES)),
        (
            ["Region"],
            ["yr:Order Date:ok"],
            (f"({_REGION} / {_VALUES})", f"{_DS}[yr:Order Date:ok]"),
        ),
        (["tmn:Order Date:qk"], ["Region"], (_MONTH, f"({_REGION} / {_VALUES})")),
        (
            ["tmn:Order Date:qk"],
            ["none:Discount:qk"],
            (f"({_MONTH} + {_VALUES})", f"{_DS}[none:Discount:qk]"),
        ),
    ],
    ids=[
        "no_fields",
        "only_cols",
        "only_rows",
        "rows_end_in_dimension",
        "continuous_rows_discrete_cols",
        "both_continuous",
    ],
)
def test_shelf_of_measure_values(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    rows: list[str],
    cols: list[str],
    shelves: tuple[str, str],
) -> None:
    path = write_twb(_WORKBOOK)

    _create(run_tool, path, rows=rows, cols=cols)

    assert _shelves(path) == shelves


@pytest.mark.parametrize("shelf", ["rows", "cols"])
@pytest.mark.parametrize("field", ["Amount", "none:Amount:qk", "cnt:Region:qk"])
def test_other_measure_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool, shelf: str, field: str
) -> None:
    path = write_twb(_WORKBOOK)
    before = etree.tostring(_root(path))

    with pytest.raises(ToolFailure) as caught:
        _create(run_tool, path, **{shelf: [field]})

    assert str(caught.value) == (
        f"'{field}' is a measure; put every measure into measure_filter."
    )
    assert etree.tostring(_root(path)) == before


@pytest.mark.parametrize("shelf", ["rows", "cols"])
@pytest.mark.parametrize(
    "field", ["tmn:Order Date:qk", "sum:Amount:ok", "none:Discount:qk"]
)
def test_continuous_dimension_and_discrete_measure_are_allowed(
    write_twb: Callable[[str], Path], run_tool: RunTool, shelf: str, field: str
) -> None:
    path = write_twb(_WORKBOOK)

    assert _create(run_tool, path, **{shelf: [field]}) == "Created worksheet 'Chart'."


def test_text_table_still_takes_a_measure_on_rows(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = _create(run_tool, path, mark_type="Text", rows=["Amount"])

    assert reply == "Created worksheet 'Chart'."
    rows, _ = _shelves(path)
    assert rows == f"{_DS}[sum:Amount:qk]"


def test_given_color_is_replaced_with_measure_names(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = _create(run_tool, path, cols=["Region"], color="Region")

    assert reply == (
        "Created worksheet 'Chart'."
        " measure_filter replaced color 'Region' with Measure Names."
    )
    assert _encodings(path) == [("color", _MEASURE_NAMES)]


def _dependency_columns(path: Path) -> set[str | None]:
    deps = _table(path).findall("view/datasource-dependencies")
    return {e.get("column") for d in deps for e in d.findall("column-instance")} | {
        e.get("name") for d in deps for e in d.findall("column")
    }


@pytest.mark.parametrize(
    ("fields", "kept"),
    [
        ({"color": "Order Date"}, False),
        ({"mark_type": "Text", "label": "Order Date"}, False),
        ({"color": "Order Date", "rows": ["Order Date"]}, True),
    ],
    ids=["chart_color", "table_label", "color_also_on_rows"],
)
def test_replaced_field_gets_no_dependency_unless_used(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    fields: dict[str, object],
    kept: bool,
) -> None:
    path = write_twb(BASE_TWB)

    _create(run_tool, path, cols=["Region"], **fields)

    assert ("[Order Date]" in _dependency_columns(path)) is kept
    assert "[Region]" in _dependency_columns(path)


def test_given_label_is_written(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = _create(run_tool, path, cols=["Region"], label="Region")

    assert reply == "Created worksheet 'Chart'."
    assert _encodings(path) == [("color", _MEASURE_NAMES), ("text", _REGION)]


def test_modify_replaces_the_measures_of_the_chart(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _create(run_tool, path, cols=["Region"])

    run_tool(
        tableau_modify_worksheet,
        ModifyWorksheetInput,
        filepath=str(path),
        worksheet_name="Chart",
        measure_filter=["Profit Ratio", "Amount"],
    )

    assert _members(path) == [_RATIO, _AMOUNT]
    assert _buckets(path) == [_RATIO, _AMOUNT]
    assert _shelves(path) == (_VALUES, _REGION)
    assert _encodings(path) == [("color", _MEASURE_NAMES)]
