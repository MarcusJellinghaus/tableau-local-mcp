"""MCP tool that changes what is on a worksheet's Rows and Columns shelves."""

from collections.abc import Callable
from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.field_lookup import _add_dependencies, _same_field
from tableau_local_mcp.field_reading import _instance_columns, _instance_label
from tableau_local_mcp.field_refs import (
    _month_hint,
    _resolve_sheet_field,
    _shelf_ref,
)
from tableau_local_mcp.filter_xml import (
    _measure_groupfilter,
    _measure_names_filter,
    _measure_sort,
    _shown_measures,
)
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _FIELD_NAMES_HINT, _reply
from tableau_local_mcp.sheet_lookup import _worksheet_named
from tableau_local_mcp.workbook_io import (
    _parse_workbook_for_edit,
    _store_workbook,
    _tree_hash,
)
from tableau_local_mcp.worksheet_xml import (
    _TABLE_ORDER,
    _datasource_note,
    _refuse_old_sorts,
)
from tableau_local_mcp.xml_helpers import _build_shelf, _ds_label, _find_ws_datasource
from tableau_local_mcp.xml_order import (
    _SORT_TAGS,
    _VIEW_PRECEDING,
    _add_manifest_entry,
    _insert_after_last,
    _insert_in_order,
    _manifest_has,
)

_MEASURE_NAMES = "[:Measure Names]"
_MEASURE_VALUES = "[Multiple Values]"
_SHELF_LABELS = {"rows": "Rows", "cols": "Columns"}

# (shelf entry as written, info of _resolve_field_full, its datasource)
ShelfRef = tuple[str, dict[str, Any], etree._Element]


def _worksheet_table(
    root: etree._Element, worksheet_name: str
) -> tuple[etree._Element, etree._Element]:
    """Find a worksheet by name, as ``_worksheet_named`` does, and its <table>.

    Returns:
        (worksheet element, its table element).

    Raises:
        ToolFailure: If the worksheet is not found or has no table; the message says
            why and lists the worksheets when the name is unknown.
    """
    ws = _worksheet_named(root, worksheet_name)
    table = ws.find(".//table")
    if table is None:
        raise ToolFailure("No table element in worksheet.")
    return ws, table


def _measure_infos(
    root: etree._Element, ds: etree._Element, fields: list[str]
) -> list[dict[str, Any]]:
    """Resolve the measures of measure_values in ``ds``, each written reference once.

    Returns:
        The infos of ``_resolve_sheet_field``, in the given order.

    Raises:
        ToolFailure: If a field is unknown or a dimension; the message names it.
    """
    infos: list[dict[str, Any]] = []
    for field in fields:
        info = _resolve_sheet_field(root, field, ds, data_source_parameter=False)
        if info is None:
            raise ToolFailure(
                f"Field '{field}' not found in datasource. {_FIELD_NAMES_HINT}"
            )
        if info["ci_type"] != "quantitative":
            raise ToolFailure(
                f"'{field}' is a dimension; measure_values takes measures."
            )
        if all(i["qualified_ref"] != info["qualified_ref"] for i in infos):
            infos.append(info)
    return infos


def _measure_note(
    old: list[str] | None, new: list[str], label: Callable[[str], str]
) -> str:
    """Describe how the measures of a table changed, by readable name.

    ``old`` is the measures in the order the table showed them, None when the filter
    wasn't a plain list of members (an except or all form): its members don't tell
    what the table showed, so only the new list is named.

    Returns:
        The note for the reply.
    """

    def names(refs: list[str]) -> str:
        return ", ".join(label(ref) for ref in refs)

    if old is None:
        return f"Measures now: {names(new)}."
    if old == new:
        return "The measures are unchanged."
    if set(old) == set(new):
        return f"Only the order of the measures changed: {names(new)}."
    added = [ref for ref in new if ref not in old]
    removed = [ref for ref in old if ref not in new]
    parts = [f"Measures added: {names(added)}." if added else ""]
    parts.append(f"Removed: {names(removed)}." if removed else "")
    return " ".join(part for part in parts if part)


