"""modify_shelves resolves every field or changes nothing; shelf nesting; mark types."""

import asyncio
import re
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel
from schema_cases.cases_worksheets import _no_sheet_2_window
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.mark_properties import (
    AddMarkPropertyInput,
    add_mark_property,
)
from tableau_local_mcp.tools.worksheet_shelves import (
    ModifyShelvesInput,
    modify_shelves,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    create_worksheet,
)
from tableau_local_mcp.tools.worksheets_manage import (
    ModifyWorksheetInput,
    modify_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

REGION = "[federated.sales].[none:Region:nk]"
AMOUNT = "[federated.sales].[sum:Amount:qk]"
ORDER_DATE = "[federated.sales].[none:Order Date:ok]"


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 with Amount on Rows and Region on Columns."""
    return sheet_workbook(["Amount"], ["Region"])


def _reorder(path: Path, **shelves: list[str]) -> str:
    params = ModifyShelvesInput.model_validate(
        {"file_path": str(path), "worksheet_name": "Sheet 1", **shelves}
    )
    reply: str = asyncio.run(modify_shelves(params))
    return reply


def _shelf_text(path: Path, shelf: str) -> str | None:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    elem = root.find(f".//worksheet[@name='Sheet 1']/table/{shelf}")
    assert elem is not None
    return elem.text


def test_plain_name_resolves_to_qualified_ref(workbook: Path) -> None:
    reply = _reorder(workbook, rows=["Region"])
    assert "Modified shelves" in reply
    assert _shelf_text(workbook, "rows") == REGION


def test_two_fields_on_one_shelf_are_nested(workbook: Path) -> None:
    _reorder(workbook, rows=["Region", "Amount"])
    assert _shelf_text(workbook, "rows") == f"({REGION} / {AMOUNT})"


@pytest.mark.parametrize(
    "shelves",
    [
        {"rows": ["X"]},
        {"rows": ["Region"], "columns": ["X"]},
    ],
)
def test_unknown_field_is_an_error_and_changes_nothing(
    workbook: Path, shelves: dict[str, list[str]]
) -> None:
    with pytest.raises(
        ToolFailure,
        match=r"^Field 'X' not found in datasource\. list_fields shows the names\.$",
    ):
        _reorder(workbook, **shelves)
    assert _shelf_text(workbook, "rows") == AMOUNT
    assert _shelf_text(workbook, "cols") == REGION


def test_bracketed_plain_name_resolves(workbook: Path) -> None:
    reply = _reorder(workbook, rows=["[Region]"])
    assert "Modified shelves" in reply
    assert _shelf_text(workbook, "rows") == REGION


def test_qualified_ref_of_existing_field_is_kept(workbook: Path) -> None:
    _reorder(workbook, rows=[REGION, AMOUNT])
    assert _shelf_text(workbook, "rows") == f"({REGION} / {AMOUNT})"


@pytest.mark.parametrize(
    ("field", "message"),
    [
        (
            "[Nope]",
            "Field '[Nope]' not found in datasource. list_fields shows the names.",
        ),
        (
            "[federated.sales].[none:Nope:nk]",
            "Field '[federated.sales].[none:Nope:nk]' not found in datasource."
            " list_fields shows the names.",
        ),
        (
            "[federated.other].[none:Region:nk]",
            "Unknown datasource [federated.other] in "
            "[federated.other].[none:Region:nk]. describe_workbook shows the names.",
        ),
    ],
)
def test_unknown_bracketed_field_is_an_error_and_changes_nothing(
    workbook: Path, field: str, message: str
) -> None:
    with pytest.raises(ToolFailure) as caught:
        _reorder(workbook, rows=[field])
    assert str(caught.value) == message
    assert _shelf_text(workbook, "rows") == AMOUNT
    assert _shelf_text(workbook, "cols") == REGION


def test_modify_shelves_without_changes_is_an_error(workbook: Path) -> None:
    with pytest.raises(
        ToolFailure,
        match=(
            "^No changes specified. Provide rows, columns, add_rows, add_columns,"
            " swap or measure_values.$"
        ),
    ):
        _reorder(workbook)
    assert _shelf_text(workbook, "rows") == AMOUNT


def test_modify_without_changes_is_an_error(workbook: Path) -> None:
    params = ModifyWorksheetInput.model_validate(
        {"file_path": str(workbook), "worksheet_name": "Sheet 1"}
    )
    with pytest.raises(
        ToolFailure,
        match=(
            "^No changes specified. Provide new_name, mark_type, fit, hidden, title,"
            " hide_title or a title_font_\\* input.$"
        ),
    ):
        asyncio.run(modify_worksheet(params))


def test_add_rows_unknown_field_is_an_error_and_changes_nothing(
    workbook: Path,
) -> None:
    with pytest.raises(
        ToolFailure,
        match=r"^Field 'X' not found in datasource\. list_fields shows the names\.$",
    ):
        _reorder(workbook, columns=[], add_rows=["X"])
    assert _shelf_text(workbook, "rows") == AMOUNT
    assert _shelf_text(workbook, "cols") == REGION


@pytest.mark.parametrize(
    ("tool", "model", "args"),
    [
        (modify_shelves, ModifyShelvesInput, {"rows": ["Region"]}),
        (modify_shelves, ModifyShelvesInput, {"swap": True}),
        (modify_worksheet, ModifyWorksheetInput, {"mark_type": "Bar"}),
        (modify_worksheet, ModifyWorksheetInput, {"new_name": "Other"}),
    ],
    ids=["rows", "swap", "mark_type", "new_name"],
)
def test_unknown_worksheet_lists_the_sheets(
    workbook: Path,
    tool: Callable[..., Coroutine[Any, Any, str]],
    model: type[BaseModel],
    args: dict[str, Any],
) -> None:
    params = model.model_validate(
        {"file_path": str(workbook), "worksheet_name": "Nope", **args}
    )
    with pytest.raises(
        ToolFailure, match="^Worksheet 'Nope' not found. Available: Sheet 1$"
    ):
        asyncio.run(tool(params))


def test_empty_rows_clear_the_shelf(workbook: Path) -> None:
    reply = _reorder(workbook, rows=[])
    assert "Modified shelves" in reply
    assert _shelf_text(workbook, "rows") is None
    assert _shelf_text(workbook, "cols") == REGION


def test_add_rows_to_nested_shelf_nests_again(workbook: Path) -> None:
    _reorder(workbook, rows=["Amount", "Region"])
    _reorder(workbook, add_rows=["Order Date"])

    assert _shelf_text(workbook, "rows") == f"(({AMOUNT} / {REGION}) / {ORDER_DATE})"


_SHEET_1_MARK = (
    "<mark class='Automatic' />\n            <encodings>\n              <color"
)
# Sheet 1's pane without <mark>, holding <encodings> and a pane <style>
_PANE_WITHOUT_MARK = BASE_TWB.replace(
    _SHEET_1_MARK,
    "<encodings>\n              <color",
    1,
).replace(
    "</encodings>\n          </pane>",
    "</encodings>\n            <style />\n          </pane>",
    1,
)
# Sheet 1 with an empty <panes>
_EMPTY_PANES = re.sub(
    r"<panes>.*?</panes>", "<panes />", BASE_TWB, count=1, flags=re.DOTALL
)


@pytest.mark.parametrize(
    "twb",
    [_PANE_WITHOUT_MARK, _EMPTY_PANES],
    ids=["pane_without_mark", "empty_panes"],
)
def test_mark_goes_after_the_pane_view(
    write_twb: Callable[[str], Path],
    schema_errors: Callable[[Path], list[str]],
    twb: str,
) -> None:
    """A pane without <mark> gets it after its <view>; an empty <panes> gets one pane."""
    assert twb != BASE_TWB
    path = write_twb(twb)
    params = ModifyWorksheetInput.model_validate(
        {"file_path": str(path), "worksheet_name": "Sheet 1", "mark_type": "Bar"}
    )
    asyncio.run(modify_worksheet(params))

    root = state.context.workbooks[_check_path(str(path))].getroot()
    panes = root.findall(".//worksheet[@name='Sheet 1']/table/panes")
    assert len(panes) == 1
    pane = panes[0].find("pane")
    assert pane is not None
    assert [c.tag for c in pane][:2] == ["view", "mark"]
    assert [m.get("class") for m in pane.iter("mark")] == ["Bar"]
    assert schema_errors(path) == []


def test_set_mark_type_unknown_type_is_an_error_and_changes_nothing(
    workbook: Path,
) -> None:
    tree = state.context.workbooks[_check_path(str(workbook))]
    before = etree.tostring(tree)
    params = ModifyWorksheetInput.model_validate(
        {"file_path": str(workbook), "worksheet_name": "Sheet 1", "mark_type": "Blob"}
    )
    with pytest.raises(ToolFailure, match="^Invalid mark type 'Blob'"):
        asyncio.run(modify_worksheet(params))
    assert etree.tostring(state.context.workbooks[_check_path(str(workbook))]) == before


_NO_ANGLE = (
    "The pie has no angle; add one with add_mark_property (mark_property 'angle')."
)


@pytest.mark.parametrize("with_angle", [False, True], ids=["no_angle", "angle"])
def test_pie_notes_a_missing_angle(
    write_twb: Callable[[str], Path],
    with_angle: bool,
) -> None:
    """A Pie without <wedge-size> draws no slices; the reply says how to add one."""
    path = write_twb(BASE_TWB)
    if with_angle:
        angle = AddMarkPropertyInput.model_validate(
            {
                "file_path": str(path),
                "worksheet_name": "Sheet 1",
                "mark_property": "angle",
                "field_name": "Amount",
            }
        )
        asyncio.run(add_mark_property(angle))
    params = ModifyWorksheetInput.model_validate(
        {"file_path": str(path), "worksheet_name": "Sheet 1", "mark_type": "Pie"}
    )
    reply = asyncio.run(modify_worksheet(params))

    assert reply.endswith(_NO_ANGLE) is not with_angle
    assert ("add_mark_property" in reply) is not with_angle


def _sheet_1(path: Path) -> etree._Element:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    sheet = root.find("worksheets/worksheet[@name='Sheet 1']")
    assert sheet is not None
    return sheet


@pytest.mark.parametrize(
    ("ref", "column", "derivation", "ci_type"),
    [
        ("[federated.sales].[pcto:sum:Amount:qk]", "[Amount]", "Sum", "quantitative"),
        (
            "[federated.sales].[tqr:Order Date:qk]",
            "[Order Date]",
            "Quarter-Trunc",
            "quantitative",
        ),
        ("[federated.sales].[wk:Order Date:ok]", "[Order Date]", "Week", "ordinal"),
    ],
    ids=["table_calc", "quarter_trunc", "week"],
)
def test_prefixed_ref_gets_its_own_dependency(
    write_twb: Callable[[str], Path],
    schema_errors: Callable[[Path], list[str]],
    ref: str,
    column: str,
    derivation: str,
    ci_type: str,
) -> None:
    """The column-instance is named as the shelf names the field, with its derivation."""
    path = write_twb(BASE_TWB)
    reply = _reorder(path, columns=[ref])

    assert "Modified shelves" in reply, reply
    assert _shelf_text(path, "cols") == ref
    instance = "[" + ref.rsplit("].[", 1)[1]
    matches = [
        ci
        for ci in _sheet_1(path).iter("column-instance")
        if ci.get("name") == instance
    ]
    assert [
        (ci.get("column"), ci.get("derivation"), ci.get("type")) for ci in matches
    ] == [(column, derivation, ci_type)]
    assert schema_errors(path) == []


@pytest.mark.parametrize(
    "field", ["[federated.sales].[foo:Order Date:ok]", "foo:Order Date:ok"]
)
def test_unknown_prefix_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path], field: str
) -> None:
    path = write_twb(BASE_TWB)
    before = etree.tostring(_parse_workbook(str(path)))
    with pytest.raises(ToolFailure) as caught:
        _reorder(path, columns=[field])

    assert str(caught.value).startswith(
        f"Field '{field}' has the unknown prefix 'foo'"
    ), caught.value
    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


def test_modify_title_shows_a_hidden_title(write_twb: Callable[[str], Path]) -> None:
    """A title given without hide_title undoes an earlier hide_title."""
    path = write_twb(BASE_TWB)
    hide = ModifyWorksheetInput.model_validate(
        {
            "file_path": str(path),
            "worksheet_name": "Sheet 1",
            "title": "x",
            "hide_title": True,
        }
    )
    asyncio.run(modify_worksheet(hide))
    root = state.context.workbooks[_check_path(str(path))].getroot()
    assert root.xpath("//zone[@name='Sheet 1']/@show-title") == ["false"]

    params = ModifyWorksheetInput.model_validate(
        {"file_path": str(path), "worksheet_name": "Sheet 1", "title": "Sales"}
    )
    asyncio.run(modify_worksheet(params))

    root = state.context.workbooks[_check_path(str(path))].getroot()
    window = root.find("windows/window[@name='Sheet 1']")
    assert window is not None
    assert [c.get("type") for c in window.iter("card")].count("title") == 1
    zone = root.find(".//zone[@name='Sheet 1']")
    assert zone is not None
    assert zone.get("show-title") is None
    assert _sheet_1(path).xpath("layout-options/title//run/text()") == ["Sales"]


def _set_hidden(path: Path, name: str, hidden: bool) -> str:
    params = ModifyWorksheetInput.model_validate(
        {"file_path": str(path), "worksheet_name": name, "hidden": hidden}
    )
    reply: str = asyncio.run(modify_worksheet(params))
    return reply


def _cached_xml(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


def _sheet_window(path: Path, name: str) -> etree._Element | None:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    for win in root.findall("windows/window[@class='worksheet']"):
        if win.get("name") == name:
            return win
    return None


_NO_DASHBOARD_NOTE = "No dashboard shows this sheet, so it is visible nowhere."

# BASE_TWB whose Dash shows Sheet 2 only in its phone layout
_PHONE_LAYOUT_ONLY = BASE_TWB.replace(
    "<size sizing-mode='vscroll' />",
    "<size sizing-mode='vscroll' /><zones>"
    "<zone h='100000' id='6' name='Sheet 2' w='100000' x='0' y='0' /></zones>",
    1,
)
# BASE_TWB whose Dash shows only a filter card of Sheet 1, not its view
_FILTER_ZONE_ONLY = BASE_TWB.replace(
    "<zone h='94000' id='5' name='Sheet 1' w='100000' x='0' y='6000' />",
    "<zone h='94000' id='5' name='Sheet 1'"
    " param='[federated.sales].[none:Region:nk]' type-v2='filter'"
    " w='100000' x='0' y='6000' />",
    1,
)


def test_hide_then_show_restores_the_workbook(workbook: Path) -> None:
    create = CreateWorksheetInput.model_validate(
        {"file_path": str(workbook), "worksheet_name": "Sheet 2", "rows": ["Region"]}
    )
    assert "Created worksheet" in asyncio.run(create_worksheet(create))
    before = _cached_xml(workbook)

    _set_hidden(workbook, "Sheet 1", True)
    window = _sheet_window(workbook, "Sheet 1")
    assert window is not None
    assert window.get("hidden") == "true"

    _set_hidden(workbook, "Sheet 1", False)
    assert _cached_xml(workbook) == before


def test_hiding_the_last_visible_tab_is_refused(workbook: Path) -> None:
    """One visible sheet and no dashboard: hiding it would leave no tab."""
    before = _cached_xml(workbook)
    with pytest.raises(
        ToolFailure,
        match="^Hiding 'Sheet 1' would leave no visible sheet or dashboard.$",
    ):
        _set_hidden(workbook, "Sheet 1", True)
    assert _cached_xml(workbook) == before


@pytest.mark.parametrize(
    ("sheet", "note"),
    [("Sheet 2", True), ("Sheet 1", False)],
    ids=["off_dash", "on_dash"],
)
def test_hiding_is_allowed_while_a_dashboard_is_visible(
    write_twb: Callable[[str], Path], sheet: str, note: bool
) -> None:
    path = write_twb(BASE_TWB)
    reply = _hide_shown(path, sheet)
    assert (_NO_DASHBOARD_NOTE in reply) is note, reply


def _hide_shown(path: Path, name: str) -> str:
    """Show the sheet's tab (BASE_TWB hides it), then hide it again.

    Returns:
        The reply of the hiding call.
    """
    _set_hidden(path, name, False)
    return _set_hidden(path, name, True)


def test_a_filter_card_on_a_dashboard_does_not_show_the_sheet(
    write_twb: Callable[[str], Path],
) -> None:
    assert _FILTER_ZONE_ONLY != BASE_TWB
    path = write_twb(_FILTER_ZONE_ONLY)
    reply = _hide_shown(path, "Sheet 1")
    assert _NO_DASHBOARD_NOTE in reply, reply


def test_a_device_layout_does_not_show_the_sheet(
    write_twb: Callable[[str], Path],
) -> None:
    assert _PHONE_LAYOUT_ONLY != BASE_TWB
    path = write_twb(_PHONE_LAYOUT_ONLY)
    reply = _hide_shown(path, "Sheet 2")
    assert _NO_DASHBOARD_NOTE in reply, reply


@pytest.mark.parametrize("hidden", [False, True], ids=["show", "hide"])
def test_a_sheet_without_a_window_gets_one_in_the_requested_state(
    write_twb: Callable[[str], Path], hidden: bool
) -> None:
    path = write_twb(_no_sheet_2_window(BASE_TWB))
    reply = _set_hidden(path, "Sheet 2", hidden)
    assert not reply.startswith("Error"), reply
    window = _sheet_window(path, "Sheet 2")
    assert window is not None
    assert window.get("hidden") == ("true" if hidden else None)
