"""MCP tools that change a worksheet's shelves and mark type."""

from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, Field

from tableau_local_mcp.action_xml import _dashboard_sheets
from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _remove_layout_title, _set_layout_title
from tableau_local_mcp.field_lookup import _add_dependencies
from tableau_local_mcp.field_refs import (
    _TABLE_CALC_PREFIXES,
    _check_prefix,
    _resolve_any_field,
    _resolve_sheet_field,
)
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _mark_note, _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import (
    _TABLE_ORDER,
    _datasource_note,
    _first_pane,
    _is_hidden,
    _mark_class,
    _pie_without_angle,
    _show_title,
    _worksheet_window,
)
from tableau_local_mcp.xml_helpers import _build_shelf, _find_ws_datasource
from tableau_local_mcp.xml_order import (
    _declare_marks,
    _insert_after_last,
    _insert_in_order,
)

_NO_ANGLE_NOTE = (
    "The pie has no angle; add one with tableau_add_encoding (type 'angle')."
)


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


def _worksheet_table(
    root: etree._Element, worksheet_name: str, list_available: bool = False
) -> tuple[etree._Element, etree._Element]:
    """Find a worksheet by name and its <table>.

    ``list_available`` adds the workbook's worksheet names to the not-found message.

    Returns:
        (worksheet element, its table element).

    Raises:
        ToolFailure: If the worksheet is not found or has no table; the message says
            why.
    """
    ws = next(
        (w for w in root.findall(".//worksheet") if w.get("name") == worksheet_name),
        None,
    )
    if ws is None:
        message = f"Worksheet '{worksheet_name}' not found."
        if list_available:
            avail = [w.get("name", "?") for w in root.findall(".//worksheet")]
            message += f"\nAvailable: {', '.join(avail)}"
        raise ToolFailure(message)
    table = ws.find(".//table")
    if table is None:
        raise ToolFailure("No table element in worksheet.")
    return ws, table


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


