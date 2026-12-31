"""MCP tools that change a worksheet's settings and remove worksheets."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import Field

from tableau_local_mcp.action_xml import (
    _action_sheets,
    _check_sheet_rename,
    _dashboard_sheets,
    _remove_sheet_refs,
    _rename_sheet_refs,
    _workbook_actions,
)
from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_fits import _write_zoom
from tableau_local_mcp.dashboard_sizing import _remove_zones
from tableau_local_mcp.dashboard_xml import (
    _check_font,
    _remove_layout_title,
    _set_layout_title,
)
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _also, _count, _mark_note, _reply
from tableau_local_mcp.sheet_lookup import _worksheet_named
from tableau_local_mcp.sheet_refs import _remove_thumbnails, _rename_thumbnails
from tableau_local_mcp.workbook_io import (
    _parse_workbook_for_edit,
    _store_workbook,
    _tree_hash,
)
from tableau_local_mcp.worksheet_xml import (
    _find_worksheet_window,
    _first_pane,
    _hide_title,
    _is_hidden,
    _mark_class,
    _pie_without_angle,
    _show_title,
    _worksheet_window,
)
from tableau_local_mcp.xml_helpers import _check_sheet_name
from tableau_local_mcp.xml_order import _declare_marks, _insert_after_last

_NO_ANGLE_NOTE = (
    "The pie has no angle; add one with add_mark_property (mark_property 'angle')."
)
_FONT_ATTRS = ("fontname", "fontsize", "fontcolor")


def _set_mark_class(table: etree._Element, mark_class: str) -> None:
    """Set the mark class of every pane; a table without a pane gets one in its <panes>.

    A pane without <mark> gets one right after its <view>, where the schema has it.
    """
    _first_pane(table)
    for pane in table.findall("panes/pane"):
        mark = pane.find("mark")
        if mark is None:
            mark = _insert_after_last(pane, etree.Element("mark"), ("view",))
        mark.set("class", mark_class)


def _other_visible_tab(root: etree._Element, name: str) -> bool:
    """Whether a window other than the worksheet window of ``name`` is visible.

    Dashboards and other sheets count; a sheet without a window doesn't, so the
    doubtful case counts as no visible tab.

    Returns:
        True when another visible window exists.
    """
    return any(
        not _is_hidden(w)
        for w in root.findall("./windows/window")
        if not (w.get("class") == "worksheet" and w.get("name") == name)
    )


def _on_a_dashboard(root: etree._Element, name: str) -> bool:
    """Whether a dashboard's own layout shows the sheet ``name``.

    Device layouts don't count, as in ``_dashboard_sheets``.

    Returns:
        True when a dashboard's ``<zones>`` hold the sheet's view.
    """
    return any(
        name in _dashboard_sheets(root, db)
        for db in root.findall("./dashboards/dashboard")
    )


def _restyle_title(
    ws: etree._Element,
    font_size: str | None,
    font_color: str | None,
    font_name: str | None,
) -> None:
    """Set the fonts on every run of the title; a title without text gets <Sheet Name>.

    Only the font attributes change, so the text, its bold and italic parts and its
    separate runs stay. ``_check_font`` runs first, so a bad font size or colour
    leaves the worksheet as it was.
    """
    _check_font(font_size, font_color)
    runs = ws.findall("layout-options/title/formatted-text/run")
    if not any((run.text or "").strip() for run in runs):
        _set_layout_title(ws, "<Sheet Name>", font_size, font_color, font_name)
        return
    for run in runs:
        if font_name:
            run.set("fontname", font_name)
        if font_size is not None:
            run.set("fontsize", font_size)
        if font_color is not None:
            run.set("fontcolor", font_color)


# Size mode → <zoom type>; standard has no <zoom>
_ZOOM: dict[str, str | None] = {
    "standard": None,
    "fit-width": "fit-width",
    "fit-height": "fit-height",
    "entire-view": "entire-view",
}


def _set_zoom(win: etree._Element, zoom_type: str | None) -> bool:
    """Write ``<viewpoint><zoom type=…/></viewpoint>`` in a worksheet window.

    ``<viewpoint>`` goes between ``<cards>`` and ``<simple-id>``; ``_write_zoom``
    writes the ``<zoom>``. ``None`` removes ``<zoom>``, and ``<viewpoint>`` when
    left empty.

    Returns:
        Whether the window changed.
    """
    vp = win.find("viewpoint")
    if zoom_type is None:
        if vp is None or not _write_zoom(vp, None):
            return False
        if len(vp) == 0 and not vp.attrib:
            win.remove(vp)
        return True
    if vp is None:
        vp = etree.Element("viewpoint")
        simple_id = win.find("simple-id")
        if simple_id is not None:
            simple_id.addprevious(vp)
        else:
            win.append(vp)
    _write_zoom(vp, zoom_type)
    return True


class ModifyWorksheetInput(ToolInput):
    """Input for changing a worksheet's name, mark type, size mode, tab and title."""

    # No str_strip_whitespace: sheet names keep their outer spaces; WorkbookPath strips the path.
    file_path: WorkbookPath
    worksheet_name: str = Field(
        ..., description="Name of the worksheet to modify", min_length=1
    )
    new_name: str | None = Field(
        default=None,
        description="New name; dashboard items, actions, window and preview follow",
        min_length=1,
        max_length=200,
    )
    mark_type: str | None = Field(
        default=None,
        description="Mark type: Automatic, Bar, Line, Area, Circle, Square, Shape, Pie, Gantt Bar, Text, Map, Polygon, Density. Bar doesn't turn a Measure Names table into a chart: create a new sheet",
    )
    fit: str | None = Field(
        default=None,
        description="Size mode: 'standard', 'fit-width', 'fit-height' or 'entire-view'",
    )
    hidden: bool | None = Field(
        default=None, description="True hides the sheet's tab, false shows it"
    )
    title: str | None = Field(
        default=None,
        description=(
            "Title text; <field> placeholders such as '<Sheet Name>'. '' deletes the"
            " sheet's own title, so Tableau shows the default one. Shows a hidden title"
            " unless hide_title is true"
        ),
    )
    hide_title: bool | None = Field(
        default=None,
        description=(
            "True hides the title in the worksheet and on dashboards,"
            " false shows it again"
        ),
    )
    title_font_name: str | None = Field(
        default=None,
        description=(
            "Title font (e.g., 'Tableau Semibold'); without title, the title_font_*"
            " inputs restyle the current title and keep its text"
        ),
    )
    title_font_size: str | None = Field(
        default=None, description="Title font size in points (e.g., '15')"
    )
    title_font_color: str | None = Field(
        default=None, description="Title font color hex (e.g., '#333333')"
    )


