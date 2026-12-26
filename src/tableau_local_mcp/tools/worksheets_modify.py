"""MCP tools that change a worksheet's shelves and mark type."""

import re
from typing import Any

from lxml import etree
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_xml import _remove_layout_title, _set_layout_title
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import (
    _TABLE_ORDER,
    _add_dependencies,
    _first_pane,
    _mark_class,
    _show_title,
)
from tableau_local_mcp.xml_helpers import (
    _PREFIX_TO_DERIVATION,
    _build_shelf,
    _find_ws_datasource,
    _insert_after_last,
    _insert_in_order,
    _resolve_field_full,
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


class ModifyWorksheetInput(BaseModel):
    """Input for changing a worksheet's mark type, title or shelves."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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


@mcp.tool(
    name="tableau_modify_worksheet",
    description=(
        "Modify an existing worksheet: change mark type, update title, "
        "add fields to Rows/Columns shelves, or clear shelves."
    ),
)
async def tableau_modify_worksheet(params: ModifyWorksheetInput) -> str:
    """Change a worksheet's mark type, title or shelves.

    Returns:
        Markdown result, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        # Find worksheet
        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            avail = [w.get("name", "?") for w in root.findall(".//worksheet")]
            return f"Error: Worksheet '{params.worksheet_name}' not found.\nAvailable: {', '.join(avail)}"

        table = ws.find(".//table")
        if table is None:
            return "Error: No table element in worksheet."

        changes = []

        # 1. Change mark type
        if params.mark_type:
            try:
                mark_class = _mark_class(params.mark_type)
            except ValueError as e:
                return f"Error: {e}"

            _set_mark_class(table, mark_class)
            changes.append(f"Mark type → {mark_class}")

        # 2. Change title
        if params.title is not None:
            if params.title == "":
                _remove_layout_title(ws)
                changes.append("Title cleared")
            else:
                _set_layout_title(ws, params.title)
                # A title hidden by tableau_set_worksheet_title shows again
                _show_title(root, params.worksheet_name)
                changes.append(f"Title → '{params.title}'")

        # 3. Handle Rows/Cols modifications
        if params.add_rows or params.add_cols or params.clear_rows or params.clear_cols:
            ds, ds_name = _find_ws_datasource(root, ws, params.datasource_name)

            # Resolve every field before touching a shelf
            shelves: list[tuple[str, str, bool, list[str], list[dict[str, Any]]]] = []
            for tag, label, clear, fields in (
                ("rows", "Rows", params.clear_rows, params.add_rows or []),
                ("cols", "Columns", params.clear_cols, params.add_cols or []),
            ):
                infos = []
                for f in fields:
                    info = _resolve_field_full(f, ds, ds_name)
                    if info is None:
                        return f"Error: Field '{f}' not found in datasource."
                    infos.append(info)
                shelves.append((tag, label, clear, fields, infos))

            added: list[dict[str, Any]] = []
            for tag, label, clear, fields, infos in shelves:
                shelf_el = table.find(tag)
                if clear and shelf_el is not None:
                    shelf_el.text = None
                    changes.append(f"{label} cleared")
                if not infos:
                    continue
                if shelf_el is None:
                    shelf_el = _insert_in_order(table, tag, _TABLE_ORDER)
                refs = [str(i["qualified_ref"]) for i in infos]
                current = shelf_el.text.strip() if shelf_el.text else ""
                # A nested shelf (a / b) becomes ((a / b) / c)
                shelf_el.text = _build_shelf([current, *refs] if current else refs)
                added.extend(infos)
                changes.append(f"Added to {label}: {', '.join(fields)}")

            if added:
                view = table.find("view")
                if view is None:
                    view = _insert_in_order(table, "view", _TABLE_ORDER)
                _add_dependencies(view, ds, added)

        if not changes:
            return "No changes specified. Provide mark_type, title, add_rows, add_cols, clear_rows, or clear_cols."

        _store_workbook(params.filepath, tree)

        return (
            f"✅ Modified worksheet **{params.worksheet_name}**\n\n"
            f"**Changes:**\n" + "\n".join(f"- {c}" for c in changes) + "\n\n"
            "**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class ReorderShelvesInput(BaseModel):
    """Input for replacing the contents of a worksheet's Rows and Columns shelves."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    rows: list[str] | None = Field(
        default=None,
        description="New ordered list of fields for Rows shelf (e.g., ['Category', 'Sub-Category'])",
    )
    cols: list[str] | None = Field(
        default=None,
        description="New ordered list of fields for Columns shelf (e.g., ['yr:Order Date:ok', 'Sales'])",
    )


_QUALIFIED_REF = re.compile(r"\[([^\]]+)\]\.\[([^\]]+)\]")


def _check_prefix(field: str, info: dict[str, Any]) -> None:
    """Check that the field's prefix has a known derivation.

    Without one, the dependency would be a column-instance whose name says e.g.
    'Hour' while its derivation says 'None'.

    Raises:
        ValueError: For a prefix not in _PREFIX_TO_DERIVATION.
    """
    if info["prefix"] not in _PREFIX_TO_DERIVATION:
        raise ValueError(
            f"Field '{field}' has the unknown prefix '{info['prefix']}'. "
            f"Use: {', '.join(_PREFIX_TO_DERIVATION)}"
        )


def _shelf_ref(
    root: etree._Element, field: str, ds: etree._Element, ds_name: str
) -> tuple[str, dict[str, Any], etree._Element] | None:
    """Resolve a shelf entry: a qualified [ds].[field] ref is kept if its field exists.

    Anything else, bracketed or not, is resolved in the worksheet's datasource. The
    info of a qualified ``prefix:name:suffix`` ref names the instance as the shelf
    does, so its dependency matches the ref; a table-calc ref (e.g.
    ``pcto:sum:Amount:qk``) takes derivation and type of its base field, the last
    three parts. A prefix without a known derivation raises _check_prefix's
    ValueError.

    Returns:
        (ref to write, info of _resolve_field_full, datasource element), or None when
        the field doesn't exist.
    """
    match = _QUALIFIED_REF.fullmatch(field)
    if match is None:
        info = _resolve_field_full(field, ds, ds_name)
        if info is None:
            return None
        _check_prefix(field, info)
        return str(info["qualified_ref"]), info, ds
    ref_ds, ref_field = match.groups()
    # prefix:name:suffix, possibly with a table-calc prefix in front
    parts = ref_field.split(":")
    base = ":".join(parts[-3:]) if len(parts) >= 3 else parts[0]
    for candidate in root.findall("datasources/datasource"):
        if candidate.get("name") == ref_ds:
            found = _resolve_field_full(base, candidate, ref_ds)
            if found is None:
                return None
            if len(parts) < 3:
                return field, found, candidate
            _check_prefix(field, found)
            info = {**found, "qualified_name": f"[{ref_field}]", "qualified_ref": field}
            return field, info, candidate
    return None


@mcp.tool(
    name="tableau_reorder_shelves",
    description=(
        "Reorder fields on the Rows and Columns shelves. Provide a new ordered list of field names. "
        "Fields are auto-resolved to their qualified Tableau references."
    ),
)
async def tableau_reorder_shelves(params: ReorderShelvesInput) -> str:
    """Replace the fields on a worksheet's Rows and Columns shelves.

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

        table = ws.find(".//table")
        if table is None:
            return "Error: No table element."

        ds, ds_name = _find_ws_datasource(root, ws)

        # Resolve every field before touching the tree, so an unknown field
        # fails the call without changing either shelf.
        shelves: list[tuple[str, str, list[str], list[str]]] = []
        # Datasource name -> (datasource, infos of its fields), for the dependencies
        used: dict[str, tuple[etree._Element, list[dict[str, Any]]]] = {}
        for tag, label, fields in (
            ("rows", "Rows", params.rows),
            ("cols", "Cols", params.cols),
        ):
            if fields is None:
                continue
            refs = []
            for f in fields:
                try:
                    resolved = _shelf_ref(root, f, ds, ds_name)
                except ValueError as e:
                    return f"Error: {e}"
                if resolved is None:
                    return f"Error: Field '{f}' not found in datasource."
                ref, info, ref_ds = resolved
                refs.append(ref)
                used.setdefault(ref_ds.get("name", ""), (ref_ds, []))[1].append(info)
            shelves.append((tag, label, fields, refs))

        if not shelves:
            return "No changes specified. Provide rows or cols."

        changes = []
        for tag, label, fields, refs in shelves:
            shelf_el = table.find(tag)
            if shelf_el is None:
                shelf_el = _insert_in_order(table, tag, _TABLE_ORDER)
            shelf_el.text = _build_shelf(refs) or None
            changes.append(f"{label} → {' / '.join(fields)}")

        if used:
            view = table.find("view")
            if view is None:
                view = _insert_in_order(table, "view", _TABLE_ORDER)
            for ref_ds, infos in used.values():
                _add_dependencies(view, ref_ds, infos)

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Reordered shelves on **{params.worksheet_name}**\n\n"
            + "\n".join(f"- {c}" for c in changes)
            + "\n\n"
            "**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SwapRowsColsInput(BaseModel):
    """Input for swapping a worksheet's Rows and Columns shelves."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")


@mcp.tool(
    name="tableau_swap_rows_cols",
    description="Swap the Rows and Columns shelves on a worksheet (transpose the view).",
)
async def tableau_swap_rows_cols(params: SwapRowsColsInput) -> str:
    """Swap a worksheet's Rows and Columns shelves.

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

        table = ws.find(".//table")
        if table is None:
            return "Error: No table element."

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
        return (
            f"✅ Swapped Rows ↔ Columns on **{params.worksheet_name}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetMarkTypeInput(BaseModel):
    """Input for setting a worksheet's mark type."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    mark_type: str = Field(
        ...,
        description="Mark type: 'Automatic', 'Bar', 'Line', 'Area', 'Circle', 'Square', 'Shape', 'Pie', 'Gantt Bar', 'Text', 'Map', 'Polygon', 'Density'",
    )


@mcp.tool(
    name="tableau_set_mark_type",
    description="Change the mark type of a worksheet (Bar, Line, Area, Circle, Square, Shape, Pie, Gantt Bar, Text, Map, Polygon, Density, Automatic).",
)
async def tableau_set_mark_type(params: SetMarkTypeInput) -> str:
    """Set the mark type of every pane in a worksheet.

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

        table = ws.find(".//table")
        if table is None:
            return "Error: No table element."

        try:
            mt = _mark_class(params.mark_type)
        except ValueError as e:
            return f"Error: {e}"

        _set_mark_class(table, mt)

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Set mark type on **{params.worksheet_name}** → **{mt}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
