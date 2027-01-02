"""Encoding tools: field references and aggregations; the legend card needs an encoding.

modify_color_palette: tests/tools/test_color_palette.py.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.mark_properties import (
    AddMarkPropertyInput,
    ModifyLegendInput,
    RemoveMarkPropertyInput,
    add_mark_property,
    modify_legend,
    remove_mark_property,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]


def _sheet_2(path: Path) -> etree._Element:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    return next(w for w in root.iter("worksheet") if w.get("name") == "Sheet 2")


@pytest.mark.parametrize(
    ("field_name", "aggregation", "instance", "derivation"),
    [
        ("Profit Ratio", None, "[usr:Calculation_1:qk]", "User"),
        ("Order Date", None, "[none:Order Date:ok]", "None"),
        ("Amount", "countd", "[ctd:Amount:qk]", "CountD"),
        ("Amount", "median", "[med:Amount:qk]", "Median"),
    ],
    ids=["calculated_measure", "ordinal_dimension", "countd", "median"],
)
def test_add_mark_property_writes_reference_and_instance(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    field_name: str,
    aggregation: str | None,
    instance: str,
    derivation: str,
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        add_mark_property,
        AddMarkPropertyInput,
        file_path=str(path),
        worksheet_name="Sheet 2",
        mark_property="size",
        field_name=field_name,
        aggregation=aggregation,
    )
    assert reply == (
        f"Added size {instance[1:-1]} on 'Sheet 2'. "
        "The size legend is hidden; modify_legend shows it."
    )

    sheet = _sheet_2(path)
    size = sheet.find("table/panes/pane/encodings/size")
    assert size is not None
    assert size.get("column") == f"[federated.sales].{instance}"
    instances = [
        ci for ci in sheet.iter("column-instance") if ci.get("name") == instance
    ]
    assert len(instances) == 1
    assert instances[0].get("derivation") == derivation


def _mark_formats(path: Path) -> list[tuple[str | None, str | None]]:
    """Return the (attr, value) pairs of the "Sheet 2" pane's mark style rule."""
    pane = _sheet_2(path).find("table/panes/pane")
    assert pane is not None
    return [
        (f.get("attr"), f.get("value"))
        for f in pane.findall("style/style-rule[@element='mark']/format")
    ]


def _add_amount(path: Path, run_tool: RunTool, mark_property: str) -> str:
    return run_tool(
        add_mark_property,
        AddMarkPropertyInput,
        file_path=str(path),
        worksheet_name="Sheet 2",
        mark_property=mark_property,
        field_name="Amount",
    )


@pytest.mark.parametrize("mark_property", ["label", "text"])
def test_label_encoding_shows_mark_labels(
    write_twb: Callable[[str], Path], run_tool: RunTool, mark_property: str
) -> None:
    """Tableau draws the label values only when the pane also shows mark labels."""
    path = write_twb(BASE_TWB)
    _add_amount(path, run_tool, mark_property)

    pane = _sheet_2(path).find("table/panes/pane")
    assert pane is not None
    assert pane[-1].tag == "style"
    assert _mark_formats(path) == [("mark-labels-show", "true")]