def _fonts(params: ModifyWorksheetInput) -> tuple[str | None, str | None, str | None]:
    """The title fonts as (size, color, name), the order of ``_set_layout_title``.

    Returns:
        The three font inputs; None for one left out.
    """
    return params.title_font_size, params.title_font_color, params.title_font_name


def _check_inputs(params: ModifyWorksheetInput) -> str | None:
    """Refuse a call without change and inputs that are wrong without the workbook.

    An input counts as given only when its value is not None.

    Returns:
        The ``<zoom type>`` of ``fit`` (None for standard or left out).

    Raises:
        ToolFailure: If no change is given, mark_type is empty or unknown, fit is
            unknown, a title font is empty, bad or comes with an empty title.
    """
    changes = (
        params.new_name,
        params.mark_type,
        params.fit,
        params.hidden,
        params.title,
        params.hide_title,
        *_fonts(params),
    )
    if all(value is None for value in changes):
        raise ToolFailure(
            "No changes specified. Provide new_name, mark_type, fit, hidden, title,"
            " hide_title or a title_font_* input."
        )
    if params.mark_type is not None:
        if not params.mark_type.strip():
            raise ToolFailure(
                "mark_type must not be empty; leave it out to keep the mark type."
            )
        _mark_class(params.mark_type)
    # An empty name is written nowhere, yet would count as a font input
    if params.title_font_name is not None and not params.title_font_name.strip():
        raise ToolFailure(
            "title_font_name must not be empty; leave it out to keep the font."
        )
    fonts_given = any(font is not None for font in _fonts(params))
    if fonts_given and params.title is not None and not params.title.strip():
        raise ToolFailure(
            "title must not be empty with a title_font_* input; leave title out to"
            " keep the current text."
        )
    _check_font(params.title_font_size, params.title_font_color)
    if params.fit is None:
        return None
    fit = params.fit.lower()
    if fit == "fixed":
        raise ToolFailure(
            "A fixed worksheet size has no form in the workbook; use a dashboard size."
        )
    if fit not in _ZOOM:
        raise ToolFailure(f"Invalid fit. Use: {', '.join(_ZOOM)}")
    return _ZOOM[fit]


