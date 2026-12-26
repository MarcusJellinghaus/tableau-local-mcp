"""Hidden titles and given texts of the title, dashboard and layout tools."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_layout import (
    AddDashboardObjectInput,
    tableau_add_dashboard_object,
)
from tableau_local_mcp.tools.dashboard_tree import (
    BuildLayoutTreeInput,
    tableau_build_layout_tree,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    ModifyDashboardInput,
    tableau_create_dashboard,
    tableau_modify_dashboard,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    DuplicateWorksheetInput,
    tableau_create_worksheet,
    tableau_duplicate_worksheet,
)
from tableau_local_mcp.tools.worksheets_manage import (
    SetWorksheetTitleInput,
    tableau_set_worksheet_title,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _zones(path: Path, dashboard: str) -> list[etree._Element]:
    """All zones in the <zones> of the dashboard, from the cached workbook."""
    dash = next(d for d in _root(path).iter("dashboard") if d.get("name") == dashboard)
    zones = dash.find("zones")
    assert zones is not None
    return list(zones.iter("zone"))


def _sheet_zones(path: Path, dashboard: str, sheet: str) -> list[etree._Element]:
    """The zones of the dashboard showing the sheet itself (no type-v2)."""
    return [
        z
        for z in _zones(path, dashboard)
        if z.get("name") == sheet and z.get("type-v2") is None
    ]


def _hide(path: Path, run_tool: RunTool, sheet: str = "Sheet 1") -> None:
    reply = run_tool(
        tableau_set_worksheet_title,
        SetWorksheetTitleInput,
        filepath=str(path),
        worksheet_name=sheet,
        title_text="",
        hide_title=True,
    )
    assert reply.startswith("✅"), reply


def _place(
    path: Path,
    run_tool: RunTool,
    sheet: str = "Sheet 1",
    dashboard: str = "New",
    layout: str = "vertical",
) -> None:
    reply = run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name=dashboard,
        layout=layout,
        worksheets=[{"worksheet_name": sheet}],
    )
    assert reply.startswith("✅"), reply


@pytest.mark.parametrize("layout", ["vertical", "horizontal", "custom"])
def test_create_dashboard_keeps_a_hidden_title_hidden(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    layout: str,
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _hide(path, run_tool)
    _place(path, run_tool, layout=layout)
    [zone] = _sheet_zones(path, "New", "Sheet 1")
    assert zone.get("show-title") == "false"
    assert schema_errors(path) == []


def test_create_dashboard_leaves_a_shown_title_alone(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _place(path, run_tool)
    [zone] = _sheet_zones(path, "New", "Sheet 1")
    assert zone.get("show-title") is None


def test_modify_dashboard_hides_the_title_of_the_new_zone_only(
    dashboard_workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = dashboard_workbook
    _hide(path, run_tool)
    [existing] = _sheet_zones(path, "D", "Sheet 1")
    del existing.attrib["show-title"]

    reply = run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(path),
        dashboard_name="D",
        add_worksheet="Sheet 1",
    )
    assert reply.startswith("✅"), reply
    new_id = reply.split("(zone ")[1].split(")")[0]
    new = next(z for z in _zones(path, "D") if z.get("id") == new_id)
    assert new.get("show-title") == "false"
    assert existing.get("show-title") is None
    assert schema_errors(path) == []


def test_layout_tree_hides_the_sheet_zone_not_the_filter_card(
    dashboard_workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = dashboard_workbook
    reply = run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        filter_type="categorical",
        mode="all",
    )
    assert reply.startswith("✅"), reply
    _hide(path, run_tool)

    reply = run_tool(
        tableau_build_layout_tree,
        BuildLayoutTreeInput,
        filepath=str(path),
        dashboard_name="D",
        layout_tree={
            "type": "vert",
            "children": [
                {"type": "worksheet", "name": "Sheet 1"},
                {"type": "filter", "worksheet": "Sheet 1", "field": "Region"},
            ],
        },
    )
    assert reply.startswith("Successfully"), reply
    [sheet] = _sheet_zones(path, "D", "Sheet 1")
    [card] = [z for z in _zones(path, "D") if z.get("type-v2") == "filter"]
    assert sheet.get("show-title") == "false"
    assert card.get("show-title") is None
    assert schema_errors(path) == []


def test_a_duplicate_of_a_hidden_sheet_is_placed_hidden(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _hide(path, run_tool)
    reply = run_tool(
        tableau_duplicate_worksheet,
        DuplicateWorksheetInput,
        filepath=str(path),
        source_worksheet="Sheet 1",
        new_name="Copy",
    )
    assert not reply.startswith("Error"), reply
    _place(path, run_tool, sheet="Copy")
    [zone] = _sheet_zones(path, "New", "Copy")
    assert zone.get("show-title") == "false"


def test_a_sheet_name_with_an_apostrophe_is_placed_hidden(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="Bob's",
        rows=["Amount"],
        cols=["Region"],
    )
    assert "Created worksheet" in reply, reply
    _hide(path, run_tool, sheet="Bob's")
    _place(path, run_tool, sheet="Bob's")
    [zone] = _sheet_zones(path, "New", "Bob's")
    assert zone.get("show-title") == "false"


def test_a_window_without_cards_does_not_count_as_hidden(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    win = next(
        w
        for w in _root(path).iter("window")
        if w.get("class") == "worksheet" and w.get("name") == "Sheet 1"
    )
    cards = win.find("cards")
    assert cards is not None
    win.remove(cards)
    _place(path, run_tool, dashboard="First")
    [zone] = _sheet_zones(path, "First", "Sheet 1")
    assert zone.get("show-title") is None

    reply = run_tool(
        tableau_set_worksheet_title,
        SetWorksheetTitleInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        title_text="Back",
        hide_title=False,
    )
    assert reply.startswith("✅"), reply
    _place(path, run_tool, dashboard="Second")
    [zone] = _sheet_zones(path, "Second", "Sheet 1")
    assert zone.get("show-title") is None


def test_hiding_with_a_window_without_cards_notes_the_limit(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    win = next(
        w
        for w in _root(path).iter("window")
        if w.get("class") == "worksheet" and w.get("name") == "Sheet 1"
    )
    cards = win.find("cards")
    assert cards is not None
    win.remove(cards)
    _place(path, run_tool, dashboard="First")

    reply = run_tool(
        tableau_set_worksheet_title,
        SetWorksheetTitleInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        hide_title=True,
    )
    assert reply.startswith("✅ Hidden title on **Sheet 1**"), reply
    assert (
        "Note: the sheet's window has no cards, so the hidden title is not recorded"
        " there; placing this sheet on a dashboard later shows its title again."
    ) in reply
    [zone] = _sheet_zones(path, "First", "Sheet 1")
    assert zone.get("show-title") == "false"


def test_hiding_with_a_window_with_cards_has_no_note(
    old_title: Path, run_tool: RunTool
) -> None:
    reply = _set_title(old_title, run_tool, hide_title=True)
    assert reply.startswith("✅"), reply
    assert "Note:" not in reply


def _set_title(path: Path, run_tool: RunTool, **fields: object) -> str:
    return run_tool(
        tableau_set_worksheet_title,
        SetWorksheetTitleInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        **fields,
    )


def _runs(path: Path, sheet: str = "Sheet 1") -> list[etree._Element]:
    """The <run> elements of the worksheet's layout title."""
    ws = next(w for w in _root(path).iter("worksheet") if w.get("name") == sheet)
    ft = ws.find("layout-options/title/formatted-text")
    assert ft is not None
    return list(ft.iter("run"))


