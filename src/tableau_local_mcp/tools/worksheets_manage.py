"""MCP tools that list, rename, remove, title and size worksheets."""

from collections import Counter

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.action_xml import (
    _action_sheets,
    _check_sheet_rename,
    _remove_sheet_refs,
    _rename_sheet_refs,
    _workbook_actions,
)
from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _set_layout_title
from tableau_local_mcp.field_uses import _sheet_datasource
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _also, _count, _reply
from tableau_local_mcp.reply_stop import _fit
from tableau_local_mcp.sheet_refs import _remove_thumbnails, _rename_thumbnails
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.worksheet_xml import (
    _hide_title,
    _is_hidden,
    _show_title,
    _worksheet_window,
)
from tableau_local_mcp.xml_helpers import _check_sheet_name, _ds_label


class ListWorksheetsInput(BaseModel):
    """Input for listing a workbook's worksheets."""

    filepath: WorkbookPath


def _datasource_names(root: etree._Element) -> dict[str, str]:
    """Name each top-level datasource as the user sees it.

    Returns:
        Internal name -> caption; a caption that several datasources share gets
        the internal name added, ``caption (internal name)``.
    """
    labels = {
        ds.get("name", ""): _ds_label(ds)
        for ds in root.findall("./datasources/datasource")
    }
    counts = Counter(labels.values())
    return {
        name: f"{label} ({name})" if counts[label] > 1 else label
        for name, label in labels.items()
    }


def _sheet_line(
    root: etree._Element,
    ws: etree._Element,
    hidden: set[str],
    labels: dict[str, str],
) -> str:
    """Write one worksheet as ``name: hidden, mark, datasource``.

    The mark is the class of the first pane that has one; the datasource is the
    sheet's first one but Parameters. A part the sheet lacks is left out.

    Returns:
        The line, e.g. ``Sheet 2: hidden, Automatic, Sales``.
    """
    name = ws.get("name", "?")
    parts = ["hidden"] if name in hidden else []
    mark = next(
        (m for pane in ws.iter("pane") if (m := pane.find("mark")) is not None), None
    )
    if mark is not None:
        parts.append(mark.get("class", "Automatic"))
    ds = _sheet_datasource(root, ws)
    if ds is not None:
        parts.append(labels.get(ds.get("name", ""), _ds_label(ds)))
    return f"{name}: {', '.join(parts)}" if parts else name


@mcp.tool(
    name="tableau_list_worksheets",
    description=(
        "List the worksheets, one line each: name, hidden, mark type and the"
        " datasource caption."
    ),
    annotations=tool_labels(read_only=True, destructive=False, idempotent=True),
)
async def tableau_list_worksheets(params: ListWorksheetsInput) -> str:
    """List the worksheets with their mark type and datasource, marking hidden ones.

    Only the direct children of ``<worksheets>`` are listed: a story holds nested
    copies. A sheet is hidden when its ``<window class='worksheet'>`` is; windows are
    matched by ``get("name")`` because a dashboard can share the name and names can
    hold apostrophes, which an XPath literal can't.

    Returns:
        A count line, then one line per worksheet, ending in ``N of M shown`` when
        the stopping point is reached.
    """
    root = _parse_workbook(params.filepath).getroot()

    worksheets = root.findall("./worksheets/worksheet")
    if not worksheets:
        return "No worksheets found."

    hidden = {
        w.get("name", "")
        for w in root.findall("./windows/window[@class='worksheet']")
        if _is_hidden(w)
    }
    labels = _datasource_names(root)
    return _fit(
        [_sheet_line(root, ws, hidden, labels) for ws in worksheets],
        head=f"{len(worksheets)} worksheets",
    )


class RenameWorksheetInput(BaseModel):
    """Input for renaming a worksheet."""

    # No str_strip_whitespace: sheet names keep their outer spaces; WorkbookPath strips the path.
    model_config = ConfigDict(extra="forbid")
    filepath: WorkbookPath
    old_name: str = Field(
        ..., description="Current name of the worksheet", min_length=1
    )
    new_name: str = Field(
        ..., description="New name for the worksheet", min_length=1, max_length=200
    )