def _title_may_be_hidden(root: etree._Element, name: str) -> bool:
    """Whether ``_show_title`` may have something to undo for the sheet ``name``.

    Without a window and without a zone hiding the title nothing is hidden, and
    ``_show_title`` would only create a window.

    Returns:
        True when the sheet has a window or a zone with ``show-title`` off.
    """
    if _find_worksheet_window(root, name) is not None:
        return True
    return any(
        zone.get("name") == name and zone.get("show-title") in ("false", "0")
        for zone in root.iter("zone")
    )


def _change_title(
    root: etree._Element, ws: etree._Element, params: ModifyWorksheetInput
) -> list[str]:
    """Write, delete or restyle the title, then hide or show it.

    A blank ``title`` deletes the sheet's own title; a text replaces it with the
    title fonts given; title fonts alone restyle the current title. A given
    ``title`` shows a hidden title unless ``hide_title`` is true.

    Returns:
        The notes: old font settings dropped, a hidden title not recorded in the
        window.
    """
    name = ws.get("name", "")
    fonts = _fonts(params)
    fonts_given = any(font is not None for font in fonts)
    notes: list[str] = []
    if params.title is not None and not params.title.strip():
        _remove_layout_title(ws)
    elif params.title is not None:
        runs = ws.findall("layout-options/title/formatted-text/run")
        # A new title keeps none of the old runs' settings, only those passed in
        passed = dict(
            zip(_FONT_ATTRS, (params.title_font_name, *fonts[:2]), strict=True)
        )
        if any(r.get(a) and passed[a] is None for r in runs for a in _FONT_ATTRS):
            lost = "font settings not passed in were" if fonts_given else "font was"
            notes.append(f"The title's old {lost} dropped.")
        _set_layout_title(ws, params.title, *fonts)
    elif fonts_given:
        _restyle_title(ws, *fonts)

    if params.hide_title:
        if not _hide_title(root, name):
            notes.append(
                "The sheet's window has no cards, so the hidden title is not"
                " recorded there; placing this sheet on a dashboard later shows its"
                " title again."
            )
    elif (
        params.hide_title is False or params.title is not None
    ) and _title_may_be_hidden(root, name):
        _show_title(root, name)
    return notes


