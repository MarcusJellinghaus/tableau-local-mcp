"""Shared helpers of dashboard_xml: colour and size checks, zone reader and formatter."""

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.dashboard_xml import (
    DashboardLayout,
    Zone,
    _check_color,
    _check_dashboard_size,
    _field_caption,
    _format_dashboard_overview,
    _format_zone_block,
    _read_dashboard,
    _size_text,
)

_DATASOURCES = """
<datasources>
  <datasource name='Parameters'>
    <column caption='Top N' name='[Parameter 1]' role='measure' type='quantitative'/>
  </datasource>
  <datasource name='federated.x'>
    <column name='[Number of Records]' role='measure' type='quantitative'/>
    <column name='[Region]' role='dimension' type='nominal'/>
  </datasource>
</datasources>
"""


def _layout(dashboard: str) -> DashboardLayout:
    """Parse a workbook holding the test datasources and ``dashboard``, then read it."""
    root = etree.fromstring(
        f"<workbook>{_DATASOURCES}<dashboards>{dashboard}</dashboards></workbook>"
    )
    db = root.find("./dashboards/dashboard")
    assert db is not None
    return _read_dashboard(root, db)


def test_nested_zones_keep_depth_and_document_order() -> None:
    layout = _layout(
        "<dashboard name='D'><zones>"
        "<zone id='1' type-v2='layout-basic' x='0' y='0' w='100000' h='100000'>"
        "<zone id='2' type-v2='layout-flow' param='vert' x='0' y='0' w='50' h='60'>"
        "<zone id='3' name='Sheet 1' x='1' y='2' w='3' h='4'/>"
        "</zone>"
        "<zone id='4' name='Sheet 2' x='5' y='6' w='7' h='8'/>"
        "</zone>"
        "</zones></dashboard>"
    )
    assert [(z.depth, z.zone_id, z.kind) for z in layout.zones] == [
        (0, "1", "container"),
        (1, "2", "vert"),
        (2, "3", "worksheet"),
        (1, "4", "worksheet"),
    ]
    assert layout.zones[2] == Zone(
        depth=2,
        zone_id="3",
        kind="worksheet",
        name="Sheet 1",
        x="1",
        y="2",
        w="3",
        h="4",
        hidden=False,
    )
    assert layout.name == "D"
    assert not layout.is_pixels
    assert not layout.is_story
    assert layout.device_layouts == []


def test_missing_values_are_question_marks_and_missing_zones_give_none() -> None:
    assert _layout("<dashboard name='D'/>").zones == []
    zone = _layout("<dashboard name='D'><zones><zone/></zones></dashboard>").zones[0]
    assert (zone.zone_id, zone.kind, zone.name) == ("?", "?", "")
    assert (zone.x, zone.y, zone.w, zone.h) == ("?", "?", "?", "?")


def test_filter_zone_names_its_field_and_sheet() -> None:
    layout = _layout(
        "<dashboard name='D'><zones>"
        "<zone id='5' type-v2='filter' name='Sheet 1'"
        " param='[federated.x].[none:Region:nk]' x='0' y='0' w='1' h='1'/>"
        "<zone id='6' name='Sheet 1' x='0' y='0' w='1' h='1'/>"
        "<zone id='7' type-v2='filter' name='Sheet 1'"
        " param='[federated.x].[none:Missing:nk]' x='0' y='0' w='1' h='1'/>"
        "</zones></dashboard>"
    )
    assert [(z.kind, z.name) for z in layout.zones] == [
        ("filter", "Region of Sheet 1"),
        ("worksheet", "Sheet 1"),
        ("filter", "[federated.x].[none:Missing:nk] of Sheet 1"),
    ]


def test_field_caption_without_derivation_returns_the_ref() -> None:
    root = etree.fromstring(f"<workbook>{_DATASOURCES}</workbook>")
    assert _field_caption(root, "[federated.x].[:Measure Names]") == (
        "[federated.x].[:Measure Names]"
    )


def test_field_caption_of_parameter_and_unknown_datasource() -> None:
    root = etree.fromstring(f"<workbook>{_DATASOURCES}</workbook>")
    assert _field_caption(root, "[Parameters].[Parameter 1]") == "Top N"
    assert (
        _field_caption(root, "[other].[none:Region:nk]") == "[other].[none:Region:nk]"
    )