@mcp.tool(
    name="tableau_rename_worksheet",
    annotations=ToolAnnotations(
        title="Rename a Worksheet",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_rename_worksheet(params: RenameWorksheetInput) -> str:
    """Rename a worksheet and update its window, preview image, dashboard zones and actions.

    Args:
        params: Contains filepath, old_name, and new_name.

    Returns:
        str: One line naming what was updated besides the worksheet, or
        ``No change:`` when the worksheet already has the new name.

    Raises:
        ToolFailure: If the worksheet is not found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    old_name = params.old_name

    # Direct children of <worksheets> only: a story holds nested <worksheet>s
    worksheets = root.findall("./worksheets/worksheet")
    target_ws = None
    for ws in worksheets:
        if ws.get("name", "") == old_name:
            target_ws = ws
            break
    if target_ws is None:
        for ws in worksheets:
            if ws.get("name", "").lower() == old_name.lower():
                target_ws = ws
                old_name = ws.get("name", "")
                break
    if target_ws is None:
        available = [ws.get("name", "?") for ws in worksheets]
        raise ToolFailure(
            f"Worksheet '{old_name}' not found. Available: {', '.join(available)}"
        )

    new_name = _check_sheet_name(root, params.new_name, own=target_ws)
    _check_sheet_rename(root, old_name, new_name)

    if new_name == old_name:
        return _reply(f"No change: worksheet '{old_name}' already has this name.")

    # While the worksheet still has its old name: a dashboard of that name
    # keeps the old previews
    preview = _rename_thumbnails(root, old_name, new_name)
    target_ws.set("name", new_name)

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

    _store_workbook(params.filepath, tree)

    return _reply(
        f"Renamed worksheet '{old_name}' → '{new_name}'.",
        _also(
            "updated",
            [
                "window" if window_renamed else "",
                "preview image" if preview else "",
                _count(zones, "dashboard zone"),
                _count(actions, "action"),
            ],
        ),
    )


class RemoveWorksheetInput(BaseModel):
    """Input for removing a worksheet."""

    filepath: WorkbookPath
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
    name="tableau_remove_worksheet",
    description=(
        "Remove a worksheet with its window, dashboard zones and preview image, the"
        " previews of the dashboards that showed it, and the actions left without"
        " sheets. The workbook's only worksheet can't be removed."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_remove_worksheet(params: RemoveWorksheetInput) -> str:
    """Remove a worksheet and the references to it; the only worksheet stays.

    The previews of the worksheet and of every dashboard or story that lost a
    zone are deleted: they would show the removed sheet.

    Returns:
        One line naming what was removed besides the worksheet.

    Raises:
        ToolFailure: If the worksheet is not found or is the only one; the message
            says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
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
    zones = 0
    for zone in [z for z in root.findall(".//zone") if z.get("name") == name]:
        board = next(zone.iterancestors("dashboard"), None)
        if board is not None:
            kind = "story" if board.get("type") == "storyboard" else "dashboard"
            boards[board.get("name", "")] = kind
        parent = zone.getparent()
        if parent is not None:
            parent.remove(zone)
            zones += 1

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

    _store_workbook(params.filepath, tree)

    return _reply(
        f"Removed worksheet '{name}'.",
        _also(
            "removed",
            [
                "window" if window_removed else "",
                _count(zones, "dashboard zone"),
                _count(actions, "action"),
                preview,
            ],
        ),
    )


class SetWorksheetTitleInput(BaseModel):
    """Input for setting or hiding a worksheet title."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    title_text: str | None = Field(
        default=None,
        description=(
            "Title text; <field> placeholders such as '<Sheet Name>'."
            " Omit to keep the current text."
        ),
    )
    font_name: str | None = Field(
        default=None, description="Font name (e.g., 'Tableau Semibold')"
    )
    font_size: str | None = Field(default=None, description="Font size (e.g., '15')")
    font_color: str | None = Field(
        default=None, description="Font color hex (e.g., '#333333')"
    )
    hide_title: bool | None = Field(
        default=None,
        description=(
            "True hides the title in the worksheet and on dashboards,"
            " False shows it again"
        ),
    )


@mcp.tool(
    name="tableau_set_worksheet_title",
    description=(
        "Set, hide or show a worksheet title with font, size and color."
        " Without title_text the current text is kept."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_worksheet_title(params: SetWorksheetTitleInput) -> str:
    """Set, hide or show a worksheet title.

    Four rules: giving neither ``title_text`` nor ``hide_title`` is an error; font
    options without a non-empty ``title_text`` are an error; the text is written to
    ``<layout-options><title>`` (the worksheet's first child) when it is non-empty,
    or as an empty title when it is empty and ``hide_title`` is not given; a
    whitespace-only text counts as empty, as for text zones; then the title is hidden
    (``hide_title=True``) or shown (otherwise). Hiding removes the title card from the
    sheet's window and sets ``show-title='false'`` on the dashboard zones showing the
    sheet itself; showing undoes both. Filter cards and legends keep their own setting.
    All checks run before the workbook changes, so an error leaves it as it was.

    Returns:
        One line saying whether the title was set, hidden or shown, with a note when
        a hidden title can't be recorded in the sheet's window.

    Raises:
        ToolFailure: If font options come without title text, neither title_text nor
            hide_title is given, or the worksheet is not found; the message says why.
    """
    has_text = bool(params.title_text and params.title_text.strip())
    fonts = (params.font_name, params.font_size, params.font_color)
    if any(f is not None for f in fonts) and not has_text:
        raise ToolFailure("font_name, font_size and font_color need title_text.")
    if params.title_text is None and params.hide_title is None:
        raise ToolFailure("Give title_text, hide_title or both.")

    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    ws = None
    for w in root.findall(".//worksheet"):
        if w.get("name") == params.worksheet_name:
            ws = w
            break
    if ws is None:
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' not found.")

    text = params.title_text if has_text and params.title_text else ""
    write = has_text or (params.title_text is not None and params.hide_title is None)
    if write:
        _set_layout_title(
            ws,
            text,
            params.font_size,
            params.font_color,
            params.font_name,
        )
    note = ""
    if params.hide_title:
        if not _hide_title(root, params.worksheet_name):
            note = (
                "The sheet's window has no cards, so the hidden title is not"
                " recorded there; placing this sheet on a dashboard later shows its"
                " title again."
            )
    else:
        _show_title(root, params.worksheet_name)
    _store_workbook(params.filepath, tree)

    name = params.worksheet_name
    if write and params.hide_title:
        return _reply(f"Set and hid title of '{name}'.", note)
    if write:
        return _reply(f"Set title of '{name}'.")
    if params.hide_title:
        return _reply(f"Hid title of '{name}'. Its text is kept.", note)
    return _reply(f"Showed title of '{name}'. Its text is kept.")


class SetWorksheetSizeInput(BaseModel):
    """Input for setting a worksheet's size mode."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    fit: str = Field(
        default="standard",
        description="Size mode: 'standard', 'fit-width', 'fit-height' or 'entire-view'",
    )
    width: int | None = Field(
        default=None,
        description="Not supported: a worksheet has no fixed size; use a dashboard size",
    )
    height: int | None = Field(
        default=None,
        description="Not supported: a worksheet has no fixed size; use a dashboard size",
    )


# Size mode → <zoom type>; standard has no <zoom>
_ZOOM: dict[str, str | None] = {
    "standard": None,
    "fit-width": "fit-width",
    "fit-height": "fit-height",
    "entire-view": "entire-view",
}


def _set_zoom(win: etree._Element, zoom_type: str | None) -> bool:
    """Write ``<viewpoint><zoom type=…/></viewpoint>`` in a worksheet window.

    ``<viewpoint>`` goes between ``<cards>`` and ``<simple-id>``; ``<zoom>`` after an
    optional ``<current-page>``. ``None`` removes ``<zoom>``, and ``<viewpoint>`` when
    left empty.

    Returns:
        Whether the window changed.
    """
    vp = win.find("viewpoint")
    zoom = vp.find("zoom") if vp is not None else None
    if zoom_type is None:
        if vp is None or zoom is None:
            return False
        vp.remove(zoom)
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
    if zoom is None:
        zoom = etree.Element("zoom")
        page = vp.find("current-page")
        if page is not None:
            page.addnext(zoom)
        else:
            vp.insert(0, zoom)
    zoom.set("type", zoom_type)
    return True


@mcp.tool(
    name="tableau_set_worksheet_size",
    description=(
        "Set the worksheet size mode: standard, fit-width, fit-height or entire-view."
        " A fixed size is a dashboard setting."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_worksheet_size(params: SetWorksheetSizeInput) -> str:
    """Set a worksheet's size mode.

    The mode goes to ``<viewpoint><zoom type=…/>`` in the sheet's window (created when
    missing); ``standard`` removes the zoom.

    Returns:
        One line naming the worksheet, or ``No change:`` when it already has the
        standard size.

    Raises:
        ToolFailure: If the size mode is unknown or the worksheet is not found; the
            message says why.
    """
    fit = params.fit.lower()
    if fit == "fixed":
        raise ToolFailure(
            "A fixed worksheet size has no form in the workbook; use a dashboard size."
        )
    if fit not in _ZOOM:
        raise ToolFailure(f"Invalid fit. Use: {', '.join(_ZOOM)}")

    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    if not any(w.get("name") == params.worksheet_name for w in root.iter("worksheet")):
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' not found.")

    win = _worksheet_window(root, params.worksheet_name)
    if not _set_zoom(win, _ZOOM[fit]):
        return _reply(
            f"No change: worksheet '{params.worksheet_name}' already has the"
            " standard size."
        )

    _store_workbook(params.filepath, tree)
    return _reply(f"Set size of '{params.worksheet_name}'.")
