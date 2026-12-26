"""Tests for the shared XML lookups and insertion helpers."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel
from schema_cases.schema_case import COPIES_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools import (
    field_properties,
    worksheets_create,
    worksheets_modify,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook
from tableau_local_mcp.xml_helpers import (
    _check_formula,
    _check_sheet_name,
    _dependency_copies,
    _dimension_type,
    _field_column,
    _find_column_in_ds,
    _find_datasource,
    _find_ws_datasource,
    _ref_matches_field,
    _resolve_field_full,
    _unbracket,
)


def _tree(xml: str) -> etree._ElementTree:
    return etree.ElementTree(etree.fromstring(xml))


def _workbook(datasources: str, worksheet: str) -> etree._Element:
    return etree.fromstring(
        f"<workbook><datasources>{datasources}</datasources>"
        f"<worksheets>{worksheet}</worksheets></workbook>"
    )


def test_dependency_copies_finds_every_copy_of_a_field() -> None:
    root = etree.fromstring(
        """<workbook>
  <datasources>
    <datasource name='Parameters'><column caption='Own' name="[P's]" /></datasource>
    <datasource name='ds1'>
      <datasource-dependencies datasource='Parameters'>
        <column caption='In ds1' name="[P's]" />
        <column caption='Other' name='[Q]' />
      </datasource-dependencies>
      <datasource-dependencies datasource='ds2'>
        <column caption='Decoy' name="[P's]" />
      </datasource-dependencies>
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='S'><table><view>
      <datasource-dependencies datasource='Parameters'>
        <column caption='In sheet' name="[P's]" />
      </datasource-dependencies>
    </view></table></worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='D'>
      <datasource-dependencies datasource='Parameters'>
        <column caption='In dashboard' name="[P's]" />
      </datasource-dependencies>
    </dashboard>
    <dashboard name='Story' type-v2='storyboard'>
      <story-points><story-point><currentDeltas><worksheet name='S'>
        <datasource-dependencies datasource='Parameters'>
          <column caption='In story point' name="[P's]" />
        </datasource-dependencies>
      </worksheet></currentDeltas></story-point></story-points>
    </dashboard>
  </dashboards>
</workbook>"""
    )

    copies = _dependency_copies(root, "Parameters", "[P's]")

    assert [c.get("caption") for c in copies] == ["In ds1", "In sheet", "In dashboard"]


_ALPHA_WB = """
<workbook>
  <datasources>
    <datasource name='Alpha'><column name='[A]' role='dimension'/></datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table><view><datasources><datasource name='Alpha'/></datasources></view></table>
    </worksheet>
  </worksheets>
</workbook>
"""


def test_find_datasource_ignores_worksheet_references() -> None:
    tree = _tree(_ALPHA_WB)
    top = tree.getroot().find("./datasources/datasource")
    ds, name = _find_datasource(tree, None)
    assert ds is top
    assert name == "Alpha"
    ds, _ = _find_datasource(tree, "Alpha")
    assert ds is top


def test_find_datasource_without_a_name_refuses_two_datasources() -> None:
    tree = _tree(
        "<workbook><datasources>"
        "<datasource name='one'/><datasource caption='Two' name='two'/>"
        "</datasources></workbook>"
    )
    with pytest.raises(
        ToolFailure,
        match=r"^Multiple datasources found\. Please specify datasource_name\."
        r" Available: one, Two$",
    ):
        _find_datasource(tree, None)


_DS_ONE = "<datasource name='one'><column name='[X]' role='dimension'/></datasource>"
_DS_TWO = "<datasource name='two'><column name='[Y]' role='dimension'/></datasource>"
_WS_BOTH = """
<worksheet name='S'><table><view>
  <datasource-dependencies datasource='one'/>
  <datasource-dependencies datasource='two'/>