def test_label_added_twice_shows_mark_labels_once(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    for _ in range(2):
        _add_amount(path, run_tool, "label")

    assert _mark_formats(path) == [("mark-labels-show", "true")]


@pytest.mark.parametrize(
    ("format_xml", "expected"),
    [
        (
            "<format attr='mark-color' value='#FF0000' />",
            [("mark-color", "#FF0000"), ("mark-labels-show", "true")],
        ),
        (
            "<format attr='mark-labels-show' value='false' />",
            [("mark-labels-show", "true")],
        ),
    ],
    ids=["mark_color", "labels_off"],
)
def test_label_joins_existing_pane_style(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
    format_xml: str,
    expected: list[tuple[str, str]],
) -> None:
    """The pane's own style rule gets the setting; its other formats stay."""
    assert BASE_TWB.count("<encodings />") == 1
    path = write_twb(
        BASE_TWB.replace(
            "<encodings />",
            f"<encodings /><style><style-rule element='mark'>{format_xml}"
            "</style-rule></style>",
        )
    )
    _add_amount(path, run_tool, "label")

    pane = _sheet_2(path).find("table/panes/pane")
    assert pane is not None
    assert len(pane.findall("style")) == 1
    assert _mark_formats(path) == expected
    assert schema_errors(path) == []


def _remove(path: Path, run_tool: RunTool, mark_property: str) -> str:
    return run_tool(
        remove_mark_property,
        RemoveMarkPropertyInput,
        file_path=str(path),
        worksheet_name="Sheet 2",
        mark_property=mark_property,
    )


@pytest.mark.parametrize("mark_property", ["label", "text"])
def test_removed_label_switches_mark_labels_off(
    write_twb: Callable[[str], Path], run_tool: RunTool, mark_property: str
) -> None:
    """Without a label the pane keeps no mark-label setting and no empty style."""
    path = write_twb(BASE_TWB)
    _add_amount(path, run_tool, mark_property)
    _remove(path, run_tool, mark_property)

    pane = _sheet_2(path).find("table/panes/pane")
    assert pane is not None
    assert pane.find("encodings/text") is None
    assert pane.find("style") is None


def test_removed_label_keeps_other_pane_formats(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
) -> None:
    assert BASE_TWB.count("<encodings />") == 1
    path = write_twb(
        BASE_TWB.replace(
            "<encodings />",
            "<encodings /><style><style-rule element='mark'>"
            "<format attr='mark-color' value='#FF0000' /></style-rule></style>",
        )
    )
    _add_amount(path, run_tool, "label")
    _remove(path, run_tool, "label")

    assert _mark_formats(path) == [("mark-color", "#FF0000")]
    assert schema_errors(path) == []


def test_unknown_aggregation_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    with pytest.raises(ToolFailure, match="^Unknown aggregation 'mode'"):
        run_tool(
            add_mark_property,
            AddMarkPropertyInput,
            file_path=str(path),
            worksheet_name="Sheet 2",
            mark_property="size",
            field_name="Amount",
            aggregation="mode",
        )
    assert _check_path(str(path)) not in state.context.workbooks


def test_field_already_on_a_repeatable_shelf_is_a_normal_reply(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    """Placing a field a second time on Detail changes nothing and is not a failure."""
    path = write_twb(BASE_TWB)
    replies = [
        run_tool(
            add_mark_property,
            AddMarkPropertyInput,
            file_path=str(path),
            worksheet_name="Sheet 2",
            mark_property="detail",
            field_name="Region",
        )
        for _ in range(2)
    ]

    assert replies[1] == (
        "No change: 'Region' is already on the detail shelf of 'Sheet 2'."
    )
    assert len(_sheet_2(path).findall("table/panes/pane/encodings/lod")) == 1


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (
            {"worksheet_name": "Nope"},
            r"^Worksheet 'Nope' not found\. Available: Sheet 1, Sheet 2$",
        ),
        ({"mark_property": "glow"}, "^Invalid mark_property 'glow'"),
        (
            {"field_name": "Nope"},
            r"^Field 'Nope' not found\. list_fields shows the names\.$",
        ),
    ],
    ids=["worksheet", "mark_property", "field"],
)
def test_add_mark_property_unknown_input_is_an_error(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    args: dict[str, str],
    message: str,
) -> None:
    path = write_twb(BASE_TWB)
    call = {
        "worksheet_name": "Sheet 2",
        "mark_property": "size",
        "field_name": "Amount",
        **args,
    }
    with pytest.raises(ToolFailure, match=message):
        run_tool(add_mark_property, AddMarkPropertyInput, file_path=str(path), **call)


