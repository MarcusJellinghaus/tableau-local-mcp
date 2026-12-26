"""MCP tools that add and remove worksheet sorts."""

from lxml import etree
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import _TABLE_ORDER, _add_dependencies
from tableau_local_mcp.xml_helpers import (
    _SORT_TAGS,
    _VIEW_PRECEDING,
    _find_column_in_ds,
    _find_ws_datasource,
    _insert_after_last,
    _insert_in_order,
    _ref_matches_field,
    _resolve_field_full,
)

# Aggregation of a sort-by field → derivation prefix of its column reference
_AGG_PREFIX = {"sum": "sum", "avg": "avg", "min": "min", "max": "max", "count": "cnt"}


class AddSortInput(BaseModel):
    """Input for adding a sort to a worksheet."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    field_name: str = Field(
        ..., description="Field to sort on (e.g., 'Sales', 'Category')"
    )
    direction: str = Field(
        default="DESC", description="Sort direction: 'ASC' or 'DESC'"
    )
    sort_type: str = Field(
        default="natural",
        description="Sort type: 'natural' (alphabetic/numeric), 'field' (sort by another measure), 'manual' (custom order)",
    )
    sort_by_field: str | None = Field(
        default=None,
        description="For 'field' sort: the measure to sort by (e.g., 'Sales')",
    )
    sort_aggregation: str = Field(
        default="sum",
        description="Aggregation for sort-by-field: 'sum', 'avg', 'min', 'max', 'count'",
    )
    manual_order: list[str] | None = Field(
        default=None, description="For 'manual' sort: ordered list of values"
    )
    datasource_name: str | None = Field(
        default=None,
        description="Datasource name (auto-detects from worksheet if omitted)",
    )


@mcp.tool(
    name="tableau_add_sort",
    description="Add sorting to a worksheet field. Supports natural (alphabetic), field-based (by measure), and manual ordering.",
)
async def tableau_add_sort(params: AddSortInput) -> str:
    """Add a sort to a worksheet.

    The new sort replaces every sort of the view on the same column.

    Returns:
        Markdown confirmation, or a one-line error message.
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
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        # Find datasource
        ds, ds_name = _find_ws_datasource(root, ws, params.datasource_name)

        # Resolve field to qualified name
        field_col = _find_column_in_ds(ds, params.field_name)

        if field_col is None:
            avail = [
                col.get("caption", "") or col.get("name", "").strip("[]")
                for col in ds.findall("column")
                if col.get("role")
            ]
            return f"Error: Field '{params.field_name}' not found in datasource '{ds.get('caption', ds_name)}'.\nAvailable: {', '.join(avail[:20])}"

        col_name = field_col.get("name", "").strip("[]")
        role = field_col.get("role", "dimension")

        # Qualified column reference of the field being sorted
        form = "none:{}:nk" if role == "dimension" else "sum:{}:qk"
        info = _resolve_field_full(form.format(col_name), ds, ds_name)
        if info is None:
            return f"Error: Field '{params.field_name}' not found in datasource."
        qualified = str(info["qualified_ref"])
        infos = [info]

        # Find the table inside worksheet
        table = ws.find(".//table")
        if table is None:
            return f"Error: Worksheet '{params.worksheet_name}' has no table element."

        direction = params.direction.upper()
        if direction not in ("ASC", "DESC"):
            return "Error: direction must be 'ASC' or 'DESC'"

        # Built detached: the view changes only once every check has passed
        if params.sort_type == "natural":
            sort_elem = etree.Element("natural-sort")
            sort_elem.set("column", qualified)
            sort_elem.set("direction", direction)
            desc = f"natural {direction}"

        elif params.sort_type == "field":
            if not params.sort_by_field:
                return "Error: 'sort_by_field' required for field-based sort."

            prefix = _AGG_PREFIX.get(params.sort_aggregation.lower())
            if prefix is None:
                return (
                    f"Error: Unknown sort_aggregation '{params.sort_aggregation}'. "
                    f"Use {', '.join(repr(a) for a in _AGG_PREFIX)}."
                )

            # Resolve sort-by field
            sort_col = _find_column_in_ds(ds, params.sort_by_field)

            if sort_col is None:
                return f"Error: Sort-by field '{params.sort_by_field}' not found in datasource."

            sort_col_name = sort_col.get("name", "").strip("[]")
            using = _resolve_field_full(f"{prefix}:{sort_col_name}:qk", ds, ds_name)
            if using is None:
                return f"Error: Sort-by field '{params.sort_by_field}' not found in datasource."
            infos.append(using)

            sort_elem = etree.Element("computed-sort")
            sort_elem.set("column", qualified)
            sort_elem.set("direction", direction)
            sort_elem.set("using", str(using["qualified_ref"]))
            desc = f"by {params.sort_by_field} ({params.sort_aggregation}) {direction}"

        elif params.sort_type == "manual":
            if not params.manual_order:
                return "Error: 'manual_order' required for manual sort."

            sort_elem = etree.Element("manual-sort")
            sort_elem.set("column", qualified)
            sort_elem.set("direction", direction)
            dictionary = etree.SubElement(sort_elem, "dictionary")
            for val in params.manual_order:
                bucket = etree.SubElement(dictionary, "bucket")
                bucket.text = f'"{val}"'
            desc = f"manual order ({len(params.manual_order)} values) {direction}"
        else:
            return f"Error: Unknown sort_type '{params.sort_type}'. Use 'natural', 'field', or 'manual'."

        view = table.find("view")
        if view is None:
            view = _insert_in_order(table, "view", _TABLE_ORDER)
        # Replace any existing sort on this column, whatever its form
        for existing in list(view):
            if existing.tag in _SORT_TAGS and existing.get("column") == qualified:
                view.remove(existing)
        _insert_after_last(view, sort_elem, _VIEW_PRECEDING)
        _add_dependencies(view, ds, infos)

        _store_workbook(params.filepath, tree)

        return (
            f"✅ Added sort to worksheet **{params.worksheet_name}**\n\n"
            f"**Field:** {params.field_name}\n"
            f"**Sort:** {desc}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class RemoveSortInput(BaseModel):
    """Input for removing sorts from a worksheet."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    field_name: str | None = Field(
        default=None,
        description="Field name to remove sort from. If omitted, removes all sorts.",
    )


@mcp.tool(
    name="tableau_remove_sort",
    description="Remove a sort from a worksheet. Specify field_name for a specific sort, or omit to remove all sorts.",
)
async def tableau_remove_sort(params: RemoveSortInput) -> str:
    """Remove sorts from a worksheet.

    Only the view's own sorts count: direct sort children of ``<view>`` and
    the ``shelf-sort-v2`` entries of its ``<shelf-sorts>``. Sorts nested in a
    table calculation are left alone.

    Returns:
        Markdown confirmation, or a one-line message when nothing matched or on error.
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

        view = ws.find("table/view")
        if view is None:
            return "No matching sorts found."

        ds, _ = _find_ws_datasource(root, ws)

        candidates = [(e, "column") for e in view if e.tag in _SORT_TAGS]
        candidates += [
            (e, "dimension-to-sort") for e in view.findall("shelf-sorts/shelf-sort-v2")
        ]

        removed = 0
        for elem, attr in candidates:
            if params.field_name and not _ref_matches_field(
                ds, elem.get(attr, ""), params.field_name
            ):
                continue
            parent = elem.getparent()
            if parent is not None:
                parent.remove(elem)
            removed += 1

        for shelf_sorts in view.findall("shelf-sorts"):
            if len(shelf_sorts) == 0:
                view.remove(shelf_sorts)

        if removed == 0:
            return "No matching sorts found."

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Removed {removed} sort(s) from **{params.worksheet_name}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