</view></table></worksheet>
"""


def test_find_ws_datasource_tie_keeps_workbook_order() -> None:
    root = _workbook(_DS_ONE + _DS_TWO, _WS_BOTH)
    ws = root.find(".//worksheet")
    assert ws is not None
    assert _find_ws_datasource(root, ws)[1] == "one"

    root = _workbook(_DS_TWO + _DS_ONE, _WS_BOTH)
    ws = root.find(".//worksheet")
    assert ws is not None
    assert _find_ws_datasource(root, ws)[1] == "two"


def test_find_ws_datasource_matches_bracketed_shelf_name() -> None:
    root = _workbook(
        "<datasource name='federated.a'>"
        "<column name='[P]' role='dimension'/><column name='[Q]' role='dimension'/>"
        "</datasource>"
        "<datasource name='federated.ab'><column name='[X]' role='dimension'/>"
        "</datasource>",
        "<worksheet name='S'><table><view/>"
        "<rows>[federated.ab].[none:X:nk]</rows><cols/></table></worksheet>",
    )
    ws = root.find(".//worksheet")
    assert ws is not None
    assert _find_ws_datasource(root, ws)[1] == "federated.ab"


def test_resolve_field_full_prefers_direct_column() -> None:
    ds = etree.fromstring(
        "<datasource name='d'>"
        "<connection><relation><columns><column name='Sales'/></columns></relation>"
        "</connection>"
        "<column name='[Sales]' role='measure' type='quantitative'/>"
        "</datasource>"
    )
    info = _resolve_field_full("Sales", ds, "d")
    assert info is not None
    assert info["prefix"] == "sum"


@pytest.mark.parametrize(
    ("datatype", "col_type"),
    [
        ("integer", "ordinal"),
        ("real", "ordinal"),
        ("date", "ordinal"),
        ("datetime", "ordinal"),
        ("string", "nominal"),
        ("boolean", "nominal"),
    ],
)
def test_dimension_type(datatype: str, col_type: str) -> None:
    assert _dimension_type(datatype) == col_type


@pytest.mark.parametrize(
    ("datatype", "role", "col_type"),
    [
        ("real", "measure", "quantitative"),
        ("integer", "measure", "quantitative"),
        ("date", "dimension", "ordinal"),
        ("datetime", "dimension", "ordinal"),
        ("string", "dimension", "nominal"),
        ("boolean", "dimension", "nominal"),
    ],
)
def test_field_column_role_and_type(datatype: str, role: str, col_type: str) -> None:
    raw = etree.Element("column", datatype=datatype, name="F", ordinal="0")
    col = _field_column(raw)
    assert (col.get("role"), col.get("type")) == (role, col_type)


def test_field_column_brackets_name_and_leaves_raw_unchanged() -> None:
    raw = etree.fromstring("<column datatype='real' name='Size [cm]' ordinal='3'/>")
    before = etree.tostring(raw)

    col = _field_column(raw)

    assert {str(k): str(v) for k, v in col.attrib.items()} == {
        "datatype": "real",
        "name": "[Size [cm]]]",
        "role": "measure",
        "type": "quantitative",
    }
    assert col.getparent() is None
    assert etree.tostring(raw) == before


_RAW_AMOUNT_DS = (
    "<datasource name='d'><connection class='textscan'>"
    "<relation name='a.csv' table='[a#csv]' type='table'><columns>"
    "<column datatype='real' name='Amount' ordinal='3'/>"
    "</columns></relation></connection></datasource>"
)


def test_resolve_field_full_raw_real_column_is_measure() -> None:
    ds = etree.fromstring(_RAW_AMOUNT_DS)
    before = etree.tostring(ds)

    info = _resolve_field_full("Amount", ds, "d")

    assert info is not None
    assert info["qualified_name"] == "[sum:Amount:qk]"
    assert info["internal_name"] == "Amount"
    assert info["column_elem"].get("role") == "measure"
    assert info["column_elem"].getparent() is None
    assert etree.tostring(ds) == before


def test_resolve_field_full_prefers_nested_column_with_role_over_raw() -> None:
    ds = etree.fromstring(
        "<datasource name='d'>"
        "<connection><relation><columns>"
        "<column datatype='string' name='Amount' ordinal='0'/>"
        "</columns></relation></connection>"
        "<object-graph><column datatype='real' name='[Amount]' role='measure'"
        " type='quantitative'/></object-graph>"
        "</datasource>"
    )
    nested = ds.find("object-graph/column")

    info = _resolve_field_full("Amount", ds, "d")

    assert info is not None
    assert info["column_elem"] is nested
    assert info["qualified_name"] == "[sum:Amount:qk]"


def test_find_column_in_ds_ignore_case() -> None:
    ds = etree.fromstring(
        "<datasource name='d'><column name='[Region]' role='dimension'/></datasource>"
    )
    col = _find_column_in_ds(ds, "region", ignore_case=True)
    assert col is not None
    assert col.get("name") == "[Region]"
    assert _find_column_in_ds(ds, "region") is None


@pytest.mark.parametrize(
    ("field_name", "ignore_case"), [("Amount", False), ("amount", True)]
)
def test_find_column_in_ds_raw_only_field(field_name: str, ignore_case: bool) -> None:
    ds = etree.fromstring(_RAW_AMOUNT_DS)
    before = etree.tostring(ds)

    col = _find_column_in_ds(ds, field_name, ignore_case=ignore_case)

    assert col is not None
    assert col.get("name") == "[Amount]"
    assert col.get("role") == "measure"
    assert col.getparent() is None
    assert etree.tostring(ds) == before


def test_find_column_in_ds_raw_name_needs_exact_case_without_ignore_case() -> None:
    ds = etree.fromstring(_RAW_AMOUNT_DS)
    assert _find_column_in_ds(ds, "amount") is None


def test_find_column_in_ds_prefers_nested_column_with_role_over_raw() -> None:
    ds = etree.fromstring(
        "<datasource name='d'>"
        "<connection><relation><columns>"
        "<column datatype='string' name='Amount' ordinal='0'/>"
        "</columns></relation></connection>"
        "<object-graph><column datatype='real' name='[Amount]' role='measure'"
        " type='quantitative'/></object-graph>"
        "</datasource>"
    )
    nested = ds.find("object-graph/column")

    assert _find_column_in_ds(ds, "Amount") is nested


@pytest.mark.parametrize("ignore_case", [False, True])
def test_find_column_in_ds_blank_name_is_none(ignore_case: bool) -> None:
    ds = etree.fromstring(_RAW_AMOUNT_DS)
    assert _find_column_in_ds(ds, "", ignore_case=ignore_case) is None


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("[[x]]]", "[x]"),
        ("[Size [cm]]]", "Size [cm]"),
        ("[Amount]", "Amount"),
        ("Amount", "Amount"),
    ],
)
def test_unbracket(name: str, expected: str) -> None:
    assert _unbracket(name) == expected


def test_find_column_in_ds_name_with_bracket() -> None:
    ds = etree.fromstring(
        "<datasource name='d'>"
        "<connection><relation><columns>"
        "<column datatype='real' name='Size [cm]' ordinal='0'/>"
        "</columns></relation></connection>"
        "<column datatype='real' name='[Size [cm]]]' role='measure'"
        " type='quantitative'/>"
        "</datasource>"
    )
    direct = ds.find("column")

    assert _find_column_in_ds(ds, "Size [cm]") is direct


_MATCH_DS = etree.fromstring(
    "<datasource name='federated.a'>"
    "<column name='[Sales]' role='measure' type='quantitative'/>"
    "<column name='[Sales Target]' role='measure' type='quantitative'/>"
    "<column name='[Region]' role='dimension' type='nominal'/>"
    "<column name='[Order Date]' role='dimension' type='ordinal'/>"
    "<column caption='Profit Ratio' name='[Calculation_1]' role='measure'"
    " type='quantitative'><calculation class='tableau' formula='1'/></column>"
    "</datasource>"
)


def test_ref_matches_field_does_not_match_prefix_of_other_name() -> None:
    assert not _ref_matches_field(
        _MATCH_DS, "[federated.a].[sum:Sales Target:qk]", "Sales"
    )
    assert _ref_matches_field(_MATCH_DS, "[federated.a].[sum:Sales:qk]", "Sales")


def test_ref_matches_field_ignores_datasource_name() -> None:
    assert not _ref_matches_field(
        _MATCH_DS, "[federated.a].[none:Region:nk]", "federated"
    )


def test_ref_matches_field_resolves_caption() -> None:
    assert _ref_matches_field(
        _MATCH_DS, "[federated.a].[usr:Calculation_1:qk]", "Profit Ratio"
    )


def test_ref_matches_field_plain_name_matches_any_derivation() -> None:
    assert _ref_matches_field(
        _MATCH_DS, "[federated.a].[yr:Order Date:ok]", "Order Date"
    )
    assert _ref_matches_field(
        _MATCH_DS, "[federated.a].[none:Order Date:qk]", "Order Date"
    )


def test_ref_matches_field_full_form_matches_only_itself() -> None:
    assert _ref_matches_field(
        _MATCH_DS, "[federated.a].[yr:Order Date:ok]", "yr:Order Date:ok"
    )
    assert not _ref_matches_field(
        _MATCH_DS, "[federated.a].[mn:Order Date:ok]", "yr:Order Date:ok"
    )


def test_ref_matches_field_fully_qualified_input() -> None:
    ref = "[federated.a].[yr:Order Date:ok]"
    assert _ref_matches_field(_MATCH_DS, ref, ref)
    assert not _ref_matches_field(_MATCH_DS, "[federated.a].[mn:Order Date:ok]", ref)
    assert _ref_matches_field(_MATCH_DS, ref, "[federated.a].[Order Date]")


def test_ref_matches_field_several_prefixes() -> None:
    assert _ref_matches_field(_MATCH_DS, "[federated.a].[pcto:sum:Sales:qk]", "Sales")
    assert not _ref_matches_field(
        _MATCH_DS, "[federated.a].[pcto:sum:Sales Target:qk]", "Sales"
    )


def test_ref_matches_field_measure_names_form() -> None:
    assert _ref_matches_field(_MATCH_DS, "[:Measure Names]", "Measure Names")
    assert _ref_matches_field(_MATCH_DS, "[:Measure Names]", "[:Measure Names]")
    assert not _ref_matches_field(_MATCH_DS, "[:Measure Names]", "Measure")


def test_ref_matches_field_unknown_name() -> None:
    assert _ref_matches_field(_MATCH_DS, "[ds].[none:Foo:nk]", "Foo")


def test_ref_matches_field_datasource_filter_form() -> None:
    assert _ref_matches_field(_MATCH_DS, "[Region]", "Region")


@pytest.mark.parametrize(
    ("tool", "model", "args", "message"),
    [
        (
            field_properties.tableau_hide_field,
            field_properties.HideFieldInput,
            {"field_name": "Goal"},
            r"^Field 'Goal' not found\.",
        ),
        (
            field_properties.tableau_set_field_description,
            field_properties.SetFieldDescriptionInput,
            {"field_name": "Threshold", "description": "x"},
            r"^Field 'Threshold' not found\.",
        ),
        (
            worksheets_create.tableau_create_worksheet,
            worksheets_create.CreateWorksheetInput,
            {"worksheet_name": "New", "rows": ["Goal"], "cols": []},
            r"^Could not resolve fields: Goal",
        ),
    ],
)
def test_name_only_a_copy_uses_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path],
    tool: Callable[..., Any],
    model: type[BaseModel],
    args: dict[str, Any],
    message: str,
) -> None:
    """A field that Sales holds only as a copy of another datasource's field is not found."""
    path = write_twb(COPIES_TWB)
    before = etree.tostring(_parse_workbook(str(path)))
    params = model.model_validate(
        {"filepath": str(path), "datasource_name": "Sales", **args}
    )

    with pytest.raises(ToolFailure, match=message):
        asyncio.run(tool(params))

    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


