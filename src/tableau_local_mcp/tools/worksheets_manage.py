"""MCP tools that list, rename, remove, title and size worksheets."""

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.action_xml import (
    _action_sheets,
    _check_sheet_rename,
    _remove_sheet_refs,
    _rename_sheet_refs,
    _workbook_actions,
)
from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_xml import _set_layout_title
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.worksheet_xml import _worksheet_window


class ListWorksheetsInput(BaseModel):
    """Input for listing a workbook's worksheets."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )


@mcp.tool(
    name="tableau_list_worksheets",
    description="List all worksheets in a workbook with basic info (name, mark type, datasource).",
)
async def tableau_list_worksheets(params: ListWorksheetsInput) -> str:
    """List the worksheets with their mark type and datasource.

    Returns:
        Markdown result, or an error message.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()

        worksheets = root.findall(".//worksheet")
        if not worksheets:
            return "No worksheets found."

        lines = [f"**Worksheets ({len(worksheets)}):**\n"]
        for ws in worksheets:
            name = ws.get("name", "?")
            mark = "?"
            for pane in ws.findall(".//pane"):
                mark_el = pane.find("mark")
                if mark_el is not None:
                    mark = mark_el.get("class", "Automatic")
                    break
            ds_deps = ws.findall(".//datasource-dependencies")
            ds_name = ds_deps[0].get("datasource", "?") if ds_deps else "?"
            lines.append(f"- **{name}** (mark: {mark}, ds: {ds_name})")

        return "\n".join(lines)
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class RenameWorksheetInput(BaseModel):
    """Input for renaming a worksheet."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    old_name: str = Field(
        ..., description="Current name of the worksheet", min_length=1
    )
    new_name: str = Field(
        ..., description="New name for the worksheet", min_length=1, max_length=200
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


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
    """Rename a worksheet and update all references throughout the workbook.

    Updates the worksheet name and finds all places that reference it:
    dashboard zones, actions (source/target), and window elements. This
    ensures the workbook remains consistent after the rename.

    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, old_name, and new_name.

    Returns:
        str: Confirmation with count of updated references.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()
        old_name = params.old_name
        new_name = params.new_name

        target_ws = None
        for ws in root.findall(".//worksheet"):
            if ws.get("name", "") == old_name:
                target_ws = ws
                break
        if target_ws is None:
            for ws in root.findall(".//worksheet"):
                if ws.get("name", "").lower() == old_name.lower():
                    target_ws = ws
                    old_name = ws.get("name", "")
                    break
        if target_ws is None:
            available = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
            return (
                f"Error: Worksheet '{old_name}' not found."
                f" Available: {', '.join(available)}"
            )

        for ws in root.findall(".//worksheet"):
            if ws.get("name", "").lower() == new_name.lower() and ws is not target_ws:
                return f"Error: A worksheet named '{new_name}' already exists."

        try:
            _check_sheet_rename(root, old_name, new_name)
        except ValueError as e:
            return f"Error: {e}"

        ref_count = 0

        target_ws.set("name", new_name)
        ref_count += 1

        for zone in root.findall(".//zone"):
            if zone.get("name") == old_name:
                zone.set("name", new_name)
                ref_count += 1
            if zone.get("param") == old_name:
                zone.set("param", new_name)
                ref_count += 1

        ref_count += _rename_sheet_refs(root, old_name, new_name)

        for window in root.findall(".//window"):
            if window.get("name") == old_name:
                window.set("name", new_name)
                ref_count += 1
            for viewpoint in window.findall(".//viewpoint"):
                if viewpoint.get("name") == old_name:
                    viewpoint.set("name", new_name)
                    ref_count += 1

        _store_workbook(params.filepath, tree)

        return (
            f"Successfully renamed worksheet '{old_name}' → '{new_name}'.\n\n"
            f"**Updated {ref_count} references** across the workbook "
            f"(worksheet element, dashboard zones, actions, windows).\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )

    except Exception as e:
        return f"Error renaming worksheet: {type(e).__name__}: {e}"


class RemoveWorksheetInput(BaseModel):
    """Input for removing a worksheet."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(
        ..., description="Name of the worksheet to remove", min_length=1
    )


@mcp.tool(
    name="tableau_remove_worksheet",
    description=(
        "Remove a worksheet and clean up all references (dashboard zones, actions,"
        " windows). The workbook's only worksheet can't be removed."
    ),
)
async def tableau_remove_worksheet(params: RemoveWorksheetInput) -> str:
    """Remove a worksheet and the references to it; the only worksheet stays.

    Returns:
        Markdown result, or an error message.
    """
    try:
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
            return f"Error: Worksheet '{params.worksheet_name}' not found.\nAvailable: {', '.join(avail)}"

        # Tableau doesn't open a workbook without a worksheet
        if len(root.findall("./worksheets/worksheet")) <= 1:
            return (
                f"Error: '{params.worksheet_name}' is the workbook's only worksheet;"
                " a workbook keeps at least one."
            )

        removed_refs = []
        before = {a: _action_sheets(root, a) for a in _workbook_actions(root)}

        # 1. Remove the worksheet element itself
        ws_parent = ws_elem.getparent()
        if ws_parent is not None:
            ws_parent.remove(ws_elem)
            removed_refs.append("worksheet element")

        # 2. Remove window entry
        for win in root.findall(".//window"):
            if win.get("name") == params.worksheet_name:
                parent = win.getparent()
                if parent is not None:
                    parent.remove(win)
                removed_refs.append("window entry")
                break

        # 3. Remove dashboard zones referencing this worksheet
        zone_count = 0
        for zone in root.findall(".//zone"):
            if zone.get("name") == params.worksheet_name:
                parent = zone.getparent()
                if parent is not None:
                    parent.remove(zone)
                    zone_count += 1
        if zone_count:
            removed_refs.append(f"{zone_count} dashboard zone(s)")

        # 4. Remove viewpoints referencing this worksheet
        vp_count = 0
        for vp in root.findall(".//viewpoint"):
            if vp.get("name") == params.worksheet_name:
                parent = vp.getparent()
                if parent is not None:
                    parent.remove(vp)
                vp_count += 1
        if vp_count:
            removed_refs.append(f"{vp_count} viewpoint(s)")

        # 5. Drop the worksheet from actions; remove actions left without sheets
        action_count = _remove_sheet_refs(root, params.worksheet_name, before)
        if action_count:
            removed_refs.append(f"{action_count} action(s)")

        _store_workbook(params.filepath, tree)

        return (
            f"✅ Removed worksheet **{params.worksheet_name}**\n\n"
            f"**Cleaned up:** {', '.join(removed_refs)}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetWorksheetTitleInput(BaseModel):
    """Input for setting or hiding a worksheet title."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    title_text: str = Field(
        ...,
        description="Title text. Use <field> placeholders for dynamic fields (e.g., '<Sheet Name>').",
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
            "Set True to hide the title in the worksheet and on dashboards;"
            " setting a title shows it again"
        ),
    )


