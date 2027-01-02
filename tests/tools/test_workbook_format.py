"""modify_workbook_format: checks every name first, changes nothing without settings."""

import asyncio
import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    create_dashboard,
)
from tableau_local_mcp.tools.formatting import ModifyAxisInput, modify_axis
from tableau_local_mcp.tools.workbook_format import (
    ModifyWorkbookFormatInput,
    modify_workbook_format,
)
from tableau_local_mcp.workbook_io import _check_path


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 with Amount on Rows and Region on Columns."""
    return sheet_workbook(["Amount"], ["Region"])


def _apply(path: Path, **kwargs: Any) -> str:
    params = ModifyWorkbookFormatInput.model_validate(
        {"file_path": str(path), **kwargs}
    )
    reply: str = asyncio.run(modify_workbook_format(params))
    return reply


def _dashboard(path: Path, name: str, title: str | None = None) -> etree._Element:
    params = CreateDashboardInput.model_validate(
        {
            "file_path": str(path),
            "dashboard_name": name,
            "worksheets": [{"worksheet_name": "Sheet 1"}],
            "title": title,
        }
    )
    asyncio.run(create_dashboard(params))
    return _find_dashboard(path, name)


def _find_dashboard(path: Path, name: str) -> etree._Element:
    """Look the dashboard up in the cached tree; each edit caches a new tree."""
    for dash in _root(path).findall(".//dashboard"):
        if dash.get("name") == name:
            return dash
    raise AssertionError(f"dashboard {name} not found")


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _dump(path: Path) -> bytes:
    return etree.tostring(_root(path))


def _sheet_backgrounds(path: Path) -> list[etree._Element]:
    ws = _root(path).find(".//worksheet[@name='Sheet 1']")
    assert ws is not None
    return ws.findall("table/style/style-rule/format[@attr='background-color']")


def _dashboard_colour(dash: etree._Element, element: str = "table") -> str | None:
    fmt = dash.find(
        f"style/style-rule[@element='{element}']/format[@attr='background-color']"
    )
    return None if fmt is None else fmt.get("value")


def _sheet_formats(path: Path, attr: str) -> dict[str, list[str | None]]:
    """Map each style-rule element of Sheet 1 to the values of its formats ``attr``."""
    ws = _root(path).find(".//worksheet[@name='Sheet 1']")
    assert ws is not None
    return {
        str(rule.get("element")): [f.get("value") for f in found]
        for rule in ws.findall("table/style/style-rule")
        if (found := rule.findall(f"format[@attr='{attr}']"))
    }


def _band_formats(path: Path) -> list[tuple[str, dict[str, str]]]:
    """(rule element, format attributes) of every band-color/band-size format of Sheet 1."""
    ws = _root(path).find(".//worksheet[@name='Sheet 1']")
    assert ws is not None
    return [
        (str(rule.get("element")), {str(k): str(v) for k, v in f.items()})
        for rule in ws.findall("table/style/style-rule")
        for f in rule.findall("format")
        if f.get("attr") in ("band-color", "band-size")
    ]


def _bands(colour: str) -> list[tuple[str, dict[str, str]]]:
    band = {"attr": "band-color", "scope": "rows", "value": colour}
    return [
        ("pane", band),
        ("header", band),
        ("cell", band),
        ("table", {"attr": "band-size", "scope": "rows", "value": "1"}),
    ]


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        pytest.param(
            {"background_color": "#111111"}, _bands("#111111"), id="background"
        ),
        pytest.param(
            {"background_color": "#111111", "row_band_color": "#222222"},
            _bands("#222222"),
            id="row-band-wins",
        ),
        pytest.param(
            {"row_band_color": "#222222"},
            _bands("#222222"),
            id="row-band-without-background",
        ),
        pytest.param({"font_color": "#FFFFFF"}, [], id="neither"),
    ],
)
def test_row_bands(
    workbook: Path,
    kwargs: dict[str, Any],
    expected: list[tuple[str, dict[str, str]]],
) -> None:
    _apply(workbook, **kwargs)
    assert sorted(_band_formats(workbook), key=lambda b: b[0]) == sorted(
        expected, key=lambda b: b[0]
    )


def test_background_goes_to_table_pane_header_and_cell(workbook: Path) -> None:
    _apply(workbook, background_color="#111111")
    assert _sheet_formats(workbook, "background-color") == {
        "table": ["#111111"],
        "pane": ["#111111"] * 3,
        "header": ["#111111"] * 3,
        "cell": ["#111111"] * 3,
    }


def test_hide_gridlines_keeps_a_scoped_gridline_pair(workbook: Path) -> None:
    params = ModifyAxisInput.model_validate(
        {
            "file_path": str(workbook),
            "worksheet_name": "Sheet 1",
            "field_name": "Amount",
            "hide_gridlines": True,
        }
    )
    asyncio.run(modify_axis(params))
    _apply(workbook, hide_gridlines=True)
    rule = _root(workbook).find(
        ".//worksheet[@name='Sheet 1']/table/style/style-rule[@element='gridline']"
    )
    assert rule is not None
    assert [dict(f.items()) for f in rule.findall("format")] == [
        {"attr": "stroke-size", "scope": "rows", "value": "0"},
        {"attr": "line-visibility", "scope": "rows", "value": "off"},
        {"attr": "stroke-size", "value": "0"},
        {"attr": "line-visibility", "value": "off"},
    ]


def test_text_colour_without_header_colour_colours_headers_and_titles(
    workbook: Path,
) -> None:
    _apply(workbook, font_color="#CCCCCC")
    colours = _sheet_formats(workbook, "color")
    assert colours["header"] == ["#CCCCCC"]
    assert colours["title"] == ["#CCCCCC"]


def test_header_colour_wins_over_text_colour(workbook: Path) -> None:
    _apply(workbook, font_color="#CCCCCC", header_font_color="#FFFFFF")
    colours = _sheet_formats(workbook, "color")
    assert colours["header"] == ["#FFFFFF"]
    assert colours["title"] == ["#FFFFFF"]
    assert colours["cell"] == ["#CCCCCC"]


def test_dashboard_background_replaces_the_old_dashboard_rule(workbook: Path) -> None:
    dash = _dashboard(workbook, "Dash")
    style = dash.find("style")
    assert style is not None
    old = etree.SubElement(style, "style-rule", element="dashboard")
    etree.SubElement(old, "format", attr="background-color", value="#FFFFFF")
    _apply(workbook, dashboard_name="Dash", dashboard_background_color="#222222")
    dash = _find_dashboard(workbook, "Dash")
    assert _dashboard_colour(dash) == "#222222"
    assert dash.find("style/style-rule[@element='dashboard']") is None
    assert _dashboard_colour(dash, "dash-subtitle") == "#222222"


def test_old_dashboard_rule_keeps_its_other_formats(workbook: Path) -> None:
    dash = _dashboard(workbook, "Dash")
    style = dash.find("style")
    assert style is not None
    old = etree.SubElement(style, "style-rule", element="dashboard")
    etree.SubElement(old, "format", attr="background-color", value="#FFFFFF")
    etree.SubElement(old, "format", attr="font-family", value="Inter")
    _apply(workbook, dashboard_name="Dash", dashboard_background_color="#222222")
    rule = _find_dashboard(workbook, "Dash").find(
        "style/style-rule[@element='dashboard']"
    )
    assert rule is not None
    assert [f.get("attr") for f in rule.findall("format")] == ["font-family"]


_WHITE_TITLE = (
    b'<style-rule element="dash-title"><format attr="color" value="#ffffff"/>'
    b"</style-rule>"
)


def _title_rule(dash: etree._Element) -> bytes | None:
    """The dashboard's ``dash-title`` rule as XML, without inherited namespaces."""
    rule = dash.find("style/style-rule[@element='dash-title']")
    if rule is None:
        return None
    rule = copy.deepcopy(rule)
    etree.cleanup_namespaces(rule)
    return etree.tostring(rule)


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        pytest.param({"font_color": "#ffffff"}, _WHITE_TITLE, id="text-colour"),
        pytest.param(
            {"font_color": "#cccccc", "header_font_color": "#ffffff"},
            _WHITE_TITLE,
            id="header-before-text",
        ),
    ],
)
def test_dashboard_title_colour(
    workbook: Path, kwargs: dict[str, Any], expected: bytes
) -> None:
    _dashboard(workbook, "Dash")
    _apply(
        workbook,
        dashboard_name="Dash",
        dashboard_background_color="#0b5345",
        **kwargs,
    )
    assert _title_rule(_find_dashboard(workbook, "Dash")) == expected