def _has_title_card(path: Path, sheet: str = "Sheet 1") -> bool:
    win = next(
        w
        for w in _root(path).iter("window")
        if w.get("class") == "worksheet" and w.get("name") == sheet
    )
    return any(c.get("type") == "title" for c in win.iter("card"))


def _snapshot(path: Path) -> bytes:
    return etree.tostring(_root(path))


@pytest.fixture
def old_title(dashboard_workbook: Path, run_tool: RunTool) -> Path:
    """dashboard_workbook with title "Old" on Sheet 1."""
    reply = _set_title(dashboard_workbook, run_tool, title_text="Old")
    assert reply.startswith("✅"), reply
    return dashboard_workbook


def test_set_title_writes_and_hides_together(
    old_title: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = old_title
    reply = _set_title(
        path, run_tool, title_text="New", font_size="14", hide_title=True
    )
    assert reply.startswith(
        '✅ Set title on **Sheet 1**: "New", hidden in the worksheet and on dashboards'
    ), reply
    assert "tableau_save_workbook" in reply
    runs = _runs(path)
    assert [r.text for r in runs] == ["New"]
    assert runs[0].get("fontsize") == "14"
    assert not _has_title_card(path)
    [zone] = _sheet_zones(path, "D", "Sheet 1")
    assert zone.get("show-title") == "false"
    assert schema_errors(path) == []


@pytest.mark.parametrize("text", [None, "", "  "], ids=["missing", "empty", "blank"])
def test_hide_title_keeps_the_text(
    old_title: Path, run_tool: RunTool, text: str | None
) -> None:
    path = old_title
    fields: dict[str, object] = {"hide_title": True}
    if text is not None:
        fields["title_text"] = text
    reply = _set_title(path, run_tool, **fields)
    assert reply.startswith("✅ Hidden title on **Sheet 1**; its text is kept"), reply
    assert "tableau_save_workbook" in reply
    assert [r.text for r in _runs(path)] == ["Old"]
    assert not _has_title_card(path)
    [zone] = _sheet_zones(path, "D", "Sheet 1")
    assert zone.get("show-title") == "false"


def test_show_title_with_a_text_writes_it(old_title: Path, run_tool: RunTool) -> None:
    path = old_title
    _hide(path, run_tool)
    reply = _set_title(path, run_tool, title_text="New", hide_title=False)
    assert reply.startswith('✅ Set title on **Sheet 1**: "New"'), reply
    assert "hidden" not in reply.splitlines()[0]
    assert [r.text for r in _runs(path)] == ["New"]
    assert _has_title_card(path)
    [zone] = _sheet_zones(path, "D", "Sheet 1")
    assert zone.get("show-title") is None


@pytest.mark.parametrize("text", [None, "", "  "], ids=["missing", "empty", "blank"])
def test_show_title_keeps_the_text(
    old_title: Path, run_tool: RunTool, text: str | None
) -> None:
    path = old_title
    _hide(path, run_tool)
    fields: dict[str, object] = {"hide_title": False}
    if text is not None:
        fields["title_text"] = text
    reply = _set_title(path, run_tool, **fields)
    assert reply.startswith("✅ Shown title on **Sheet 1**; its text is kept"), reply
    assert "tableau_save_workbook" in reply
    assert [r.text for r in _runs(path)] == ["Old"]
    assert _has_title_card(path)
    [zone] = _sheet_zones(path, "D", "Sheet 1")
    assert zone.get("show-title") is None


def test_set_title_without_text_or_hide_title_is_an_error(
    old_title: Path, run_tool: RunTool
) -> None:
    path = old_title
    before = _snapshot(path)
    with pytest.raises(ToolFailure) as info:
        _set_title(path, run_tool)
    assert str(info.value) == "Give title_text, hide_title or both."
    assert _snapshot(path) == before


def test_empty_title_text_alone_writes_an_empty_title(
    old_title: Path, run_tool: RunTool
) -> None:
    path = old_title
    reply = _set_title(path, run_tool, title_text="")
    assert reply.startswith("✅ Set title on **Sheet 1**"), reply
    assert _runs(path) == []
    assert _has_title_card(path)


@pytest.mark.parametrize(
    ("font", "value"),
    [("font_name", "Arial"), ("font_size", "14"), ("font_color", "#333333")],
)
@pytest.mark.parametrize(
    "fields",
    [
        {"hide_title": True},
        {"hide_title": False},
        {},
        {"title_text": ""},
        {"title_text": "  ", "hide_title": True},
        {"title_text": "  ", "hide_title": False},
    ],
    ids=["hide", "show", "nothing", "empty-text", "blank-hide", "blank-show"],
)
def test_font_options_without_text_are_an_error(
    old_title: Path,
    run_tool: RunTool,
    font: str,
    value: str,
    fields: dict[str, object],
) -> None:
    path = old_title
    before = _snapshot(path)
    with pytest.raises(ToolFailure) as info:
        _set_title(path, run_tool, **fields, **{font: value})
    assert str(info.value) == "font_name, font_size and font_color need title_text."
    assert _snapshot(path) == before


def test_invalid_font_with_hide_title_changes_nothing(
    old_title: Path, run_tool: RunTool
) -> None:
    path = old_title
    before = _snapshot(path)
    with pytest.raises(ToolFailure):
        _set_title(path, run_tool, title_text="New", font_size="9pt", hide_title=True)
    assert _snapshot(path) == before


def test_show_title_clears_show_title_zero(
    dashboard_workbook: Path, run_tool: RunTool
) -> None:
    path = dashboard_workbook
    [zone] = _sheet_zones(path, "D", "Sheet 1")
    zone.set("show-title", "0")
    reply = _set_title(path, run_tool, hide_title=False)
    assert reply.startswith("✅"), reply
    [zone] = _sheet_zones(path, "D", "Sheet 1")
    assert zone.get("show-title") is None


_TITLE_NOTE = "Title saved, but not shown (show_title=false)."


def _create(path: Path, run_tool: RunTool, **fields: object) -> str:
    reply = run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="New",
        worksheets=[{"worksheet_name": "Sheet 1"}],
        **fields,
    )
    assert reply.startswith("✅ Created dashboard **New**"), reply
    return reply