def _hide_title(root: etree._Element, ws_name: str) -> None:
    """Drop the title card from the sheet's window and hide the title on dashboards.

    A strip left without cards goes too; every dashboard zone showing the sheet gets
    ``show-title='false'``.
    """
    win = _worksheet_window(root, ws_name)
    for card in [c for c in win.iter("card") if c.get("type") == "title"]:
        strip = card.getparent()
        if strip is None:
            continue
        strip.remove(card)
        edge = strip.getparent()
        if len(strip) == 0 and edge is not None:
            edge.remove(strip)
    for zone in root.iter("zone"):
        if zone.get("name") == ws_name:
            zone.set("show-title", "false")


def _show_title(root: etree._Element, ws_name: str) -> None:
    """Undo ``_hide_title``: the title card back on the window's top edge, zones shown.

    The card goes into a new ``<strip size='0'>`` at the end of the top edge, as a new
    window holds it, only when the window has no title card.
    """
    win = _worksheet_window(root, ws_name)
    if not any(c.get("type") == "title" for c in win.iter("card")):
        cards = win.find("cards")
        if cards is not None:
            top = next(
                (e for e in cards.findall("edge") if e.get("name") == "top"), None
            )
            if top is None:
                top = etree.SubElement(cards, "edge")
                top.set("name", "top")
            strip = etree.SubElement(top, "strip")
            strip.set("size", "0")
            etree.SubElement(strip, "card").set("type", "title")
    for zone in root.iter("zone"):
        if zone.get("name") == ws_name and zone.get("show-title") == "false":
            del zone.attrib["show-title"]


@mcp.tool(
    name="tableau_set_worksheet_title",
    description=(
        "Set or hide a worksheet title with formatted text, font, size, and color."
        " hide_title hides it in the worksheet and on dashboards; setting a title"
        " shows it again."
    ),
)
async def tableau_set_worksheet_title(params: SetWorksheetTitleInput) -> str:
    """Set or hide a worksheet title.

    The title goes to ``<layout-options><title>``, the worksheet's first child.
    Hiding removes the title card from the sheet's window and sets
    ``show-title='false'`` on the dashboard zones showing the sheet; setting a title
    restores both.

    Returns:
        Markdown result, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        if params.hide_title:
            _hide_title(root, params.worksheet_name)
            _store_workbook(params.filepath, tree)
            return (
                f"✅ Hidden title on **{params.worksheet_name}**\n\n"
                f"**Important:** Call `tableau_save_workbook` to persist."
            )

        try:
            _set_layout_title(
                ws,
                params.title_text,
                params.font_size,
                params.font_color,
                params.font_name,
            )
        except ValueError as e:
            return f"Error: {e}"
        _show_title(root, params.worksheet_name)

        _store_workbook(params.filepath, tree)
        return (
            f'✅ Set title on **{params.worksheet_name}**: "{params.title_text}"\n\n'
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetWorksheetSizeInput(BaseModel):
    """Input for setting a worksheet's size mode."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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
)
async def tableau_set_worksheet_size(params: SetWorksheetSizeInput) -> str:
    """Set a worksheet's size mode.

    The mode goes to ``<viewpoint><zoom type=…/>`` in the sheet's window (created when
    missing); ``standard`` removes the zoom.

    Returns:
        Markdown result, or an error message.
    """
    try:
        fit = params.fit.lower()
        if fit == "fixed":
            return (
                "Error: A fixed worksheet size has no form in the workbook;"
                " use a dashboard size."
            )
        if fit not in _ZOOM:
            return f"Error: Invalid fit. Use: {', '.join(_ZOOM)}"

        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        if not any(
            w.get("name") == params.worksheet_name for w in root.iter("worksheet")
        ):
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        win = _worksheet_window(root, params.worksheet_name)
        if not _set_zoom(win, _ZOOM[fit]):
            return (
                f"**{params.worksheet_name}** already has the standard size;"
                " nothing changed."
            )

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Set size mode on **{params.worksheet_name}** → **{params.fit}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