def _set_measures(
    root: etree._Element,
    ws: etree._Element,
    view: etree._Element | None,
    fields: list[str],
    data_source_name: str | None,
) -> list[str]:
    """Replace the measures of the sheet's Measure Names filter and their order.

    The fields are looked up in the datasource the filter's column names, whatever
    datasource the sheet's other fields use. The ``<filter>`` element stays, so its
    filter-group, slices and cards stay; its content and the sheet's sort on Measure
    Names are replaced.

    Returns:
        The notes for the reply: those of ``_add_dependencies``, then the measure note.

    Raises:
        ToolFailure: If the sheet has no Measure Names filter, ``data_source_name``
            names another datasource, or a field is unknown, a dimension or hidden.
    """
    suffix = f"].{_MEASURE_NAMES}"
    filt = _measure_names_filter(view)
    if view is None or filt is None:
        raise ToolFailure(
            f"'{ws.get('name')}' has no Measure Names filter. Build the sheet with"
            " create_worksheet and measure_values."
        )
    column = filt.get("column", "")
    ds_name = column[1 : -len(suffix)]
    ds = next(
        (
            d
            for d in root.findall("./datasources/datasource")
            if d.get("name") == ds_name
        ),
        None,
    )
    if ds is None:
        raise ToolFailure(
            f"Datasource '{ds_name}' of the Measure Names filter not found."
        )
    if data_source_name and data_source_name not in (ds.get("name"), ds.get("caption")):
        raise ToolFailure(
            f"measure_values uses datasource '{_ds_label(ds)}' of the Measure Names"
            f" filter, not '{data_source_name}'."
        )
    infos = _measure_infos(root, ds, fields)
    refs = [str(i["qualified_ref"]) for i in infos]
    prefix = f"[{ds_name}]."

    def label(ref: str) -> str:
        instance = ref[len(prefix) :] if ref.startswith(prefix) else ref
        return _instance_label(root, ds_name, instance, _instance_columns(root))

    old = _shown_measures(view, filt, label)
    first = filt.find(".//groupfilter[@function='member']")
    level = _MEASURE_NAMES if first is None else first.get("level", _MEASURE_NAMES)

    if not _manifest_has(root, "SortTagCleanup"):
        _refuse_old_sorts(root, ws, column)
        _add_manifest_entry(root, "SortTagCleanup")
    for child in list(filt):
        filt.remove(child)
    filt.append(_measure_groupfilter(level, refs))
    same = _same_field(column)
    for existing in list(view):
        if existing.tag in _SORT_TAGS and same(existing.get("column", "")):
            view.remove(existing)
    _insert_after_last(view, _measure_sort(column, refs), _VIEW_PRECEDING)

    notes = _add_dependencies(view, ds, infos)
    return [*notes, _measure_note(old, refs, label)]


class ModifyShelvesInput(ToolInput):
    """Input for changing what is on a worksheet's Rows and Columns shelves."""

    file_path: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    rows: list[str] | None = Field(
        default=None,
        description="Fields that replace the Rows shelf, in order ([] clears it). Neighbouring continuous fields get one axis each (+), others nest (/). Months: 'mn:Order Date:ok' (all years together), 'tmn:Order Date:qk' (timeline)",
    )
    columns: list[str] | None = Field(
        default=None,
        description="Fields that replace the Columns shelf, combined as rows",
    )
    add_rows: list[str] | None = Field(
        default=None,
        description="Fields added to the end of the Rows shelf, keeping what is on it. Neighbouring continuous fields, including the shelf's last one, get one axis each (+); others nest (/)",
    )
    add_columns: list[str] | None = Field(
        default=None,
        description="Fields added to the end of the Columns shelf, as add_rows",
    )
    swap: bool = Field(default=False, description="Swap the Rows and Columns shelves")
    measure_values: list[str] | None = Field(
        default=None,
        description="Measures of a Measure Names table or chart, in order (replaces the list)",
    )
    data_source_name: str | None = Field(
        default=None,
        description="Datasource of the fields given without one (auto if only one)",
    )


def _check_shelf_inputs(params: ModifyShelvesInput) -> None:
    """Refuse inputs whose order of steps would be a guess, and a call without change.

    Raises:
        ToolFailure: If a shelf is both replaced and added to, swap comes with a
            shelf input, measure_values is empty or no change is given.
    """
    shelf_inputs = {
        "rows": params.rows,
        "columns": params.columns,
        "add_rows": params.add_rows,
        "add_columns": params.add_columns,
    }
    for replace, add in (("rows", "add_rows"), ("columns", "add_columns")):
        if shelf_inputs[replace] is not None and shelf_inputs[add] is not None:
            raise ToolFailure(
                f"{replace} replaces the shelf and {add} adds to it; give only one."
            )
    given = [key for key, value in shelf_inputs.items() if value is not None]
    if params.swap and given:
        raise ToolFailure(
            f"swap can't be combined with {', '.join(given)}: the order of the"
            " changes would be a guess. Make two calls."
        )
    if params.measure_values == []:
        raise ToolFailure("measure_values needs at least one measure.")
    if not (given or params.swap or params.measure_values is not None):
        raise ToolFailure(
            "No changes specified. Provide rows, columns, add_rows, add_columns,"
            " swap or measure_values."
        )


def _shelf_refs(
    root: etree._Element, fields: list[str], ds: etree._Element | None
) -> list[ShelfRef]:
    """Resolve shelf entries with ``_shelf_ref``, in the given order.

    ``ds`` is the worksheet's datasource; it is None only when the call gives no
    field at all.

    Returns:
        One (ref, info, datasource) per field.

    Raises:
        ToolFailure: If a field is not found; the message names it.
    """
    refs: list[ShelfRef] = []
    if ds is None:
        return refs
    for field in fields:
        resolved = _shelf_ref(root, field, ds)
        if resolved is None:
            hint = _month_hint(root, field, ds)
            raise ToolFailure(
                f"Field '{field}' not found in datasource. {_FIELD_NAMES_HINT}{hint}"
            )
        refs.append(resolved)
    return refs


