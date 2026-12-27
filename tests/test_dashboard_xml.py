"""Shared helpers of dashboard_xml: colour and size checks, filter zone removal."""

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.dashboard_xml import (
    _check_color,
    _check_dashboard_size,
    _remove_board_zones,
)


def test_removing_the_free_filter_card_of_a_row_repairs_the_row() -> None:
    root = etree.fromstring(
        "<workbook><dashboards><dashboard name='D'><zones>"
        "<zone id='1' type-v2='layout-flow' param='horz'>"
        "<zone id='2' name='S' is-fixed='true' fixed-size='900'/>"
        "<zone id='3' name='S' type-v2='filter' param='[ds].[none:Region:nk]'/>"
        "</zone></zones></dashboard></dashboards>"
        "<windows><window class='dashboard' name='D'><active/></window></windows>"
        "</workbook>"
    )
    labels, notes = _remove_board_zones(
        root, "filter", "[ds].[none:Region:nk]", name="S"
    )
    assert labels == ["dashboard 'D'"]
    assert notes == ["Fit on dashboard 'D': 'S' Fit Width."]
    sheet = root.find(".//zone[@id='2']")
    assert sheet is not None
    assert (sheet.get("is-fixed"), sheet.get("fixed-size")) == (None, None)
    assert root.find(".//zone[@id='3']") is None
    zoom = root.find(".//viewpoint[@name='S']/zoom")
    assert zoom is not None and zoom.get("type") == "fit-width"


@pytest.mark.parametrize("value", [None, 1, 2147483647])
def test_dashboard_size_none_and_limits_pass(value: int | None) -> None:
    _check_dashboard_size("width", value)


@pytest.mark.parametrize("value", [0, 2147483648])
def test_dashboard_size_outside_the_range_fails(value: int) -> None:
    with pytest.raises(ToolFailure) as info:
        _check_dashboard_size("width", value)
    assert str(info.value) == f"width is {value}; it must be 1 to 2147483647."


@pytest.mark.parametrize("value", ["#FF0000", "#ff00aa"])
def test_rrggbb_passes_with_and_without_alpha(value: str) -> None:
    assert _check_color(value) == value
    assert _check_color(value, alpha=True) == value


def test_aarrggbb_passes_only_with_alpha() -> None:
    assert _check_color("#00000000", alpha=True) == "#00000000"
    with pytest.raises(ToolFailure, match=r"must be #RRGGBB, such as '#FF0000'"):
        _check_color("#00000000")


@pytest.mark.parametrize("value", ["zz", "red", "#EEE", "#1234567", "#GGGGGG"])
@pytest.mark.parametrize("alpha", [False, True])
def test_other_values_fail(value: str, alpha: bool) -> None:
    with pytest.raises(ToolFailure, match=f"Color '{value}' must be #RRGGBB"):
        _check_color(value, alpha=alpha)


def test_alpha_message_names_both_forms() -> None:
    with pytest.raises(ToolFailure) as info:
        _check_color("red", alpha=True)
    assert str(info.value) == (
        "Color 'red' must be #RRGGBB or #AARRGGBB, such as '#FF0000'."
    )
