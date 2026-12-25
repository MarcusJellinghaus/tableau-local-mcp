"""MCP tools that change a worksheet's shelves and mark type."""

import os
import re

from lxml import etree
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit
from tableau_local_mcp.xml_helpers import (
    _build_shelf,
    _find_ws_datasource,
    _resolve_field_full,
)


class ModifyWorksheetInput(BaseModel):
    """Input for changing a worksheet's mark type, title or shelves."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet to modify")
    mark_type: str | None = Field(
        default=None,
        description="New mark type: Automatic, Bar, Line, Area, Circle, Square, Shape, Pie, Gantt Bar, Text, Map",
    )
    title: str | None = Field(
        default=None, description="New worksheet title text (use '' to clear title)"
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
            avail = [w.get("name") for w in root.findall(".//worksheet")]
            return f"Error: Worksheet '{params.worksheet_name}' not found.\nAvailable: {', '.join(avail)}"  # type: ignore[arg-type]  # a fallback name would change behaviour

        table = ws.find(".//table")
        if table is None:
            return "Error: No table element in worksheet."

        view = table.find("view")
        if view is None:
            return "Error: No view element in worksheet."

        changes = []

        # 1. Change mark type
        if params.mark_type:
            valid_marks = {
                "Automatic": "Automatic",
                "Bar": "Bar",
                "Line": "Line",
                "Area": "Area",
                "Circle": "Circle",
                "Square": "Square",
                "Shape": "Shape",
                "Pie": "Pie",
                "Gantt Bar": "Gantt Bar",
                "Text": "Text",
                "Map": "Map",
            }
            if params.mark_type not in valid_marks:
                return f"Error: Invalid mark type '{params.mark_type}'. Valid: {', '.join(valid_marks)}"

            mark = table.find(".//mark")
            if mark is None:
                # Find pane and add mark
                panes = table.findall(".//pane")
                if panes:
                    mark = etree.SubElement(panes[0], "mark")

            if mark is not None:
                mark.set("class", valid_marks[params.mark_type])
                changes.append(f"Mark type → {params.mark_type}")

        # 2. Change title
        if params.title is not None:
            # Find or create title element in layout
            layout = ws.find(".//layout")
            if layout is None:
                layout = etree.SubElement(ws, "layout")

            # Update title
            title_elem = layout.find("title")
            if params.title == "":
                # Clear title
                if title_elem is not None:
                    layout.remove(title_elem)
                changes.append("Title cleared")
            else:
                if title_elem is None:
                    title_elem = etree.SubElement(layout, "title")

                # Clear existing content
                for child in list(title_elem):
                    title_elem.remove(child)

                ft = etree.SubElement(title_elem, "formatted-text")
                run = etree.SubElement(ft, "run")
                run.text = params.title
                changes.append(f"Title → '{params.title}'")

        # 3. Handle Rows/Cols modifications
        if params.add_rows or params.add_cols or params.clear_rows or params.clear_cols:
            # Find datasource for field resolution
            datasources = root.findall(".//datasource[@caption]")
            if not datasources:
                datasources = [
                    d
                    for d in root.findall(".//datasource")
                    if d.get("name", "").startswith("federated.")
                ]

            ds = None
            if params.datasource_name:
                for d in datasources:
                    if (
                        d.get("caption") == params.datasource_name
                        or d.get("name") == params.datasource_name
                    ):
                        ds = d
                        break
            elif len(datasources) >= 1:
                ds = datasources[0]

            if ds is None:
                return "Error: Could not find datasource."

            ds_name = ds.get("name")

            # Build field lookup
            field_map = {}
            for col in ds.findall(".//column"):
                caption = col.get("caption", "")
                name = col.get("name", "").strip("[]")
                datatype = col.get("datatype", "string")
                role = col.get("role", "dimension")
                is_calc = col.find("calculation") is not None

                key = caption if caption else name
                field_map[key] = {
                    "name": name,
                    "datatype": datatype,
                    "role": role,
                    "is_calc": is_calc,
                }

            def _resolve_field_ref(field_name: str) -> str | None:
                """Resolve field name to qualified shelf reference.

                Returns:
                    The qualified reference, or None if the field is unknown.
                """
                info = field_map.get(field_name)
                if not info:
                    return None

                col_name = info["name"]
                role = info["role"]
                is_calc = info["is_calc"]
                datatype = info["datatype"]

                if role == "measure" or datatype in ("real", "integer"):
                    if is_calc:
                        return f"[{ds_name}].[usr:{col_name}:qk]"
                    else:
                        return f"[{ds_name}].[sum:{col_name}:qk]"
                else:
                    return f"[{ds_name}].[none:{col_name}:nk]"

            # Modify Rows
            # Rows is actually at table level as direct child or rows text
            rows_elem = table.find("rows")
            cols_elem = table.find("cols")

            if params.clear_rows and rows_elem is not None:
                rows_elem.text = ""
                changes.append("Rows cleared")

            if params.clear_cols and cols_elem is not None:
                cols_elem.text = ""
                changes.append("Columns cleared")

            if params.add_rows:
                if rows_elem is None:
                    rows_elem = etree.SubElement(table, "rows")
                    rows_elem.text = ""

                current = rows_elem.text.strip() if rows_elem.text else ""
                new_refs = []
                for f in params.add_rows:
                    ref = _resolve_field_ref(f)
                    if ref:
                        new_refs.append(ref)
                    else:
                        return f"Error: Field '{f}' not found in datasource."

                if current:
                    rows_elem.text = current + " " + " ".join(new_refs)
                else:
                    rows_elem.text = " ".join(new_refs)
                changes.append(f"Added to Rows: {', '.join(params.add_rows)}")

            if params.add_cols:
                if cols_elem is None:
                    cols_elem = etree.SubElement(table, "cols")
                    cols_elem.text = ""

                current = cols_elem.text.strip() if cols_elem.text else ""
                new_refs = []
                for f in params.add_cols:
                    ref = _resolve_field_ref(f)
                    if ref:
                        new_refs.append(ref)
                    else:
                        return f"Error: Field '{f}' not found in datasource."

                if current:
                    cols_elem.text = current + " " + " ".join(new_refs)
                else:
                    cols_elem.text = " ".join(new_refs)
                changes.append(f"Added to Columns: {', '.join(params.add_cols)}")

        if not changes:
            return "No changes specified. Provide mark_type, title, add_rows, add_cols, clear_rows, or clear_cols."

        _workbook_cache[os.path.expanduser(params.filepath)] = tree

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


def _shelf_ref(
    root: etree._Element, field: str, ds: etree._Element, ds_name: str
) -> str | None:
    """Resolve a shelf entry: a qualified [ds].[field] ref is kept if its field exists.

    Anything else, bracketed or not, is resolved in the worksheet's datasource.

    Returns:
        The qualified ref to write, or None when the field doesn't exist.
    """
    match = _QUALIFIED_REF.fullmatch(field)
    if match is None:
        info = _resolve_field_full(field, ds, ds_name)
        return None if info is None else str(info["qualified_ref"])
    ref_ds, ref_field = match.groups()
    # prefix:name:suffix, possibly with a table-calc prefix in front
    parts = ref_field.split(":")
    name = parts[-2] if len(parts) >= 3 else parts[0]
    for candidate in root.findall("datasources/datasource"):
        if candidate.get("name") == ref_ds:
            found = _resolve_field_full(name, candidate, ref_ds) is not None
            return field if found else None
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
        for tag, label, fields in (
            ("rows", "Rows", params.rows),
            ("cols", "Cols", params.cols),
        ):
            if fields is None:
                continue
            refs = []
            for f in fields:
                ref = _shelf_ref(root, f, ds, ds_name)
                if ref is None:
                    return f"Error: Field '{f}' not found in datasource."
                refs.append(ref)
            shelves.append((tag, label, fields, refs))

        if not shelves:
            return "No changes specified. Provide rows or cols."

        changes = []
        for tag, label, fields, refs in shelves:
            shelf_el = table.find(tag)
            if shelf_el is None:
                shelf_el = etree.SubElement(table, tag)
            shelf_el.text = _build_shelf(refs) or None
            changes.append(f"{label} → {' / '.join(fields)}")

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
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

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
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

        valid_types = {
            "automatic": "Automatic",
            "bar": "Bar",
            "line": "Line",
            "area": "Area",
            "circle": "Circle",
            "square": "Square",
            "shape": "Shape",
            "pie": "Pie",
            "gantt bar": "Gantt Bar",
            "text": "Text",
            "map": "Map",
            "polygon": "Polygon",
            "density": "Density",
        }
        mt = valid_types.get(params.mark_type.lower())
        if not mt:
            return f"Error: Invalid mark type. Use: {', '.join(valid_types.values())}"

        # Find or create pane > mark
        for pane in table.findall(".//pane"):
            mark_el = pane.find("mark")
            if mark_el is None:
                mark_el = etree.SubElement(pane, "mark")
            mark_el.set("class", mt)

        # If no panes, create one
        panes = table.findall(".//pane")
        if not panes:
            view = table.find("view")
            if view is None:
                view = etree.SubElement(table, "view")
            panes_el = view.find("panes")
            if panes_el is None:
                panes_el = etree.SubElement(view, "panes")
            pane = etree.SubElement(panes_el, "pane")
            mark_el = etree.SubElement(pane, "mark")
            mark_el.set("class", mt)

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Set mark type on **{params.worksheet_name}** → **{mt}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