def _rename_worksheet(root: etree._Element, ws: etree._Element, new_name: str) -> str:
    """Rename the worksheet with its preview, dashboard items, actions and windows.

    Returns:
        The ``Also updated:`` sentence naming what changed besides the worksheet.
    """
    old_name = ws.get("name", "")
    # While the worksheet still has its old name: a dashboard of that name
    # keeps the old previews
    preview = _rename_thumbnails(root, old_name, new_name)
    ws.set("name", new_name)

    zones = 0
    for zone in root.findall(".//zone"):
        if zone.get("name") == old_name:
            zone.set("name", new_name)
            zones += 1

    actions = _rename_sheet_refs(root, old_name, new_name)

    window_renamed = False
    for window in root.findall(".//window"):
        # A dashboard of the same name has a window of class "dashboard"
        if window.get("class") == "worksheet" and window.get("name") == old_name:
            window.set("name", new_name)
            window_renamed = True
        for viewpoint in window.findall(".//viewpoint"):
            if viewpoint.get("name") == old_name:
                viewpoint.set("name", new_name)

    return _also(
        "updated",
        [
            "window" if window_renamed else "",
            "preview image" if preview else "",
            _count(zones, "dashboard item"),
            _count(actions, "action"),
        ],
    )


@mcp.tool(
    description=(
        "Change a worksheet's settings: name (new_name), mark type, size mode"
        " (fit), tab (hidden) and title (title, hide_title, title_font_*). Left"
        " out keeps; '' as title deletes the sheet's own title. A fixed size is a"
        " dashboard setting. Rows, Columns and the measures of a table:"
        " modify_shelves."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def modify_worksheet(params: ModifyWorksheetInput) -> str:
    """Change a worksheet's mark type, title, size mode, tab and name.

    All checks run first, so a refused call changes nothing. Then, in this order:
    mark type, title text or fonts, hide or show the title, size mode, tab, and the
    rename last, because the other steps find the window and zones by the old name.
    The sheet's window is created only for ``fit`` or ``hidden``; ``fit='standard'``
    on a sheet without a window changes nothing.

    Returns:
        ``Modified worksheet '<name>'.`` (``'<old>' → '<new>'`` after a rename) with
        notes, or ``No change:`` when the workbook would stay the same; nothing is
        stored then.

    Raises:
        ToolFailure: If no change is given, an input is wrong, the worksheet is not
            found, hiding it would leave no visible tab or the new name is taken;
            the message says why.
    """
    zoom = _check_inputs(params)
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    ws = _worksheet_named(root, params.worksheet_name)
    name = ws.get("name", "")
    table = ws.find(".//table")
    if params.mark_type is not None and table is None:
        raise ToolFailure("No table element in worksheet.")
    if params.hidden and not _other_visible_tab(root, name):
        raise ToolFailure(f"Hiding '{name}' would leave no visible sheet or dashboard.")
    new_name = name
    if params.new_name is not None:
        new_name = _check_sheet_name(root, params.new_name, own=ws)
        _check_sheet_rename(root, name, new_name)

    before = _tree_hash(tree)
    notes: list[str] = []
    if params.mark_type is not None and table is not None:
        mark_class = _mark_class(params.mark_type)
        _set_mark_class(table, mark_class)
        _declare_marks(root, mark_class)
        notes.append(_mark_note(params.mark_type, mark_class))
        if _pie_without_angle(table):
            notes.append(_NO_ANGLE_NOTE)

    notes += _change_title(root, ws, params)

    hidden = bool(params.hidden)
    if params.fit is not None and (
        zoom is not None or _find_worksheet_window(root, name) is not None
    ):
        _set_zoom(_worksheet_window(root, name, hidden=hidden), zoom)
    if params.hidden is not None:
        # A new window gets the requested state
        win = _worksheet_window(root, name, hidden=hidden)
        if hidden:
            win.set("hidden", "true")
        else:
            win.attrib.pop("hidden", "")
        if hidden and not _on_a_dashboard(root, name):
            notes.append("No dashboard shows this sheet, so it is visible nowhere.")

    head = f"Modified worksheet '{name}'."
    if new_name != name:
        notes.append(_rename_worksheet(root, ws, new_name))
        head = f"Modified worksheet '{name}' → '{new_name}'."

    if _tree_hash(tree) == before:
        return _reply(f"No change: worksheet '{name}' already looks like this.")
    _store_workbook(params.file_path, tree)
    return _reply(head, *notes)


class RemoveWorksheetInput(ToolInput):
    """Input for removing a worksheet."""

    file_path: WorkbookPath
    worksheet_name: str = Field(
        ..., description="Name of the worksheet to remove", min_length=1
    )


def _and_join(items: list[str]) -> str:
    """Join items as ``"a"``, ``"a and b"`` or ``"a, b and c"``.

    Returns:
        The joined items; ``""`` without items.
    """
    if len(items) <= 1:
        return "".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


@mcp.tool(
    description=(
        "Remove a worksheet with its window, dashboard items and preview image, the"
        " previews of the dashboards that showed it, and the actions left without"
        " sheets. The workbook's only worksheet can't be removed."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def remove_worksheet(params: RemoveWorksheetInput) -> str:
    """Remove a worksheet and the references to it; the only worksheet stays.

    The previews of the worksheet and of every dashboard or story that lost a
    zone are deleted: they would show the removed sheet.

    Returns:
        One line naming what was removed besides the worksheet.

    Raises:
        ToolFailure: If the worksheet is not found or is the only one; the message
            says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()

    # Find the worksheet
    ws_elem = None
    for ws in root.findall(".//worksheet"):
        if ws.get("name") == params.worksheet_name:
            ws_elem = ws
            break

    if ws_elem is None:
        avail = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
        raise ToolFailure(
            f"Worksheet '{params.worksheet_name}' not found.\n"
            f"Available: {', '.join(avail)}"
        )

    # Tableau doesn't open a workbook without a worksheet
    if len(root.findall("./worksheets/worksheet")) <= 1:
        raise ToolFailure(
            f"'{params.worksheet_name}' is the workbook's only worksheet;"
            " a workbook keeps at least one."
        )

    name = params.worksheet_name
    before = {a: _action_sheets(root, a) for a in _workbook_actions(root)}

    ws_parent = ws_elem.getparent()
    if ws_parent is not None:
        ws_parent.remove(ws_elem)

    # A dashboard of the same name has a window of class "dashboard"
    window_removed = False
    for win in root.findall(".//window"):
        if win.get("class") == "worksheet" and win.get("name") == name:
            parent = win.getparent()
            if parent is not None:
                parent.remove(win)
            window_removed = True
            break

    # Dashboards and stories that lost a zone, in document order
    boards: dict[str, str] = {}
    targets = [
        z
        for z in root.findall(".//zone")
        if z.get("name") == name and z.getparent() is not None
    ]
    for zone in targets:
        board = next(zone.iterancestors("dashboard"), None)
        if board is not None:
            kind = "story" if board.get("type") == "storyboard" else "dashboard"
            boards[board.get("name", "")] = kind
    zones = len(targets)
    # All at once, so each container is repaired once, after its last removal
    repairs = _remove_zones(targets)

    for vp in root.findall(".//viewpoint"):
        if vp.get("name") == name:
            parent = vp.getparent()
            if parent is not None:
                parent.remove(vp)

    # Drop the worksheet from actions; remove actions left without sheets
    actions = _remove_sheet_refs(root, name, before)

    removed = _remove_thumbnails(root, [name, *boards])
    labels = [f"'{name}'"] if name in removed else []
    labels += [
        f"{kind} '{board_name}'"
        for board_name, kind in boards.items()
        if board_name in removed and board_name != name
    ]
    if not labels:
        preview = ""
    elif labels == [f"'{name}'"]:
        preview = "preview image"
    else:
        noun = "preview images of " if len(labels) > 1 else "preview image of "
        preview = noun + _and_join(labels)

    _store_workbook(params.file_path, tree)

    return _reply(
        f"Removed worksheet '{name}'.",
        _also(
            "removed",
            [
                "window" if window_removed else "",
                _count(zones, "dashboard item"),
                _count(actions, "action"),
                preview,
            ],
        ),
        *repairs,
    )