def test_parameter_control_shows_the_parameter_caption() -> None:
    layout = _layout(
        "<dashboard name='D'><zones>"
        "<zone id='1' type-v2='paramctrl' param='[Parameters].[Parameter 1]'"
        " x='0' y='0' w='1' h='1'/>"
        "</zones></dashboard>"
    )
    assert (layout.zones[0].kind, layout.zones[0].name) == ("parameter", "Top N")


def test_legend_unknown_kind_and_older_type_attribute() -> None:
    layout = _layout(
        "<dashboard name='D'><zones>"
        "<zone id='1' type-v2='color' name='Sheet 1' x='0' y='0' w='1' h='1'/>"
        "<zone id='2' type-v2='mystery' name='Odd' x='0' y='0' w='1' h='1'/>"
        "<zone id='3' type='empty' x='0' y='0' w='1' h='1'/>"
        "</zones></dashboard>"
    )
    assert [(z.kind, z.name) for z in layout.zones] == [
        ("color-legend", "Sheet 1"),
        ("mystery", "Odd"),
        ("blank", ""),
    ]


def test_title_name_comes_from_the_layout_options() -> None:
    with_text = _layout(
        "<dashboard name='D'><layout-options><title><formatted-text>"
        "<run bold='true'>My </run><run>heading</run>"
        "</formatted-text></title></layout-options><zones>"
        "<zone id='1' type-v2='title' x='0' y='0' w='1' h='1'/>"
        "</zones></dashboard>"
    )
    without_text = _layout(
        "<dashboard name='D'><zones>"
        "<zone id='1' type-v2='title' x='0' y='0' w='1' h='1'/>"
        "</zones></dashboard>"
    )
    assert with_text.zones[0].name == "My heading"
    assert without_text.zones[0].name == ""


def test_text_zone_joins_lines_with_one_space() -> None:
    layout = _layout(
        "<dashboard name='D'><zones>"
        "<zone id='1' type-v2='text' x='0' y='0' w='1' h='1'><formatted-text>"
        "<run> First&#198;\nsecond</run><run>\nthird </run>"
        "</formatted-text></zone>"
        "</zones></dashboard>"
    )
    assert layout.zones[0].name == "First second third"


def test_image_and_web_names_are_their_urls() -> None:
    layout = _layout(
        "<dashboard name='D'><zones>"
        "<zone id='1' type-v2='bitmap' param='logo.png' x='0' y='0' w='1' h='1'/>"
        "<zone id='2' type-v2='bitmap' image-file-url='file.png' param='logo.png'"
        " x='0' y='0' w='1' h='1'/>"
        "<zone id='3' type-v2='web' url='https://example.com' x='0' y='0' w='1' h='1'/>"
        "<zone id='4' type-v2='web' x='0' y='0' w='1' h='1'/>"
        "</zones></dashboard>"
    )
    assert [z.name for z in layout.zones] == [
        "logo.png",
        "file.png",
        "https://example.com",
        "",
    ]


@pytest.mark.parametrize(
    ("attrs", "hidden"),
    [
        ("hidden='true'", True),
        ("hidden-by-user='1'", True),
        ("hidden='false'", False),
        ("", False),
    ],
)
def test_hidden_flags(attrs: str, hidden: bool) -> None:
    layout = _layout(
        f"<dashboard name='D'><zones><zone id='1' name='S' {attrs}/></zones></dashboard>"
    )
    assert layout.zones[0].hidden is hidden


def test_device_layout_zones_are_only_counted() -> None:
    layout = _layout(
        "<dashboard name='D'><devicelayouts>"
        "<devicelayout name='Phone'><zones>"
        "<zone id='10' type-v2='layout-basic'><zone id='11' name='Sheet 1'/></zone>"
        "</zones></devicelayout>"
        "<devicelayout name='Tablet'><zones/></devicelayout>"
        "<devicelayout name='Empty'/>"
        "</devicelayouts><zones><zone id='1' name='Sheet 1'/></zones></dashboard>"
    )
    assert [z.zone_id for z in layout.zones] == ["1"]
    assert layout.device_layouts == [("Phone", 2)]


def test_pixels_and_story() -> None:
    layout = _layout(
        "<dashboard name='Story 1' type='storyboard'><zones is-pixels='true'>"
        "<zone id='1' name='S'/></zones></dashboard>"
    )
    assert layout.is_pixels
    assert layout.is_story


