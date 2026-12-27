"""tableau_remove_parameter: a parameter in use is refused, an unused one goes clean."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from removal_samples import (
    MARKS_CARD,
    PARAMETER,
    PARAMETER_CONTROL,
    THRESHOLD_COPY,
    calc,
    edits,
    in_parameters,
    in_sales,
    in_window_1,
    on_phone,
    replace_once,
    sheet_1_parameter_deps,
    threshold_in_story,
    without_threshold,
)
from schema_cases.schema_case import BASE_TWB, parameter_copies

from tableau_local_mcp import state
from tableau_local_mcp.tools import parameters
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]

_PARSER = etree.XMLParser(remove_blank_text=True)

# A parameter Rate beside Threshold, and a calculated field Net of Sales that uses it
_RATE = (
    "<column caption='Rate' datatype='real' name='[Parameter 2]' "
    "param-domain-type='any' role='measure' type='quantitative' value='0.5'>"
    "<calculation class='tableau' formula='0.5' /></column>"
)
_NET_BY_RATE = calc("Net", "[Net]", "[Amount] * [Parameters].[Parameter 2]")

# The copies of Threshold in the dependencies of sheets, dashboards and datasources
_COPIES = ".//datasource-dependencies[@datasource='Parameters']/*"

_REPLY = "Removed parameter 'Threshold'."


def _root(path: Path) -> etree._Element:
    root: etree._Element = state.context.workbooks[_check_path(str(path))].getroot()
    return root


def _cached(path: Path) -> bytes:
    """Return the cached workbook's XML without the whitespace between elements."""
    return etree.tostring(etree.fromstring(etree.tostring(_root(path)), _PARSER))


def _remove(run_tool: RunTool, path: Path, param_name: str = "Threshold") -> str:
    return run_tool(
        parameters.tableau_remove_parameter,
        parameters.RemoveParameterInput,
        filepath=str(path),
        param_name=param_name,
    )


def _refusal(run_tool: RunTool, path: Path, param_name: str) -> str:
    """Return the refusal and check that the cached workbook stayed as it was."""
    _parse_workbook(str(path))
    before = _cached(path)
    with pytest.raises(ToolFailure) as info:
        _remove(run_tool, path, param_name)
    assert _cached(path) == before
    return str(info.value)


def test_parameter_in_a_formula_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(edits(in_parameters(_RATE), in_sales(_NET_BY_RATE))(BASE_TWB))

    text = _refusal(run_tool, path, "Rate")

    assert text.splitlines() == [
        "Can't remove 'Rate': first remove it from formula 'Net'.",
        "Replace it in the formulas with a fixed value through "
        "tableau_modify_calculated_field, or remove the fields that use it.",
    ]


def test_parameter_control_in_the_phone_layout_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(on_phone(PARAMETER_CONTROL)(BASE_TWB))

    text = _refusal(run_tool, path, "Threshold")

    assert "no tool can change it" in text, text


def test_unused_parameter_goes_with_its_copies_and_cards(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    card = in_window_1(
        MARKS_CARD, f"{MARKS_CARD}<card param='{PARAMETER}' type='parameter' />"
    )
    path = write_twb(card(parameter_copies(BASE_TWB)))

    reply = _remove(run_tool, path)

    assert reply == _REPLY
    root = _root(path)
    assert root.findall(_COPIES) == []
    assert root.findall(".//windows//card[@param]") == []
    assert root.find(".//column[@caption='Decoy']") is not None


def test_leftover_copy_goes(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(sheet_1_parameter_deps(THRESHOLD_COPY)(BASE_TWB))

    assert _remove(run_tool, path) == _REPLY

    assert _root(path).findall(_COPIES) == []


def test_parameter_only_in_story_point_values_is_removed_and_the_values_stay(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(threshold_in_story(BASE_TWB))
    _parse_workbook(str(path))
    point = _root(path).find(".//story-point")
    assert point is not None
    before = etree.tostring(point)

    assert _remove(run_tool, path) == _REPLY

    root = _root(path)
    assert root.find("./datasources/datasource[@name='Parameters']/column") is None
    point = root.find(".//story-point")
    assert point is not None
    assert etree.tostring(point) == before


def test_last_parameter_leaves_the_parameters_datasource(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    assert _remove(run_tool, path) == _REPLY

    params_ds = _root(path).find("./datasources/datasource[@name='Parameters']")
    assert params_ds is not None
    assert params_ds.find("column") is None


# Net of Sales that uses [Parameter 1]
_NET_BY_PARAMETER_1 = calc("Net", "[Net]", f"[Amount] * {PARAMETER}")


def test_new_parameter_does_not_take_over_a_formula_of_a_removed_one(
    write_twb: WriteTwb, run_tool: RunTool, tmp_path: Path
) -> None:
    rate = replace_once("<column caption='Threshold'", "<column caption='Rate'")
    used = write_twb(edits(rate, in_sales(_NET_BY_PARAMETER_1))(BASE_TWB))

    # Rate, [Parameter 1], is in Net's formula: removing it is refused
    assert _refusal(run_tool, used, "Rate").startswith(
        "Can't remove 'Rate': first remove it from formula 'Net'."
    )

    # A workbook whose formula still names [Parameter 1], but no parameter is left
    orphan = tmp_path / "orphan.twb"
    orphan.write_text(
        edits(without_threshold, in_sales(_NET_BY_PARAMETER_1))(BASE_TWB),
        encoding="utf-8",
    )
    reply = run_tool(
        parameters.tableau_add_parameter,
        parameters.AddParameterInput,
        filepath=str(orphan),
        param_name="Threshold",
        current_value="5",
    )

    assert reply == "Added parameter 'Threshold' ([Parameter 2]).", reply
    root = _root(orphan)
    added = root.find(".//datasource[@name='Parameters']/column[@caption='Threshold']")
    assert added is not None and added.get("name") == "[Parameter 2]"
    net = root.find(".//datasource[@name='federated.sales']/column[@name='[Net]']")
    assert net is not None
    formula = net.find("calculation")
    assert formula is not None and formula.get("formula") == f"[Amount] * {PARAMETER}"
