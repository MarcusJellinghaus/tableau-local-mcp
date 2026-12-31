"""modify_dashboard_item.

How the dashboard is found, which inputs are refused, and the changes of an item's
URL and background colour.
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
    _modify,
    _xml,
    _zone,
)
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp.tools.dashboard_item_modify import ModifyDashboardItemInput


@pytest.fixture
def path(write_twb: WriteTwb) -> Path:
    """BASE_TWB: dashboard Dash with a column (id 3) of a title (4) and Sheet 1 (5)."""
    return write_twb(BASE_TWB)


def test_modify_finds_the_dashboard_in_another_case(
    path: Path, run_tool: RunTool
) -> None:
    reply = _modify(run_tool, path, dashboard_name="DASH", item_id="5", h=50000)

    assert reply.startswith("Changed item 5 on 'Dash'."), reply


def test_modify_on_a_missing_dashboard_lists_the_dashboards(
    path: Path, run_tool: RunTool
) -> None:
    before = _xml(path)

    with pytest.raises(
        ToolFailure, match=r"^Dashboard 'Nope' not found\. Available: Dash$"
    ):
        _modify(run_tool, path, dashboard_name="Nope", item_id="5", h=50000)
    assert _xml(path) == before


@pytest.mark.parametrize("name", ["zone_id", "zone_name"])
def test_modify_refuses_an_unknown_input(name: str) -> None:
    with pytest.raises(ValidationError, match=name):
        ModifyDashboardItemInput.model_validate(
            {"file_path": "a.twb", "dashboard_name": "Dash", name: "5"}
        )


_BACKGROUND = "zone-style/format[@attr='background-color']"

# One item of each kind, all in the column (id 3) of dashboard D
_ITEMS = (
    "<zone id='10' type-v2='text' h='1' w='1' x='0' y='0'>"
    "<formatted-text><run>Note</run></formatted-text></zone>"
    "<zone id='11' type-v2='title' h='1' w='1' x='0' y='0'/>"
    "<zone id='12' type-v2='empty' h='1' w='1' x='0' y='0'/>"
    "<zone id='13' type-v2='bitmap' param='a.png' image-file-url='a.png'"
    " url='https://example.com/link' h='1' w='1' x='0' y='0'>"
    "<zone-style>"
    "<format attr='border-style' value='solid'/>"
    "<format attr='margin' value='4'/>"
    "</zone-style></zone>"
    "<zone id='14' type-v2='web' url='https://example.com' h='1' w='1' x='0' y='0'/>"
    "<zone id='15' name='Sheet 1' h='1' w='1' x='0' y='0'/>"
    "<zone id='16' type-v2='layout-flow' param='horz' h='1' w='1' x='0' y='0'/>"
    "<zone id='17' type-v2='dashboard-object' h='1' w='1' x='0' y='0'/>"
)
_KIND_IDS = {"text": "10", "title": "11", "blank": "12", "image": "13", "web": "14"}

_BOARD = (
    "<workbook><worksheets><worksheet name='Sheet 1'/></worksheets>"
    "<dashboards><dashboard name='D'><zones>"
    "<zone id='2' type-v2='layout-basic' h='100000' w='100000' x='0' y='0'>"
    "<zone id='3' type-v2='layout-flow' param='vert' h='100000' w='100000'"
    f" x='0' y='0'>{_ITEMS}</zone></zone></zones>{{devices}}"
    "</dashboard></dashboards></workbook>"
)


@pytest.fixture
def board(write_twb: WriteTwb) -> Path:
    """Dashboard D with one item of each kind."""
    return write_twb(_BOARD.format(devices=""))


def _background(zone: etree._Element) -> str | None:
    fmt = zone.find(_BACKGROUND)
    return None if fmt is None else fmt.get("value")


@pytest.mark.parametrize(
    ("url", "address"),
    [
        ("Image/b.png", {"param": "Image/b.png"}),
        ("/Users/a/b.png", {"param": "/Users/a/b.png"}),
        ("C:\\a\\b.png", {"param": "C:\\a\\b.png"}),
        (
            "https://example.com/b.png",
            {
                "param": "https://example.com/b.png",
                "image-file-url": "https://example.com/b.png",
            },
        ),
    ],
)
def test_url_of_an_image_changes_the_image_and_keeps_the_link(
    board: Path, run_tool: RunTool, url: str, address: dict[str, str]
) -> None:
    """Tableau leaves an image empty whose image-file-url is a file path."""
    others = _attrs(board, "13")
    del others["param"], others["image-file-url"]

    reply = _change(run_tool, board, "13", url=url)

    assert reply == "Changed item 13 on 'D'."
    assert _attrs(board, "13") == {**others, **address}
    assert others["url"] == "https://example.com/link"


def test_url_of_a_web_item(board: Path, run_tool: RunTool) -> None:
    attrs = _attrs(board, "14")

    _change(run_tool, board, "14", url="https://example.org")

    assert _attrs(board, "14") == {**attrs, "url": "https://example.org"}


@pytest.mark.parametrize("kind", list(_KIND_IDS))
def test_background_color_is_set_replaced_and_removed(
    board: Path, run_tool: RunTool, kind: str
) -> None:
    item_id = _KIND_IDS[kind]
    attrs = _attrs(board, item_id)

    for value in ("#112233", "#445566"):
        _change(run_tool, board, item_id, background_color=value)
        zone = _zone(board, item_id)
        assert _background(zone) == value
        assert len(zone.findall(_BACKGROUND)) == 1
        assert len(zone.findall("zone-style")) == 1
        assert zone[-1].tag == "zone-style"

    _change(run_tool, board, item_id, background_color="none")

    zone = _zone(board, item_id)
    assert _background(zone) is None
    assert _attrs(board, item_id) == attrs


@pytest.mark.parametrize("kind", list(_KIND_IDS))
def test_removing_a_missing_background_is_no_error(
    board: Path, run_tool: RunTool, kind: str
) -> None:
    before = _xml(board)

    reply = _change(run_tool, board, _KIND_IDS[kind], background_color="none")

    assert reply.startswith("Changed item"), reply
    assert _xml(board) == before


def test_other_formats_of_the_style_stay(board: Path, run_tool: RunTool) -> None:
    def others() -> list[tuple[str | None, str | None]]:
        return [
            (f.get("attr"), f.get("value"))
            for f in _zone(board, "13").findall("zone-style/format")
            if f.get("attr") != "background-color"
        ]

    before = others()

    _change(run_tool, board, "13", background_color="#112233")
    assert others() == before
    _change(run_tool, board, "13", background_color="none")
    assert others() == before


_WRONG_KINDS = [
    ("10", "text", "url"),
    ("11", "title", "url"),
    ("12", "blank", "url"),
    ("15", "worksheet", "url"),
    ("15", "worksheet", "background_color"),
    ("3", "vertical_container", "url"),
    ("16", "horizontal_container", "background_color"),
    ("2", "container", "url"),
    ("2", "container", "background_color"),
    ("17", "dashboard-object", "url"),
    ("17", "dashboard-object", "background_color"),
]


@pytest.mark.parametrize(("item_id", "kind", "name"), _WRONG_KINDS)
def test_an_input_the_item_type_does_not_take_is_refused(
    board: Path, run_tool: RunTool, item_id: str, kind: str, name: str
) -> None:
    before = _xml(board)

    with pytest.raises(ToolFailure) as info:
        _change(run_tool, board, item_id, **{name: "#112233"})

    assert (
        str(info.value) == f"Item {item_id} has the type '{kind}' and takes no {name}."
    )
    assert _xml(board) == before


@pytest.mark.parametrize("item_id", ["13", "14"])
@pytest.mark.parametrize("url", ["", "   "])
def test_an_empty_url_is_refused(
    board: Path, run_tool: RunTool, item_id: str, url: str
) -> None:
    before = _xml(board)

    with pytest.raises(ToolFailure, match="remove_dashboard_item"):
        _change(run_tool, board, item_id, url=url)

    assert _xml(board) == before


@pytest.mark.parametrize("value", ["", "red", "None"])
def test_a_wrong_background_color_is_refused(
    board: Path, run_tool: RunTool, value: str
) -> None:
    before = _xml(board)

    with pytest.raises(ToolFailure, match="must be #RRGGBB"):
        _change(run_tool, board, "12", background_color=value)

    assert _xml(board) == before


def test_an_item_of_another_type_can_still_be_moved(
    board: Path, run_tool: RunTool
) -> None:
    _change(run_tool, board, "17", h=20000)

    assert _zone(board, "17").get("h") == "20000"


def test_move_and_change_in_one_call(board: Path, run_tool: RunTool) -> None:
    _change(run_tool, board, "12", h=20000, background_color="#112233")

    zone = _zone(board, "12")
    assert zone.get("h") == "20000"
    assert _background(zone) == "#112233"


def test_a_content_change_in_a_container_needs_no_size(
    board: Path, run_tool: RunTool
) -> None:
    attrs = _attrs(board, "12")

    reply = _change(run_tool, board, "12", background_color="#112233")

    assert reply == "Changed item 12 on 'D'."
    assert _attrs(board, "12") == attrs


@pytest.mark.parametrize(
    ("devices", "note"),
    [
        pytest.param(
            _devices(_device("Phone", "<zone id='12' type-v2='empty'/>")),
            " Not changed: the copy of item 12 in the Phone device layout.",
            id="one",
        ),
        pytest.param(
            _devices(
                _device("Phone", "<zone id='12' type-v2='empty'/>"),
                _device("Tablet", "<zone id='12' type-v2='empty'/>"),
            ),
            " Not changed: the copy of item 12 in the Phone and Tablet device layout.",
            id="two",
        ),
        pytest.param(
            _devices(
                _device(
                    "Phone",
                    "<zone id='12' type-v2='text'/><zone id='99' type-v2='empty'/>",
                )
            ),
            "",
            id="no_match",
        ),
    ],
)
def test_the_reply_names_the_device_copy_left_unchanged(
    write_twb: WriteTwb, run_tool: RunTool, devices: str, note: str
) -> None:
    path = write_twb(_BOARD.format(devices=devices))

    reply = _change(run_tool, path, "12", background_color="#112233")

    assert reply == f"Changed item 12 on 'D'.{note}"


@pytest.mark.parametrize(
    ("fields", "noted"),
    [({"h": 20000}, False), ({"background_color": "#112233"}, True)],
    ids=["move", "background"],
)
def test_the_device_note_of_a_title(
    write_twb: WriteTwb, run_tool: RunTool, fields: dict[str, Any], noted: bool
) -> None:
    devices = _devices(_device("Phone", "<zone id='11' type-v2='title'/>"))
    path = write_twb(_BOARD.format(devices=devices))

    reply = _change(run_tool, path, "11", **fields)

    assert ("Not changed" in reply) is noted, reply


def test_text_on_a_title_names_modify_dashboard(board: Path, run_tool: RunTool) -> None:
    before = _xml(board)

    with pytest.raises(ToolFailure) as info:
        _change(run_tool, board, "11", text="New")

    assert str(info.value) == (
        "The title's text is changed with modify_dashboard (title). That resets its"
        " font size and colour; set them again here."
    )
    assert _xml(board) == before


@pytest.mark.parametrize(
    ("item_id", "kind", "name"),
    [
        *[
            (item_id, kind, "text")
            for item_id, kind in [
                ("12", "blank"),
                ("13", "image"),
                ("14", "web"),
                ("15", "worksheet"),
                ("3", "vertical_container"),
                ("17", "dashboard-object"),
            ]
        ],
        *[
            (item_id, kind, name)
            for name in ("font_size", "font_color")
            for item_id, kind in [
                ("12", "blank"),
                ("13", "image"),
                ("14", "web"),
                ("15", "worksheet"),
                ("16", "horizontal_container"),
                ("17", "dashboard-object"),
            ]
        ],
    ],
)
def test_text_and_font_inputs_the_item_type_does_not_take_are_refused(
    board: Path, run_tool: RunTool, item_id: str, kind: str, name: str
) -> None:
    before = _xml(board)

    with pytest.raises(ToolFailure) as info:
        _change(run_tool, board, item_id, **{name: "12"})

    assert (
        str(info.value) == f"Item {item_id} has the type '{kind}' and takes no {name}."
    )
    assert _xml(board) == before


@pytest.mark.parametrize("text", ["", "   ", "<b></b>", "<i> </i>"])
def test_a_text_without_visible_characters_is_refused(
    board: Path, run_tool: RunTool, text: str
) -> None:
    before = _xml(board)

    with pytest.raises(ToolFailure, match="remove_dashboard_item"):
        _change(run_tool, board, "10", text=text)

    assert _xml(board) == before


@pytest.mark.parametrize("item_id", ["10", "11"])
@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"font_size": ""}, "whole number of points"),
        ({"font_size": "0"}, "whole number of points"),
        ({"font_size": "1.5"}, "whole number of points"),
        ({"font_color": "red"}, "must be #RRGGBB"),
        ({"font_color": ""}, "must be #RRGGBB"),
    ],
)
def test_a_wrong_font_size_or_colour_is_refused(
    board: Path,
    run_tool: RunTool,
    item_id: str,
    fields: dict[str, str],
    message: str,
) -> None:
    before = _xml(board)

    with pytest.raises(ToolFailure, match=message):
        _change(run_tool, board, item_id, **fields)

    assert _xml(board) == before