@pytest.mark.parametrize(
    ("size", "text"),
    [
        (None, "automatic"),
        ("<size sizing-mode='automatic'/>", "automatic"),
        (
            "<size sizing-mode='fixed' minwidth='1200' maxwidth='1200'"
            " minheight='900' maxheight='900'/>",
            "1200×900",
        ),
        (
            "<size sizing-mode='range' minwidth='500' maxwidth='1000'/>",
            "500-1000 × any",
        ),
        ("<size sizing-mode='range' minwidth='500'/>", "500+ × any"),
        ("<size sizing-mode='range' maxheight='1000'/>", "any × up to 1000"),
        (
            "<size sizing-mode='range' minwidth='800' maxwidth='800'"
            " minheight='600' maxheight='600'/>",
            "800×600",
        ),
    ],
)
def test_size_text(size: str | None, text: str) -> None:
    element = etree.fromstring(size) if size is not None else None
    assert _size_text(element) == text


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


def _zone(
    depth: int,
    zone_id: str,
    kind: str,
    name: str = "",
    pos: tuple[str, str, str, str] = ("0", "0", "100000", "100000"),
    hidden: bool = False,
) -> Zone:
    """Build a zone at ``pos`` (x, y, w, h)."""
    x, y, w, h = pos
    return Zone(depth, zone_id, kind, name, x, y, w, h, hidden)


def _dashboard(
    zones: list[Zone],
    name: str = "D",
    is_pixels: bool = False,
    is_story: bool = False,
    device_layouts: list[tuple[str, int]] | None = None,
) -> DashboardLayout:
    """Build a 1200×900 dashboard holding ``zones``."""
    return DashboardLayout(
        name=name,
        size="1200×900",
        is_pixels=is_pixels,
        is_story=is_story,
        zones=zones,
        device_layouts=device_layouts or [],
    )


def test_zone_block_of_the_issue_example() -> None:
    layout = _dashboard(
        [
            _zone(0, "2", "container"),
            _zone(1, "3", "title", "My heading", ("0", "0", "100000", "6000")),
            _zone(1, "4", "worksheet", "Sheet 1", ("0", "0", "80000", "100000")),
            _zone(
                0,
                "5",
                "filter",
                "Region of Sheet 1",
                ("82000", "8000", "18000", "92000"),
            ),
        ]
    )
    assert _format_zone_block(layout) == (
        "D 1200×900, zones id kind name x,y w×h (100000 = full width/height):\n"
        "2 container 0,0 100000×100000\n"
        '  3 title "My heading" 0,0 100000×6000\n'
        "  4 worksheet Sheet 1 0,0 80000×100000\n"
        "5 filter Region of Sheet 1 82000,8000 18000×92000"
    )


def test_title_without_text_and_text_zone_without_text() -> None:
    lines = _format_zone_block(
        _dashboard([_zone(0, "1", "title"), _zone(0, "2", "text")])
    ).split("\n")
    assert lines[1:] == [
        "1 title (dashboard name) 0,0 100000×100000",
        "2 text 0,0 100000×100000",
    ]


def test_text_zone_with_text_is_quoted() -> None:
    lines = _format_zone_block(_dashboard([_zone(0, "1", "text", "Hello")]))
    assert lines.split("\n")[1] == '1 text "Hello" 0,0 100000×100000'


def test_hidden_is_at_the_end_of_the_line() -> None:
    block = _format_zone_block(
        _dashboard([_zone(0, "7", "worksheet", "Sheet 1", hidden=True)])
    )
    assert block.split("\n")[1] == "7 worksheet Sheet 1 0,0 100000×100000 hidden"


def test_pixels_header() -> None:
    block = _format_zone_block(_dashboard([], is_pixels=True))
    assert block == "D 1200×900, zones id kind name x,y w×h (pixels):"


def test_device_layout_note_in_the_header() -> None:
    block = _format_zone_block(_dashboard([], device_layouts=[("Phone", 4)]))
    assert block == (
        "D 1200×900, also has a Phone layout (4 zones, not shown),"
        " zones id kind name x,y w×h (100000 = full width/height):"
    )


def test_story_marker_in_block_and_overview() -> None:
    layout = _dashboard([], name="S", is_story=True)
    assert _format_zone_block(layout).startswith("S (story) 1200×900, zones")
    assert _format_dashboard_overview(layout) == "S (story) 1200×900, 0 zones, 0 sheets"


def test_overview_counts_only_worksheet_zones() -> None:
    layout = _dashboard(
        [
            _zone(0, "1", "container"),
            _zone(1, "2", "worksheet", "Sheet 1"),
            _zone(1, "3", "filter", "Region of Sheet 1"),
        ],
        name="Overview",
    )
    assert _format_dashboard_overview(layout) == "Overview 1200×900, 3 zones, 1 sheets"