def _dashboard(path: Path, name: str = "New") -> etree._Element:
    return next(d for d in _root(path).iter("dashboard") if d.get("name") == name)


def _title_zones(path: Path) -> list[etree._Element]:
    return [z for z in _zones(path, "New") if z.get("type-v2") == "title"]


def test_create_dashboard_saves_a_hidden_title_and_notes_it(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = _create(path, run_tool, title="T", show_title=False)
    runs = _dashboard(path).findall("layout-options/title//run")
    assert [r.text for r in runs] == ["T"]
    assert _title_zones(path) == []
    assert _TITLE_NOTE in reply
    assert schema_errors(path) == []


def test_create_dashboard_with_a_shown_title_has_no_note(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = _create(path, run_tool, title="T", show_title=True)
    runs = _dashboard(path).findall("layout-options/title//run")
    assert [r.text for r in runs] == ["T"]
    assert len(_title_zones(path)) == 1
    assert _TITLE_NOTE not in reply


@pytest.mark.parametrize("title", [None, ""])
def test_create_dashboard_without_a_title_has_no_note(
    sheet_workbook: Callable[..., Path], run_tool: RunTool, title: str | None
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    fields: dict[str, object] = {"show_title": False}
    if title is not None:
        fields["title"] = title
    reply = _create(path, run_tool, **fields)
    assert _dashboard(path).find("layout-options") is None
    assert _TITLE_NOTE not in reply


def _add_object(path: Path, run_tool: RunTool, **fields: object) -> str:
    return run_tool(
        tableau_add_dashboard_object,
        AddDashboardObjectInput,
        filepath=str(path),
        dashboard_name="D",
        **fields,
    )


@pytest.mark.parametrize("text", [None, "", "   ", "<b></b>", "<b> </b><i></i>"])
def test_text_object_without_visible_text_is_an_error(
    dashboard_workbook: Path, run_tool: RunTool, text: str | None
) -> None:
    path = dashboard_workbook
    before = _snapshot(path)
    fields: dict[str, object] = {"object_type": "text"}
    if text is not None:
        fields["text_content"] = text
    with pytest.raises(ToolFailure) as info:
        _add_object(path, run_tool, **fields)
    assert str(info.value) == (
        "object_type 'text' needs text_content;"
        " for an empty area use object_type 'blank'."
    )
    assert _snapshot(path) == before


def test_text_object_writes_its_formatted_text(
    dashboard_workbook: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = dashboard_workbook
    reply = _add_object(path, run_tool, object_type="text", text_content="<b>Hi</b>")
    assert reply.startswith("✅ Added **text** object"), reply
    [zone] = [z for z in _zones(path, "D") if z.get("type-v2") == "text"]
    runs = zone.findall("formatted-text/run")
    assert [(r.text, r.get("bold")) for r in runs] == [("Hi", "true")]
    assert schema_errors(path) == []


@pytest.mark.parametrize(
    "fields",
    [
        {"object_type": "blank"},
        {"object_type": "image", "url": "https://example.com/a.png"},
        {"object_type": "web", "url": "https://example.com"},
    ],
    ids=["blank", "image", "web"],
)
def test_text_content_on_a_non_text_object_is_an_error(
    dashboard_workbook: Path, run_tool: RunTool, fields: dict[str, object]
) -> None:
    path = dashboard_workbook
    before = _snapshot(path)
    with pytest.raises(ToolFailure) as info:
        _add_object(path, run_tool, text_content="Hi", **fields)
    obj_type = fields["object_type"]
    assert str(info.value) == (
        f"object_type '{obj_type}' takes no text_content;"
        " use object_type 'text' for text."
    )
    assert _snapshot(path) == before


def test_blank_object_with_empty_text_content_is_added(
    dashboard_workbook: Path, run_tool: RunTool
) -> None:
    path = dashboard_workbook
    reply = _add_object(path, run_tool, object_type="blank", text_content="")
    assert reply.startswith("✅ Added **blank** object"), reply
    new_id = reply.split("**Zone ID:** ")[1].split("\n")[0]
    [zone] = [z for z in _zones(path, "D") if z.get("id") == new_id]
    assert zone.get("type-v2") == "empty"
    assert zone.find("formatted-text") is None