def test_second_call_without_text_colour_keeps_title_colour(workbook: Path) -> None:
    _dashboard(workbook, "Dash")
    _apply(
        workbook,
        dashboard_name="Dash",
        dashboard_background_color="#0b5345",
        font_color="#ffffff",
    )
    _apply(workbook, dashboard_name="Dash", dashboard_background_color="#0b5345")
    assert _title_rule(_find_dashboard(workbook, "Dash")) == _WHITE_TITLE


def test_without_dashboard_background_title_is_untouched(workbook: Path) -> None:
    _dashboard(workbook, "Dash")
    _apply(
        workbook,
        dashboard_name="Dash",
        dashboard_background_color="#0b5345",
        font_color="#ffffff",
    )
    _apply(
        workbook,
        dashboard_name="Dash",
        background_color="#111111",
        font_color="#000000",
    )
    assert _title_rule(_find_dashboard(workbook, "Dash")) == _WHITE_TITLE


def test_title_runs_keep_their_colour(workbook: Path) -> None:
    dash = _dashboard(workbook, "Dash", title="Hello")
    run = dash.find("layout-options/title/formatted-text/run")
    assert run is not None
    run.set("fontcolor", "#ff0000")
    _apply(
        workbook,
        dashboard_name="Dash",
        dashboard_background_color="#0b5345",
        font_color="#ffffff",
    )
    dash = _find_dashboard(workbook, "Dash")
    run = dash.find("layout-options/title/formatted-text/run")
    assert run is not None
    assert run.get("fontcolor") == "#ff0000"
    assert _title_rule(dash) == _WHITE_TITLE


