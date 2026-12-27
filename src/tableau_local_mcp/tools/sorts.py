"""MCP tools that add and remove worksheet sorts."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.field_lookup import (
    _add_dependencies,
    _field_info,
    _legacy_ref,
    _resolve_field_full,
    _same_field,
)
from tableau_local_mcp.field_refs import _field_matcher
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _count, _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import _TABLE_ORDER, _datasource_note
from tableau_local_mcp.xml_helpers import _find_ws_datasource
from tableau_local_mcp.xml_order import (
    _SORT_TAGS,
    _VIEW_PRECEDING,
    _add_manifest_entry,
    _insert_after_last,
    _insert_in_order,
    _manifest_has,
)

# Aggregation of a sort-by field → derivation prefix of its column reference
_AGG_PREFIX = {"sum": "sum", "avg": "avg", "min": "min", "max": "max", "count": "cnt"}


def _find_worksheet(root: etree._Element, name: str) -> etree._Element:
    """Find a worksheet by its exact name.

    Returns:
        The ``<worksheet>`` element.

    Raises:
        ToolFailure: If no worksheet has that name; the message says why.
    """
    for w in root.findall(".//worksheet"):
        if w.get("name") == name:
            return w
    raise ToolFailure(f"Worksheet '{name}' not found.")


def _refuse_old_sorts(root: etree._Element, ws: etree._Element, qualified: str) -> None:
    """Refuse a new sort while the workbook holds sorts in the old ``<sort>`` format.

    Tableau opens a workbook with one sort format only. Old sorts are direct ``<sort>``
    children of a worksheet's ``table/view`` and of a datasource's ``<default-sorts>``;
    any other ``<sort>`` (e.g. in a ``<table-calc>``) is another element. A sort on
    ``qualified`` in ``ws``'s own view doesn't count: the new sort replaces it.

    Raises:
        ToolFailure: If an old sort is found; the message names its sheets and
            datasources.
    """
    sheets = [
        str(w.get("name"))
        for w in root.findall("worksheets/worksheet")
        if any(
            not (w is ws and s.get("column") == qualified)
            for s in w.findall("table/view/sort")
        )
    ]
    sources = [
        str(d.get("caption") or d.get("name"))
        for d in root.findall("datasources/datasource")
        if d.find("default-sorts/sort") is not None
    ]
    if not sheets and not sources:
        return
    lines = [
        "This workbook already has sorts in the old format, and Tableau opens only"
        " one format per workbook."
    ]
    if sheets:
        names = ", ".join(f"'{name}'" for name in sheets)
        lines.append(
            f"Old sorts on sheets {names}: remove them with tableau_remove_sort first."
        )
    if sources:
        names = ", ".join(f"'{name}'" for name in sources)
        lines.append(f"Old default sorts in datasource {names}: no tool removes them.")
    raise ToolFailure("\n".join(lines))


class AddSortInput(BaseModel):
    """Input for adding a sort to a worksheet."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    field_name: str = Field(
        ..., description="Field to sort on (e.g., 'Sales', 'Category')"
    )
    direction: str = Field(
        default="DESC",
        description="Sort direction: 'ASC' or 'DESC'. It has no effect on a manual order.",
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
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_add_sort(params: AddSortInput) -> str:
    """Add a sort to a worksheet.

    The new sort replaces every sort of the view on the same field and derivation
    (``_same_field``). The workbook's manifest gets ``<SortTagCleanup />``, which
    Tableau needs to open the new sort elements.

    Returns:
        One line: added or replaced, the field and the worksheet, plus the datasource
        the tool picked among several.

    Raises:
        ToolFailure: If the inputs don't fit, the worksheet or a field is not
            found, the sort-by field is a set, or the workbook still holds sorts
            in the old format that Tableau won't open next to the new one; the
            message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)

    # Find datasource
    ds, ds_name = _find_ws_datasource(root, ws, params.datasource_name)

    # The field's ref as the shelves write it (usr: for an aggregated calculation,
    # :ok for an ordinal field, io: for a set), so the sort applies to the field on
    # the shelf. Looked up like the shelves, captions first: another field's internal
    # name may equal this caption.
    info = _resolve_field_full(params.field_name, ds, ds_name)
    if info is None:
        avail = [
            col.get("caption", "") or col.get("name", "").strip("[]")
            for col in ds.findall("column")
            if col.get("role")
        ]
        raise ToolFailure(
            f"Field '{params.field_name}' not found in datasource "
            f"'{ds.get('caption', ds_name)}'.\nAvailable: {', '.join(avail[:20])}"
        )
    qualified = str(info["qualified_ref"])
    infos = [info]

    # Find the table inside worksheet
    table = ws.find(".//table")
    if table is None:
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' has no table element.")

    direction = params.direction.upper()
    if direction not in ("ASC", "DESC"):
        raise ToolFailure("direction must be 'ASC' or 'DESC'")
    # The default DESC applies to natural and field sorts only: a manual order
    # without a given direction is stored with ASC
    if params.sort_type == "manual" and "direction" not in params.model_fields_set:
        direction = "ASC"

    # Built detached: the view changes only once every check has passed
    if params.sort_type == "natural":
        sort_elem = etree.Element("natural-sort")
        sort_elem.set("column", qualified)
        sort_elem.set("direction", direction)

    elif params.sort_type == "field":
        if not params.sort_by_field:
            raise ToolFailure("'sort_by_field' required for field-based sort.")

        prefix = _AGG_PREFIX.get(params.sort_aggregation.lower())
        if prefix is None:
            raise ToolFailure(
                f"Unknown sort_aggregation '{params.sort_aggregation}'. "
                f"Use {', '.join(repr(a) for a in _AGG_PREFIX)}."
            )

        sort_info = _resolve_field_full(params.sort_by_field, ds, ds_name)
        if sort_info is None:
            raise ToolFailure(
                f"Sort-by field '{params.sort_by_field}' not found in datasource."
            )
        sort_col = sort_info["column_elem"]
        if sort_col.tag == "group":
            label = sort_col.get("caption") or sort_info["internal_name"]
            raise ToolFailure(
                f"'{label}' is a set and has no value to sort by. "
                "Sort by a measure, or sort the set itself with field_name."
            )

        # The default aggregation only for a measure, which gets its own prefix: an
        # aggregated one keeps usr: without a note. A given one may be corrected.
        given = "sort_aggregation" in params.model_fields_set
        measure = sort_col.get("role") == "measure"
        using = _field_info(
            sort_col, ds_name, (prefix,) if given or not measure else (), "qk"
        )
        infos.append(using)

        sort_elem = etree.Element("computed-sort")
        sort_elem.set("column", qualified)
        sort_elem.set("direction", direction)
        sort_elem.set("using", str(using["qualified_ref"]))

    elif params.sort_type == "manual":
        if not params.manual_order:
            raise ToolFailure("'manual_order' required for manual sort.")

        sort_elem = etree.Element("manual-sort")
        sort_elem.set("column", qualified)
        sort_elem.set("direction", direction)
        dictionary = etree.SubElement(sort_elem, "dictionary")
        for val in params.manual_order:
            bucket = etree.SubElement(dictionary, "bucket")
            bucket.text = f'"{val}"'
    else:
        raise ToolFailure(
            f"Unknown sort_type '{params.sort_type}'. "
            "Use 'natural', 'field', or 'manual'."
        )

    if not _manifest_has(root, "SortTagCleanup"):
        _refuse_old_sorts(root, ws, qualified)
        _add_manifest_entry(root, "SortTagCleanup")

    view = table.find("view")
    if view is None:
        view = _insert_in_order(table, "view", _TABLE_ORDER)
    # Replace any existing sort on this field, whatever its form, also one in a form
    # older versions wrote and Tableau shows as a broken sheet
    same = _same_field(qualified, legacy_ref=_legacy_ref(info))
    replaced = False
    for existing in list(view):
        if existing.tag in _SORT_TAGS and same(existing.get("column", "")):
            view.remove(existing)
            replaced = True
    _insert_after_last(view, sort_elem, _VIEW_PRECEDING)
    notes = _add_dependencies(view, ds, infos)

    _store_workbook(params.filepath, tree)

    verb = "Replaced" if replaced else "Added"
    return _reply(
        f"{verb} sort of '{params.field_name}' on '{params.worksheet_name}'.",
        *notes,
        _datasource_note(root, params.datasource_name, ds),
    )


class RemoveSortInput(BaseModel):
    """Input for removing sorts from a worksheet."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    field_name: str | None = Field(
        default=None,
        description="Field name to remove sort from. If omitted, removes all sorts.",
    )