def test_angle_writes_one_wedge_size(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    """Tableau draws a pie's slices from <wedge-size> in the pane's encodings."""
    path = write_twb(BASE_TWB)
    reply = _add_amount(path, run_tool, "angle")

    assert reply == "Added angle sum:Amount:qk on 'Sheet 2'."
    encodings = _sheet_2(path).find("table/panes/pane/encodings")
    assert encodings is not None
    assert [(e.tag, e.get("column")) for e in encodings] == [
        ("wedge-size", "[federated.sales].[sum:Amount:qk]")
    ]


@pytest.mark.parametrize(
    ("field_name", "aggregation", "reason"),
    [
        ("Region", None, "a dimension"),
        ("tdy:Order Date:qk", None, "a continuous date"),
        ("Amount", "none", "an unaggregated measure"),
    ],
    ids=["dimension", "continuous_date", "unaggregated_measure"],
)
def test_angle_without_an_aggregated_measure_is_refused(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    field_name: str,
    aggregation: str | None,
    reason: str,
) -> None:
    """Only an aggregated measure can be an angle; the reply says what the field is."""
    path = write_twb(BASE_TWB)
    before = path.read_bytes()
    with pytest.raises(
        ToolFailure,
        match=rf"^Angle needs an aggregated measure; '{field_name}' is {reason}\.$",
    ):
        run_tool(
            add_mark_property,
            AddMarkPropertyInput,
            file_path=str(path),
            worksheet_name="Sheet 2",
            mark_property="angle",
            field_name=field_name,
            aggregation=aggregation,
        )

    assert path.read_bytes() == before
    assert not list(_sheet_2(path).iter("wedge-size"))


def test_remove_angle_removes_wedge_size(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_amount(path, run_tool, "angle")
    reply = _remove(path, run_tool, "angle")

    assert reply == "Removed angle from 'Sheet 2'."
    assert not list(_sheet_2(path).iter("wedge-size"))


def test_remove_missing_encoding_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    with pytest.raises(
        ToolFailure,
        match=r"^No field on mark property 'shape' of worksheet 'Sheet 2'\. ",
    ):
        run_tool(
            remove_mark_property,
            RemoveMarkPropertyInput,
            file_path=str(path),
            worksheet_name="Sheet 2",
            mark_property="shape",
        )


def test_remove_mark_property_from_unknown_worksheet_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    with pytest.raises(
        ToolFailure,
        match=r"^Worksheet 'Nope' not found\. Available: Sheet 1, Sheet 2$",
    ):
        run_tool(
            remove_mark_property,
            RemoveMarkPropertyInput,
            file_path=str(path),
            worksheet_name="Nope",
            mark_property="color",
        )


def _legend_cards(path: Path, legend_type: str) -> list[etree._Element]:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    return [
        card
        for win in root.findall("./windows/window")
        if win.get("name") == "Sheet 1"
        for card in win.iter("card")
        if card.get("type") == legend_type
    ]


def test_legend_without_encoding_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Sheet 1' has no field on size\. Add one"
    ):
        run_tool(
            modify_legend,
            ModifyLegendInput,
            file_path=str(path),
            worksheet_name="Sheet 1",
            mark_property="size",
        )


def test_showing_twice_adds_one_card(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    """Showing a shown legend is a normal reply that adds no second card."""
    path = write_twb(BASE_TWB)
    replies = [
        run_tool(
            modify_legend,
            ModifyLegendInput,
            file_path=str(path),
            worksheet_name="Sheet 1",
            mark_property="color",
        )
        for _ in range(2)
    ]

    assert replies[1] == "No change: the color legend on 'Sheet 1' is already shown."
    assert len(_legend_cards(path, "color")) == 1


def test_hiding_a_hidden_legend_is_a_normal_reply(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        modify_legend,
        ModifyLegendInput,
        file_path=str(path),
        worksheet_name="Sheet 1",
        mark_property="color",
        visible=False,
    )

    assert reply == "No change: the color legend on 'Sheet 1' is already hidden."


# Sales with a text connection whose raw column Segment has no datasource <column>
_RAW_SEGMENT_TWB = BASE_TWB.replace(
    "<datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>",
    "<datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>"
    "<connection class='textscan' directory='.' filename='a.csv'>"
    "<relation name='a.csv' table='[a#csv]' type='table'><columns>"
    "<column datatype='string' name='Segment' ordinal='0'/>"
    "</columns></relation></connection>",
)


def test_raw_connection_column_gets_one_clean_dependency(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
) -> None:
    """A field only in the connection is placed, with one bracketed dependency column."""
    path = write_twb(_RAW_SEGMENT_TWB)
    for mark_property in ("detail", "color"):
        run_tool(
            add_mark_property,
            AddMarkPropertyInput,
            file_path=str(path),
            worksheet_name="Sheet 2",
            mark_property=mark_property,
            field_name="Segment",
        )

    sheet = _sheet_2(path)
    columns = sheet.findall(
        "table/view/datasource-dependencies/column[@name='[Segment]']"
    )
    assert len(columns) == 1
    assert (columns[0].get("role"), columns[0].get("ordinal")) == ("dimension", None)
    assert not sheet.findall(".//datasource-dependencies/column[@name='Segment']")
    assert sheet.find("table/panes/pane/encodings/lod") is not None
    assert schema_errors(path) == []