def _pairs(refs: list[ShelfRef]) -> list[tuple[str, bool]]:
    """(ref, has_axis) pairs for ``_build_shelf``: continuous fields have an axis.

    Returns:
        One pair per shelf entry, in order.
    """
    return [(ref, info["ci_type"] == "quantitative") for ref, info, _ in refs]


def _shelf_dependencies(table: etree._Element, refs: list[ShelfRef]) -> list[str]:
    """Add what the view needs for the shelf entries, per datasource.

    A table without <view> gets one at its place, only when there are entries.

    Returns:
        The notes of ``_add_dependencies``.
    """
    if not refs:
        return []
    view = table.find("view")
    if view is None:
        view = _insert_in_order(table, "view", _TABLE_ORDER)
    by_ds: dict[str, tuple[etree._Element, list[dict[str, Any]]]] = {}
    for _, info, ref_ds in refs:
        by_ds.setdefault(ref_ds.get("name", ""), (ref_ds, []))[1].append(info)
    notes: list[str] = []
    for ref_ds, infos in by_ds.values():
        notes += _add_dependencies(view, ref_ds, infos)
    return notes


def _swap_shelves(table: etree._Element) -> None:
    """Exchange the texts of <rows> and <cols>; a missing shelf goes in at its place."""
    shelves = [table.find("rows"), table.find("cols")]
    if all(shelf is None for shelf in shelves):
        return
    rows_el, columns_el = (
        _insert_in_order(table, tag, _TABLE_ORDER) if shelf is None else shelf
        for tag, shelf in zip(("rows", "cols"), shelves, strict=True)
    )
    rows_el.text, columns_el.text = columns_el.text, rows_el.text


@mcp.tool(
    description=(
        "Change what is on a worksheet's Rows and Columns shelves: replace a shelf"
        " (rows, columns; [] clears it), add fields to its end (add_rows,"
        " add_columns, which keep what Tableau wrote there), swap the two shelves,"
        " or set the measures of a Measure Names table or chart (measure_values)."
        " Fields may come from any datasource of the workbook."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=False),
)
async def modify_shelves(params: ModifyShelvesInput) -> str:
    """Replace, add to or swap a worksheet's Rows and Columns, or set its measures.

    Returns:
        One line naming the worksheet, with notes: those of the fields' dependencies,
        the datasource the tool picked among several, Measure Values leaving a
        replaced shelf, and how the measures of a table changed. ``No change:`` when
        the shelves already hold what the call asks for; nothing is stored then.
    """
    _check_shelf_inputs(params)
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    ws, table = _worksheet_table(root, params.worksheet_name)
    name = ws.get("name", "")

    replace = [
        (tag, fields)
        for tag, fields in (("rows", params.rows), ("cols", params.columns))
        if fields is not None
    ]
    add = [
        (tag, fields)
        for tag, fields in (("rows", params.add_rows), ("cols", params.add_columns))
        if fields
    ]
    # Resolve every field before touching a shelf
    ds: etree._Element | None = None
    if any(fields for _, fields in (*replace, *add)):
        ds, _ = _find_ws_datasource(root, ws, params.data_source_name)
    replaced = [(tag, _shelf_refs(root, fields, ds)) for tag, fields in replace]
    added = [(tag, _shelf_refs(root, fields, ds)) for tag, fields in add]

    before = _tree_hash(tree)
    measure_notes: list[str] = []
    if params.measure_values is not None:
        measure_notes = _set_measures(
            root, ws, table.find("view"), params.measure_values, params.data_source_name
        )
    if params.swap:
        _swap_shelves(table)

    left: list[str] = []
    for tag, refs in replaced:
        shelf_el = table.find(tag)
        if shelf_el is None and not refs:
            continue
        if shelf_el is None:
            shelf_el = _insert_in_order(table, tag, _TABLE_ORDER)
        old = shelf_el.text or ""
        shelf_el.text = _build_shelf(_pairs(refs)) or None
        if _MEASURE_VALUES in old and _MEASURE_VALUES not in (shelf_el.text or ""):
            left.append(f"Measure Values left {_SHELF_LABELS[tag]}.")
    for tag, refs in added:
        shelf_el = table.find(tag)
        if shelf_el is None:
            shelf_el = _insert_in_order(table, tag, _TABLE_ORDER)
        current = shelf_el.text.strip() if shelf_el.text else ""
        # Fields with an axis join a last field with one: (D / A) + C gives (D / (A + C))
        shelf_el.text = _build_shelf(_pairs(refs), current, table)

    written = [ref for _, refs in (*replaced, *added) for ref in refs]
    notes = _shelf_dependencies(table, written)
    # Only a field looked up in the picked datasource used it
    if ds is not None and any(ref_ds is ds for _, _, ref_ds in written):
        notes.append(_datasource_note(root, params.data_source_name, ds))

    if _tree_hash(tree) == before:
        return _reply(f"No change: the shelves of '{name}' already look like this.")
    _store_workbook(params.file_path, tree)
    return _reply(f"Modified shelves of '{name}'.", *notes, *left, *measure_notes)