@mcp.tool(
    name="tableau_remove_sort",
    description="Remove a sort from a worksheet. Specify field_name for a specific sort, or omit to remove all sorts.",
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_remove_sort(params: RemoveSortInput) -> str:
    """Remove sorts from a worksheet.

    Only the view's own sorts count: direct sort children of ``<view>`` and
    the ``shelf-sort-v2`` entries of its ``<shelf-sorts>``. Sorts nested in a
    table calculation are left alone.

    Returns:
        One line: the number of removed sorts and the worksheet.

    Raises:
        ToolFailure: If the worksheet is not found or no sort matches; the message
            says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)

    view = ws.find("table/view")
    if view is None:
        raise ToolFailure("No matching sorts found.")

    ds, _ = _find_ws_datasource(root, ws)

    candidates = [(e, "column") for e in view if e.tag in _SORT_TAGS]
    candidates += [
        (e, "dimension-to-sort") for e in view.findall("shelf-sorts/shelf-sort-v2")
    ]
    if params.field_name:
        matches = _field_matcher(root, ds, params.field_name)
        candidates = [
            (elem, attr) for elem, attr in candidates if matches(elem.get(attr, ""))
        ]
    if not candidates:
        raise ToolFailure("No matching sorts found.")

    for elem, _attr in candidates:
        parent = elem.getparent()
        if parent is not None:
            parent.remove(elem)

    for shelf_sorts in view.findall("shelf-sorts"):
        if len(shelf_sorts) == 0:
            view.remove(shelf_sorts)

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Removed {_count(len(candidates), 'sort')} from '{params.worksheet_name}'."
    )
