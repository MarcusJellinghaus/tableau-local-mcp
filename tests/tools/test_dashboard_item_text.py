"""modify_dashboard_item changing the text and fonts of text and title items.

Which settings of the old text a new one keeps, what a font input alone changes and
where a title's font is written.
"""

from pathlib import Path
from typing import Any

import pytest
from dashboard_item_helpers import (
    RunTool,
    WriteTwb,
    _attrs,
    _change,
    _device,
    _devices,
    _zone,
)
from lxml import etree

from tableau_local_mcp.workbook_io import _parse_workbook

# What every run of a part of the old text shares, and what only one part has
_SHARED = {
    "bold": "true",
    "fontalignment": "1",
    "fontcolor": "#112233",
    "fontname": "Arial",
    "fontsize": "14",
}
_SHARED_XML = " ".join(f"{k}='{v}'" for k, v in _SHARED.items())
_OLD_TEXT = (
    "<zone id='10' type-v2='text' h='20000' w='30000' x='10' y='20'>"
    "<formatted-text>"
    f"<run {_SHARED_XML} italic='true'>Old</run>"
    "<run>Æ\n</run>"
    f"<run {_SHARED_XML} underline='true'>note</run>"
    "</formatted-text>"
    "<zone-style><format attr='margin' value='4'/></zone-style></zone>"
)


def _text_board(write_twb: WriteTwb, zone: str = _OLD_TEXT, devices: str = "") -> Path:
    """Dashboard D with one text item (id 10)."""
    return write_twb(
        "<workbook><worksheets/><dashboards><dashboard name='D'>"
        f"<zones>{zone}</zones>{devices}</dashboard></dashboards></workbook>"
    )


def _runs(parent: etree._Element) -> list[tuple[str | None, dict[str, str]]]:
    return [
        (run.text, {str(k): str(v) for k, v in run.items()})
        for run in parent.findall("formatted-text/run")
    ]


def test_new_text_keeps_the_settings_the_whole_old_text_shares(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = _text_board(write_twb)
    attrs = _attrs(path, "10")

    reply = _change(run_tool, path, "10", text="Preliminary numbers")

    zone = _zone(path, "10")
    assert _runs(zone) == [("Preliminary numbers", _SHARED)]
    assert [child.tag for child in zone] == ["formatted-text", "zone-style"]
    assert _attrs(path, "10") == attrs
    assert reply == (
        "Changed item 10 on 'D'. Not kept, because only part of the old text had"
        " it: italic, underline."
    )


@pytest.mark.parametrize(
    ("name", "attr", "value"),
    [("font_size", "fontsize", "20"), ("font_color", "fontcolor", "#445566")],
)
def test_a_font_input_wins_over_the_old_setting(
    write_twb: WriteTwb, run_tool: RunTool, name: str, attr: str, value: str
) -> None:
    path = _text_board(write_twb)

    _change(run_tool, path, "10", text="New", **{name: value})

    assert _runs(_zone(path, "10")) == [("New", {**_SHARED, attr: value})]


def test_a_given_font_input_is_not_reported_as_dropped(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = _text_board(
        write_twb,
        "<zone id='10' type-v2='text'><formatted-text><run fontsize='12'>a</run>"
        "<run>b</run></formatted-text></zone>",
    )

    reply = _change(run_tool, path, "10", text="New", font_size="20")

    assert reply == "Changed item 10 on 'D'."


def test_tags_in_the_new_text_add_to_the_kept_settings(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = _text_board(write_twb)

    _change(run_tool, path, "10", text="a <i>b</i>")

    assert _runs(_zone(path, "10")) == [
        ("a ", _SHARED),
        ("b", {**_SHARED, "italic": "true"}),
    ]


@pytest.mark.parametrize("old", ["", "<formatted-text><run>Æ\n</run></formatted-text>"])
def test_new_text_on_an_item_without_old_text(
    write_twb: WriteTwb, run_tool: RunTool, old: str
) -> None:
    path = _text_board(write_twb, f"<zone id='10' type-v2='text'>{old}</zone>")

    reply = _change(run_tool, path, "10", text="New")

    assert _runs(_zone(path, "10")) == [("New", {})]
    assert len(_zone(path, "10")) == 1
    assert reply == "Changed item 10 on 'D'."


def test_a_font_input_alone_leaves_the_text_and_its_parts(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = _text_board(write_twb)
    before = _runs(_zone(path, "10"))

    _change(run_tool, path, "10", font_size="20", font_color="#445566")

    font = {"fontsize": "20", "fontcolor": "#445566"}
    assert _runs(_zone(path, "10")) == [(text, {**a, **font}) for text, a in before]


def _title_runs(path: Path) -> list[tuple[str | None, dict[str, str]]]:
    title = _parse_workbook(str(path)).getroot().find(".//layout-options/title")
    assert title is not None
    return _runs(title)


def _titled_board(write_twb: WriteTwb, title: str, devices: str = "") -> Path:
    """Dashboard D with a title item (id 11) and ``title`` as its layout options."""
    return write_twb(
        f"<workbook><worksheets/><dashboards><dashboard name='D'>{title}"
        "<zones><zone id='11' type-v2='title'/></zones>"
        f"{devices}</dashboard></dashboards></workbook>"
    )


def test_font_of_a_title_with_own_text(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = _titled_board(
        write_twb,
        "<layout-options><title><formatted-text><run bold='true'>Sales</run>"
        "</formatted-text></title></layout-options>",
    )

    _change(run_tool, path, "11", font_size="20")

    assert _title_runs(path) == [("Sales", {"bold": "true", "fontsize": "20"})]


def test_font_of_a_title_without_own_text_keeps_the_sheet_name(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = _titled_board(write_twb, "")

    _change(run_tool, path, "11", font_color="#445566")

    assert _title_runs(path) == [("<Sheet Name>", {"fontcolor": "#445566"})]


@pytest.mark.parametrize("fields", [{"text": "New"}, {"font_size": "20"}])
def test_the_device_note_of_a_text(
    write_twb: WriteTwb, run_tool: RunTool, fields: dict[str, Any]
) -> None:
    devices = _devices(_device("Phone", "<zone id='10' type-v2='text'/>"))
    path = _text_board(write_twb, devices=devices)

    reply = _change(run_tool, path, "10", **fields)

    assert "Not changed: the copy of item 10" in reply, reply


def test_a_title_font_change_has_no_device_note(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    devices = _devices(_device("Phone", "<zone id='11' type-v2='title'/>"))
    path = _titled_board(write_twb, "", devices)

    reply = _change(run_tool, path, "11", font_size="20")

    assert reply == "Changed item 11 on 'D'."