def test_reorder_shelves_keeps_parameter_ref(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    """A qualified parameter ref goes on the shelf as written, not resolved in Sales."""
    path = write_twb(COPIES_TWB)

    run_tool(
        worksheets_modify.tableau_reorder_shelves,
        worksheets_modify.ReorderShelvesInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        rows=["[Parameters].[Parameter 1]"],
    )

    root = state.context.workbooks[_check_path(str(path))].getroot()
    assert root.findtext("./worksheets/worksheet[@name='Sheet 1']/table/rows") == (
        "[Parameters].[Parameter 1]"
    )


_SHEETS_WB = """
<workbook>
  <worksheets>
    <worksheet name='Sheet 1'/>
    <worksheet/>
  </worksheets>
  <dashboards>
    <dashboard name='Dash'/>
    <dashboard name='Story 1' type='storyboard'>
      <worksheet name='Nested'/>
    </dashboard>
  </dashboards>
</workbook>
"""


def test_check_sheet_name_returns_stripped_name() -> None:
    root = etree.fromstring(_SHEETS_WB)
    assert _check_sheet_name(root, " New ") == "New"


@pytest.mark.parametrize("name", ["", "   "])
def test_check_sheet_name_refuses_blank(name: str) -> None:
    root = etree.fromstring(_SHEETS_WB)
    with pytest.raises(ToolFailure, match="^A name can't be blank\\.$"):
        _check_sheet_name(root, name)


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("SHEET 1", "A worksheet named 'Sheet 1' already exists."),
        ("dash", "A dashboard named 'Dash' already exists."),
        (" story 1 ", "A story named 'Story 1' already exists."),
    ],
)
def test_check_sheet_name_refuses_existing_name_ignoring_case(
    name: str, message: str
) -> None:
    root = etree.fromstring(_SHEETS_WB)
    with pytest.raises(ToolFailure) as exc:
        _check_sheet_name(root, name)
    assert str(exc.value) == message