class ModifyWorksheetInput(BaseModel):
    """Input for changing a worksheet's mark type, title or shelves."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet to modify")
    mark_type: str | None = Field(
        default=None,
        description="New mark type: Automatic, Bar, Line, Area, Circle, Square, Shape, Pie, Gantt Bar, Text, Map, Polygon, Density",
    )
    title: str | None = Field(
        default=None,
        description=(
            "New worksheet title text, which also shows a hidden title"
            " (use '' to clear title)"
        ),
    )
    add_rows: list[str] | None = Field(
        default=None, description="Field names to ADD to Rows shelf"
    )
    add_cols: list[str] | None = Field(
        default=None, description="Field names to ADD to Columns shelf"
    )
    clear_rows: bool = Field(
        default=False,
        description="Clear all fields from Rows shelf before adding new ones",
    )
    clear_cols: bool = Field(
        default=False,
        description="Clear all fields from Columns shelf before adding new ones",
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto if only one)"
    )
    hidden: bool | None = Field(
        default=None, description="True hides the sheet's tab, false shows it"
    )


@mcp.tool(
    name="tableau_modify_worksheet",
    description=(
        "Modify an existing worksheet: change mark type, update title, "
        "add fields to Rows/Columns shelves, clear shelves, or show or hide it."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=False),
)
async def tableau_modify_worksheet(params: ModifyWorksheetInput) -> str:
    """Change a worksheet's mark type, title or shelves.

    Returns:
        One line naming the worksheet, with notes on a mark class written under
        another name, a pie without an angle, a hidden sheet no dashboard shows, and
        the datasource the fields
        were added from when the tool picked it among several.

    Raises:
        ToolFailure: If a field is not found, no change is given, or hiding the sheet
            would leave no visible tab; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    ws, table = _worksheet_table(root, params.worksheet_name, list_available=True)

    name = params.worksheet_name
    # Checked before any change, so a refused call changes nothing
    if params.hidden and not _other_visible_tab(root, name):
        raise ToolFailure(f"Hiding '{name}' would leave no visible sheet or dashboard.")

    changed = False
    notes: list[str] = []

    # 1. Change mark type
    if params.mark_type:
        mark_class = _mark_class(params.mark_type)
        _set_mark_class(table, mark_class)
        _declare_marks(root, mark_class)
        changed = True
        notes.append(_mark_note(params.mark_type, mark_class))
        if _pie_without_angle(table):
            notes.append(_NO_ANGLE_NOTE)

    # 2. Change title
    if params.title is not None:
        if params.title == "":
            _remove_layout_title(ws)
        else:
            _set_layout_title(ws, params.title)
            # A title hidden by tableau_set_worksheet_title shows again
            _show_title(root, params.worksheet_name)
        changed = True

    # 3. Handle Rows/Cols modifications
    if params.add_rows or params.add_cols or params.clear_rows or params.clear_cols:
        ds, _ = _find_ws_datasource(root, ws, params.datasource_name)

        # Resolve every field before touching a shelf
        shelves: list[tuple[str, bool, list[dict[str, Any]]]] = []
        for tag, clear, fields in (
            ("rows", params.clear_rows, params.add_rows or []),
            ("cols", params.clear_cols, params.add_cols or []),
        ):
            infos = []
            for f in fields:
                info = _resolve_sheet_field(root, f, ds, ds_param=True)
                if info is None:
                    raise ToolFailure(f"Field '{f}' not found in datasource.")
                infos.append(info)
            shelves.append((tag, clear, infos))

        added: list[dict[str, Any]] = []
        for tag, clear, infos in shelves:
            shelf_el = table.find(tag)
            if clear and shelf_el is not None:
                shelf_el.text = None
                changed = True
            if not infos:
                continue
            if shelf_el is None:
                shelf_el = _insert_in_order(table, tag, _TABLE_ORDER)
            refs = [str(i["qualified_ref"]) for i in infos]
            current = shelf_el.text.strip() if shelf_el.text else ""
            # A nested shelf (a / b) becomes ((a / b) / c)
            shelf_el.text = _build_shelf([current, *refs] if current else refs)
            added.extend(infos)
            changed = True

        if added:
            view = table.find("view")
            if view is None:
                view = _insert_in_order(table, "view", _TABLE_ORDER)
            notes += _add_dependencies(view, ds, added)
            # Only a call that adds fields used the datasource it picked
            notes.append(_datasource_note(root, params.datasource_name, ds))

    # 4. Show or hide the sheet's tab; a new window gets the requested state
    if params.hidden is not None:
        win = _worksheet_window(root, name, hidden=params.hidden)
        if params.hidden:
            win.set("hidden", "true")
        else:
            win.attrib.pop("hidden", "")
        changed = True
        if params.hidden and not _on_a_dashboard(root, name):
            notes.append("No dashboard shows this sheet, so it is visible nowhere.")

    if not changed:
        raise ToolFailure(
            "No changes specified. Provide mark_type, title, add_rows, add_cols,"
            " clear_rows, clear_cols, or hidden."
        )

    _store_workbook(params.filepath, tree)
    return _reply(f"Modified worksheet '{name}'.", *notes)