def test_sheet_background_shades_the_dashboard_titles(workbook: Path) -> None:
    _dashboard(workbook, "Dash")
    _apply(
        workbook,
        dashboard_name="Dash",
        background_color="#111111",
        dashboard_background_color="#222222",
    )
    dash = _find_dashboard(workbook, "Dash")
    assert _dashboard_colour(dash) == "#222222"
    assert _dashboard_colour(dash, "dash-subtitle") == "#111111"


def test_sheet_background_alone_writes_only_the_titles(workbook: Path) -> None:
    _dashboard(workbook, "Dash")
    _apply(workbook, dashboard_name="Dash", background_color="#111111")
    dash = _find_dashboard(workbook, "Dash")
    assert _dashboard_colour(dash) is None
    assert _dashboard_colour(dash, "dash-subtitle") == "#111111"


def test_existing_title_background_is_updated_not_duplicated(workbook: Path) -> None:
    dash = _dashboard(workbook, "Dash")
    style = dash.find("style")
    assert style is not None
    rule = etree.SubElement(style, "style-rule", element="dash-subtitle")
    etree.SubElement(rule, "format", attr="background-color", value="#FFFFFF")
    _apply(workbook, dashboard_name="Dash", dashboard_background_color="#222222")
    formats = _find_dashboard(workbook, "Dash").findall(
        "style/style-rule[@element='dash-subtitle']/format"
    )
    assert [(f.get("attr"), f.get("value")) for f in formats] == [
        ("background-color", "#222222")
    ]


