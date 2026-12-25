"""Axis ranges and formats in <table><style>, and field formats on the right column; errors change nothing."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.formatting import (
    FormatFieldInput,
    SetAxisInput,
    tableau_format_field,
    tableau_set_axis,
)
from tableau_local_mcp.workbook_io import _check_path

AMOUNT = "[federated.sales].[sum:Amount:qk]"


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 with Amount on Rows and Region on Columns."""
    return sheet_workbook(["Amount"], ["Region"])


def _set_axis(path: Path, **kwargs: Any) -> str:
    params = SetAxisInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1", **kwargs}
    )
    reply: str = asyncio.run(tableau_set_axis(params))
    return reply


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _dump(path: Path) -> bytes:
    return etree.tostring(_root(path))


def _axis_rule(path: Path) -> etree._Element:
    rule = _root(path).find(
        ".//worksheet[@name='Sheet 1']/table/style/style-rule[@element='axis']"
    )
    assert rule is not None
    return rule


def _encodings(path: Path) -> list[etree._Element]:
    return _axis_rule(path).findall("encoding")


def test_min_and_max_write_a_valid_space_encoding(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    reply = _set_axis(
        workbook, field_name="Amount", fixed_range_min=0, fixed_range_max=100
    )
    assert schema_errors(workbook) == []
    [encoding] = _encodings(workbook)
    assert dict(encoding.items()) == {
        "attr": "space",
        "class": "0",
        "field": AMOUNT,
        "field-type": "quantitative",
        "scope": "rows",
        "type": "space",
        "min": "0.0",
        "max": "100.0",
        "range-type": "fixed",
    }
    assert "Range min → 0.0" in reply
    assert "Range max → 100.0" in reply


def test_min_only_is_fixedmin(workbook: Path) -> None:
    _set_axis(workbook, field_name="Amount", fixed_range_min=5)
    [encoding] = _encodings(workbook)
    assert encoding.get("range-type") == "fixedmin"
    assert encoding.get("min") == "5.0"
    assert encoding.get("max") is None


def test_max_only_is_fixedmax(workbook: Path) -> None:
    _set_axis(workbook, field_name="Amount", fixed_range_max=5)
    [encoding] = _encodings(workbook)
    assert encoding.get("range-type") == "fixedmax"
    assert encoding.get("max") == "5.0"
    assert encoding.get("min") is None


def test_second_call_keeps_the_existing_min(workbook: Path) -> None:
    _set_axis(workbook, field_name="Amount", fixed_range_min=0, fixed_range_max=100)
    _set_axis(workbook, field_name="Amount", fixed_range_max=200)
    [encoding] = _encodings(workbook)
    assert encoding.get("min") == "0.0"
    assert encoding.get("max") == "200.0"
    assert encoding.get("range-type") == "fixed"


def test_field_on_cols_gets_cols_scope(sheet_workbook: Callable[..., Path]) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    _set_axis(path, field_name="Amount", fixed_range_min=0, fixed_range_max=1)
    [encoding] = _encodings(path)
    assert encoding.get("scope") == "cols"


def _remove_table(path: Path) -> None:
    ws = _root(path).find(".//worksheet[@name='Sheet 1']")
    assert ws is not None
    table = ws.find("table")
    assert table is not None
    ws.remove(table)


@pytest.mark.parametrize(
    ("shelves", "prepare", "kwargs"),
    [
        pytest.param(
            (["Amount"], ["Region"]),
            None,
            {"fixed_range_min": 0},
            id="range-without-field",
        ),
        pytest.param(
            (["Amount"], ["Region"]),
            None,
            {"field_name": "X", "fixed_range_min": 0},
            id="unknown-field",
        ),
        pytest.param(
            (["Amount"], ["Region"]),
            None,
            {"field_name": "Region", "fixed_range_min": 0},
            id="dimension",
        ),
        pytest.param(
            (["Region"], []),
            None,
            {"field_name": "Amount", "fixed_range_min": 0},
            id="field-on-neither-shelf",
        ),
        pytest.param(
            (["Amount"], ["Region"]),
            _remove_table,
            {"field_name": "Amount", "fixed_range_min": 0},
            id="no-table",
        ),
        pytest.param(
            (["Amount"], ["Region"]),
            None,
            {"field_name": "Amount", "fixed_range_min": 5, "fixed_range_max": 5},
            id="min-not-below-max",
        ),
    ],
)
def test_errors_change_nothing(
    sheet_workbook: Callable[..., Path],
    shelves: tuple[list[str], list[str]],
    prepare: Callable[[Path], None] | None,
    kwargs: dict[str, Any],
) -> None:
    path = sheet_workbook(*shelves)
    if prepare is not None:
        prepare(path)
    before = _dump(path)
    reply = _set_axis(path, title="T", **kwargs)
    assert reply.startswith("Error: ")
    assert _dump(path) == before


def test_title_with_field_goes_into_the_table_style(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    _set_axis(workbook, field_name="Amount", title="Revenue")
    [fmt] = _axis_rule(workbook).findall("format")
    assert dict(fmt.items()) == {
        "attr": "title",
        "class": "0",
        "field": AMOUNT,
        "scope": "rows",
        "value": "Revenue",
    }
    assert _root(workbook).find(".//worksheet[@name='Sheet 1']/style") is None
    assert schema_errors(workbook) == []


def test_title_without_and_with_field_are_two_formats(workbook: Path) -> None:
    _set_axis(workbook, title="All")
    _set_axis(workbook, field_name="Amount", title="Revenue")
    formats = _axis_rule(workbook).findall("format")
    assert [(f.get("field"), f.get("value")) for f in formats] == [
        (None, "All"),
        (AMOUNT, "Revenue"),
    ]


def test_no_settings_change_nothing(workbook: Path) -> None:
    before = _dump(workbook)
    assert _set_axis(workbook) == "No axis changes specified."
    assert _dump(workbook) == before


_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <connection class='federated'>
        <relation name='Orders' table='[Orders]' type='table'>
          <columns>
            <column datatype='real' name='Amount' ordinal='0' />
          </columns>
        </relation>
        <column datatype='real' name='Amount' />
      </connection>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""


def test_unknown_field_is_an_error_and_adds_no_column(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    reply = run_tool(
        tableau_format_field,
        FormatFieldInput,
        filepath=str(path),
        field_name="Missing",
        format_string="#,##0",
    )

    assert reply.startswith("Error: Field 'Missing' not found"), reply
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        ds = cached.getroot().find("./datasources/datasource")
        assert ds is not None
        assert len(ds.findall("column")) == 1


def test_format_lands_on_top_level_column_not_connection_column(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    reply = run_tool(
        tableau_format_field,
        FormatFieldInput,
        filepath=str(path),
        field_name="amount",
        format_string="$#,##0",
    )

    assert not reply.startswith("Error"), reply
    root = state.context.workbooks[_check_path(str(path))].getroot()
    top = root.find("./datasources/datasource/column")
    assert top is not None
    formats = top.findall("format")
    assert [(f.get("attr"), f.get("value")) for f in formats] == [
        ("format-string", "$#,##0")
    ]
    assert root.findall("./datasources/datasource/connection//format") == []