class ReorderShelvesInput(BaseModel):
    """Input for replacing the contents of a worksheet's Rows and Columns shelves."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    rows: list[str] | None = Field(
        default=None,
        description="New ordered list of fields for Rows shelf (e.g., ['Category', 'Sub-Category'])",
    )
    cols: list[str] | None = Field(
        default=None,
        description="New ordered list of fields for Columns shelf (e.g., ['yr:Order Date:ok', 'Sales'])",
    )


def _shelf_ref(
    root: etree._Element, field: str, ds: etree._Element
) -> tuple[str, dict[str, Any], etree._Element] | None:
    """Resolve a shelf entry in the datasource it names, else in the worksheet's.

    Any datasource of the workbook is allowed, because a sheet may blend two. The
    reference names the datasource by its internal name, also when the input gives
    its caption. A table-calc form (e.g. ``pcto:sum:Amount:qk``) keeps its instance
    name and number (``:2``) and takes derivation and type of its base prefix; outer
    prefixes must be table-calc prefixes. A Parameters field named without a
    qualifier is kept as ``[Parameters].[name]``. An unknown datasource or a prefix
    that isn't allowed raises the ToolFailure of _resolve_any_field or _check_prefix.

    Returns:
        (ref to write, info of _resolve_field_full, datasource element), or None when
        the field doesn't exist.
    """
    target, info = _resolve_any_field(root, field, ds)
    if info is None:
        return None
    _check_prefix(field, info["base_prefix"])
    for outer in info["prefixes"][:-1]:
        _check_prefix(field, outer, _TABLE_CALC_PREFIXES)
    if target.get("name") == "Parameters" and not info["explicit"]:
        return f"[Parameters].{info['column_elem'].get('name')}", info, target
    if info["number"]:
        name = f"{info['qualified_name'][:-1]}{info['number']}]"
        ref = f"{info['qualified_ref'][:-1]}{info['number']}]"
        info = {**info, "qualified_name": name, "qualified_ref": ref}
    return str(info["qualified_ref"]), info, target


@mcp.tool(
    name="tableau_reorder_shelves",
    description=(
        "Reorder fields on the Rows and Columns shelves. Provide a new ordered list of field names. "
        "Fields are auto-resolved to their qualified Tableau references."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_reorder_shelves(params: ReorderShelvesInput) -> str:
    """Replace the fields on a worksheet's Rows and Columns shelves.

    Returns:
        One line naming the worksheet.

    Raises:
        ToolFailure: If a field is not found or neither shelf is given; the message
            says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    ws, table = _worksheet_table(root, params.worksheet_name)

    ds, _ = _find_ws_datasource(root, ws)

    # Resolve every field before touching the tree, so an unknown field
    # fails the call without changing either shelf.
    shelves: list[tuple[str, list[str]]] = []
    # Datasource name -> (datasource, infos of its fields), for the dependencies
    used: dict[str, tuple[etree._Element, list[dict[str, Any]]]] = {}
    for tag, fields in (("rows", params.rows), ("cols", params.cols)):
        if fields is None:
            continue
        refs = []
        for f in fields:
            resolved = _shelf_ref(root, f, ds)
            if resolved is None:
                raise ToolFailure(f"Field '{f}' not found in datasource.")
            ref, info, ref_ds = resolved
            refs.append(ref)
            used.setdefault(ref_ds.get("name", ""), (ref_ds, []))[1].append(info)
        shelves.append((tag, refs))

    if not shelves:
        raise ToolFailure("No changes specified. Provide rows or cols.")

    for tag, refs in shelves:
        shelf_el = table.find(tag)
        if shelf_el is None:
            shelf_el = _insert_in_order(table, tag, _TABLE_ORDER)
        shelf_el.text = _build_shelf(refs) or None

    notes: list[str] = []
    if used:
        view = table.find("view")
        if view is None:
            view = _insert_in_order(table, "view", _TABLE_ORDER)
        for ref_ds, infos in used.values():
            notes += _add_dependencies(view, ref_ds, infos)

    _store_workbook(params.filepath, tree)
    return _reply(f"Reordered shelves of '{params.worksheet_name}'.", *notes)


class SwapRowsColsInput(BaseModel):
    """Input for swapping a worksheet's Rows and Columns shelves."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")


@mcp.tool(
    name="tableau_swap_rows_cols",
    description="Swap the Rows and Columns shelves on a worksheet (transpose the view).",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=False),
)
async def tableau_swap_rows_cols(params: SwapRowsColsInput) -> str:
    """Swap a worksheet's Rows and Columns shelves.

    Returns:
        One line naming the worksheet.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    _, table = _worksheet_table(root, params.worksheet_name)

    rows_el = table.find("rows")
    cols_el = table.find("cols")

    rows_text = rows_el.text if rows_el is not None else None
    cols_text = cols_el.text if cols_el is not None else None

    if rows_el is None:
        rows_el = etree.SubElement(table, "rows")
    if cols_el is None:
        cols_el = etree.SubElement(table, "cols")

    rows_el.text = cols_text
    cols_el.text = rows_text

    _store_workbook(params.filepath, tree)
    return _reply(f"Swapped rows and columns of '{params.worksheet_name}'.")


class SetMarkTypeInput(BaseModel):
    """Input for setting a worksheet's mark type."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    mark_type: str = Field(
        ...,
        description="Mark type: 'Automatic', 'Bar', 'Line', 'Area', 'Circle', 'Square', 'Shape', 'Pie', 'Gantt Bar', 'Text', 'Map', 'Polygon', 'Density'",
    )


@mcp.tool(
    name="tableau_set_mark_type",
    description="Change the mark type of a worksheet (Bar, Line, Area, Circle, Square, Shape, Pie, Gantt Bar, Text, Map, Polygon, Density, Automatic).",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_mark_type(params: SetMarkTypeInput) -> str:
    """Set the mark type of every pane in a worksheet.

    Returns:
        One line naming the worksheet, with notes when the mark class is written
        under another name or a pie has no angle.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    _, table = _worksheet_table(root, params.worksheet_name)

    mt = _mark_class(params.mark_type)
    _set_mark_class(table, mt)
    _declare_marks(root, mt)

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Set mark type of '{params.worksheet_name}'.",
        _mark_note(params.mark_type, mt),
        _NO_ANGLE_NOTE if _pie_without_angle(table) else "",
    )