def test_dashboard_without_colour_gets_no_style(workbook: Path) -> None:
    dash = _dashboard(workbook, "Dash")
    style = dash.find("style")
    if style is not None:
        dash.remove(style)
    _apply(workbook, dashboard_name="Dash", font_name="Inter")
    assert _find_dashboard(workbook, "Dash").find("style") is None


def test_no_settings_is_an_error_and_changes_nothing(workbook: Path) -> None:
    _apply(workbook, background_color="#111111")
    assert _sheet_backgrounds(workbook)
    before = _dump(workbook)
    with pytest.raises(ToolFailure, match=r"^No theme properties were provided\.$"):
        _apply(workbook)
    assert _sheet_backgrounds(workbook)
    assert _dump(workbook) == before


def test_header_font_alone_is_a_setting(workbook: Path) -> None:
    _apply(workbook, header_font_name="Inter")
    ws = _root(workbook).find(".//worksheet[@name='Sheet 1']")
    assert ws is not None
    assert (
        ws.find(
            "table/style/style-rule[@element='header']/format[@attr='font-family']"
            "[@value='Inter']"
        )
        is not None
    )


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        pytest.param(
            {"dashboard_name": "Nope"},
            r"^Dashboard 'Nope' not found\. Available: Dash$",
            id="unknown-dashboard",
        ),
        pytest.param(
            {"dashboard_name": "Nope", "dashboard_background_color": "#222222"},
            r"^Dashboard 'Nope' not found\. Available: Dash$",
            id="unknown-dashboard-with-colour",
        ),
        pytest.param(
            {"dashboard_background_color": "#222222"},
            r"^dashboard_background_color needs dashboard_name\.$",
            id="colour-without-dashboard",
        ),
        pytest.param(
            {"worksheet_names": ["Sheet 1", "Nope"]},
            "^Worksheet\\(s\\) not found: Nope\\. Available: Sheet 1$",
            id="one-unknown-worksheet",
        ),
    ],
)
def test_errors_change_nothing(
    workbook: Path, kwargs: dict[str, Any], message: str
) -> None:
    _dashboard(workbook, "Dash")
    _apply(workbook, background_color="#111111")
    before = _dump(workbook)
    with pytest.raises(ToolFailure, match=message):
        _apply(workbook, background_color="#333333", **kwargs)
    assert _dump(workbook) == before


@pytest.mark.parametrize(
    ("kwargs", "value"),
    [
        pytest.param({"row_band_color": "red"}, "red", id="row-band-named"),
        pytest.param({"mark_color": "zz"}, "zz", id="mark-not-hex"),
    ],
)
def test_invalid_colour_is_an_error_and_changes_nothing(
    workbook: Path, kwargs: dict[str, Any], value: str
) -> None:
    _apply(workbook, background_color="#111111")
    before = _dump(workbook)
    with pytest.raises(ToolFailure) as caught:
        _apply(workbook, background_color="#333333", **kwargs)
    assert str(caught.value) == (
        f"Color '{value}' must be #RRGGBB or #AARRGGBB, such as '#FF0000'."
    )
    assert _dump(workbook) == before


def test_transparent_border_is_accepted(workbook: Path) -> None:
    _apply(workbook, border_color="#00000000")
    ws = _root(workbook).find(".//worksheet[@name='Sheet 1']")
    assert ws is not None
    assert (
        ws.find(
            "table/style/style-rule[@element='cell']/format[@attr='border-color']"
            "[@value='#00000000']"
        )
        is not None
    )


def test_dashboard_name_alone_is_no_theme_property(workbook: Path) -> None:
    """A known dashboard without its colour passes the name check, then sets nothing."""
    _dashboard(workbook, "Dash")
    before = _dump(workbook)
    with pytest.raises(ToolFailure, match=r"^No theme properties were provided\.$"):
        _apply(workbook, dashboard_name="Dash")
    assert _dump(workbook) == before