def test_check_sheet_name_skips_own_sheet() -> None:
    root = etree.fromstring(_SHEETS_WB)
    own = root.find("./worksheets/worksheet[@name='Sheet 1']")
    assert own is not None
    assert _check_sheet_name(root, "SHEET 1", own) == "SHEET 1"


def test_check_sheet_name_ignores_nested_story_elements() -> None:
    root = etree.fromstring(_SHEETS_WB)
    assert _check_sheet_name(root, "Nested") == "Nested"


def test_check_sheet_name_ignores_nameless_sheet() -> None:
    root = etree.fromstring(_SHEETS_WB)
    assert _check_sheet_name(root, "Other") == "Other"


def test_check_formula_accepts_tab_and_line_breaks() -> None:
    """Tab, LF and CR are the control characters XML can hold."""
    _check_formula("IF [A]\t> 0\r\nTHEN 1\nEND")


@pytest.mark.parametrize(
    ("formula", "code", "position"),
    [("REGEXP_MATCH([A], '\b')", "\\u0008", 20), ("[A]\x00", "\\u0000", 4)],
)
def test_check_formula_refuses_other_control_characters(
    formula: str, code: str, position: int
) -> None:
    """A control character XML can't store is named with its position."""
    with pytest.raises(ToolFailure, match=r"\\u00") as caught:
        _check_formula(formula)

    assert code in str(caught.value)
    assert f"position {position}" in str(caught.value)