def test_dashboard_colour_alone_keeps_sheet_backgrounds(workbook: Path) -> None:
    _dashboard(workbook, "Dash")
    _apply(workbook, background_color="#111111")
    before = _sheet_formats(workbook, "background-color")
    _apply(workbook, dashboard_name="Dash", dashboard_background_color="#222222")
    assert _sheet_formats(workbook, "background-color") == before
    assert _dashboard_colour(_find_dashboard(workbook, "Dash")) == "#222222"


def test_dashboard_name_with_quote(workbook: Path) -> None:
    _dashboard(workbook, "Bob's")
    _apply(workbook, dashboard_name="Bob's", dashboard_background_color="#222222")
    assert _dashboard_colour(_find_dashboard(workbook, "Bob's")) == "#222222"


def test_new_dashboard_style_goes_after_layout_options(workbook: Path) -> None:
    dash = _dashboard(workbook, "Dash", title="Hello")
    style = dash.find("style")
    assert style is not None
    dash.remove(style)
    _apply(workbook, dashboard_name="Dash", dashboard_background_color="#222222")
    dash = _find_dashboard(workbook, "Dash")
    layout = dash.find("layout-options")
    assert layout is not None
    new_style = layout.getnext()
    assert new_style is not None
    assert new_style.tag == "style"
    assert _dashboard_colour(dash) == "#222222"


def test_new_dashboard_style_goes_after_repository_location(workbook: Path) -> None:
    dash = _dashboard(workbook, "Dash")
    for tag in ("style", "layout-options"):
        child = dash.find(tag)
        if child is not None:
            dash.remove(child)
    dash.insert(0, etree.Element("repository-location", id="Dash", path="/x"))
    _apply(workbook, dashboard_name="Dash", dashboard_background_color="#222222")
    dash = _find_dashboard(workbook, "Dash")
    location = dash.find("repository-location")
    assert location is not None
    new_style = location.getnext()
    assert new_style is not None
    assert new_style.tag == "style"
    assert _dashboard_colour(dash) == "#222222"


def test_mark_palette_names_sheets_without_color_encoding(
    write_twb: Callable[[str], Path],
) -> None:
    path = write_twb(BASE_TWB)
    reply = _apply(path, mark_palette="tableau10_0")
    assert reply == (
        "Applied theme to 2 worksheets. Sheets without a field on Color: Sheet 2."
    )
    root = _root(path)
    assert (
        root.find(
            "datasources/datasource[@name='federated.sales']/style"
            "/style-rule[@element='mark']"
            "/encoding[@attr='color'][@field='[none:Region:nk]']"
            "[@palette='tableau10_0'][@type='palette']"
        )
        is not None
    )
    assert root.find(".//worksheet//style-rule/encoding") is None


def test_mark_palette_names_untargeted_sheets_with_the_same_color_field(
    write_twb: Callable[[str], Path],
) -> None:
    """A text field's palette is shared by every sheet coloured by that field."""
    path = write_twb(
        BASE_TWB.replace(
            "<encodings />",
            "<encodings><color column='[federated.sales].[none:Region:nk]' />"
            "</encodings>",
        )
    )
    reply = _apply(path, mark_palette="tableau10_0", worksheet_names=["Sheet 1"])
    assert reply == (
        "Applied theme to 1 worksheet. Also changes the palette of: 'Sheet 2'."
    )
    encodings = _root(path).findall(
        "datasources/datasource/style/style-rule[@element='mark']/encoding"
    )
    assert [e.get("palette") for e in encodings] == ["tableau10_0"]


def test_mark_palette_alone_without_color_encoding_is_an_error(
    write_twb: Callable[[str], Path],
) -> None:
    path = write_twb(BASE_TWB)
    _apply(path, background_color="#111111")
    before = _dump(path)
    with pytest.raises(
        ToolFailure,
        match=r"^No targeted worksheet has a field on Color for mark_palette; add one",
    ):
        _apply(path, mark_palette="tableau10_0", worksheet_names=["Sheet 2"])
    assert _dump(path) == before
