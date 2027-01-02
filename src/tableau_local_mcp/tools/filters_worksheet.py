"""MCP tools that add and remove worksheet filters, including relative date filters."""

from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.bin_values import _bin_filter_values
from tableau_local_mcp.dashboard_xml import _board_zones_note, _remove_filter_zones
from tableau_local_mcp.field_lookup import _field_info, _is_aggregated, _legacy_ref
from tableau_local_mcp.field_refs import (
    _field_matcher,
    _resolve_sheet_field,
    _stored_field_name,
)
from tableau_local_mcp.filter_groups import _next_filter_group, _sharing_note
from tableau_local_mcp.filter_sharing import (
    _check_shared_type,
    _join_filter,
    _replace_filter,
    _share_filter,
    _shared_reply,
    _shared_worksheets,
    _sheet_view,
)
from tableau_local_mcp.filter_xml import _categorical_filter, _quantitative_filter
from tableau_local_mcp.formula_text import _short_ref
from tableau_local_mcp.models_common import (
    RemoveAll,
    ToolInput,
    WorkbookPath,
    _removal_target,
)
from tableau_local_mcp.replies import _FIELD_NAMES_HINT, _also, _count, _reply
from tableau_local_mcp.sheet_lookup import _worksheet_named
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import (
    _datasource_note,
    _remove_filter_box,
    _show_filter_box,
)
from tableau_local_mcp.xml_helpers import (
    _find_column_in_ds,
    _find_ws_datasource,
    _pick_datasource,
)
from tableau_local_mcp.xml_order import _manifest_has

# Accepted range types -> the stored kind
_RANGE_TYPES = {
    "last": "last",
    "lastn": "last",
    "next": "next",
    "nextn": "next",
    "current": "current",
    "todate": "todate",
}

# Accepted period types -> the period value
_PERIODS = {
    "years": "year",
    "quarters": "quarter",
    "months": "month",
    "weeks": "week",
    "days": "day",
}


def _find_worksheet(root: etree._Element, name: str) -> etree._Element:
    """Find a worksheet by its exact name.

    Returns:
        The ``<worksheet>`` element.

    Raises:
        ToolFailure: If no worksheet has that name; the message lists the
            worksheets.
    """
    worksheets = root.findall(".//worksheet")
    for w in worksheets:
        if w.get("name") == name:
            return w
    available = ", ".join(w.get("name", "") for w in worksheets)
    raise ToolFailure(f"Worksheet '{name}' not found. Available: {available}")


class AddWorksheetFilterInput(ToolInput):
    """Input for adding a filter to a worksheet."""

    model_config = ConfigDict(str_strip_whitespace=True)

    file_path: WorkbookPath
    worksheet_name: str = Field(
        ..., min_length=1, description="Name of the worksheet to add the filter to"
    )
    shared_worksheet_names: list[str] | None = Field(
        default=None,
        description="More worksheets sharing this one filter; categorical only",
    )
    field_name: str = Field(
        ...,
        min_length=1,
        description="Field to filter on (e.g., 'Region', 'Order Date', 'Sales')",
    )
    filter_type: str = Field(
        default="categorical",
        description="'categorical' for dimension filters, 'quantitative' for numeric/date range filters",
    )
    mode: str = Field(
        default="include",
        description=(
            "For categorical: 'include' (keep only listed values), "
            "'exclude' (remove listed values), "
            "'all' (keep all values, show a filter box on the sheet). "
            "For quantitative: 'range' (min+max), 'min' (min only), 'max' (max only)"
        ),
    )
    values: list[str] | None = Field(
        default=None,
        description=(
            "Values to include/exclude for categorical filters "
            "(e.g., ['East', 'West']; for a set: 'In' or 'Out'; "
            "for a bin: its start values, e.g. '500'). "
            "Shared: omit to join."
        ),
    )
    min_value: str | None = Field(
        default=None,
        description="Minimum value for quantitative filters (e.g., '1000', '#2022-01-01#' for dates)",
    )
    max_value: str | None = Field(
        default=None,
        description="Maximum value for quantitative filters (e.g., '50000', '#2025-12-31#' for dates)",
    )
    data_source_name: str | None = Field(
        default=None,
        description="Datasource name. If omitted and only one datasource exists, it is used automatically.",
    )
    apply_to: str = Field(
        default="total",
        description=(
            "For quantitative filters on a measure: 'total' filters the total per mark, "
            "'rows' filters single rows (e.g. single orders) before they are added up."
        ),
    )


# (filter_type, mode) -> the inputs that kind of filter uses
_USED_INPUTS: dict[tuple[str, str], set[str]] = {
    ("categorical", "include"): {"values"},
    ("categorical", "exclude"): {"values"},
    ("categorical", "all"): set(),
    ("quantitative", "range"): {"min_value", "max_value"},
    ("quantitative", "min"): {"min_value"},
    ("quantitative", "max"): {"max_value"},
}


def _check_unused_inputs(params: AddWorksheetFilterInput) -> None:
    """Reject an unknown filter_type, mode or apply_to, then inputs the filter doesn't use.

    filter_type, mode and apply_to are compared in lower case; an empty list or text
    counts as not given.

    Raises:
        ToolFailure: If filter_type, mode or apply_to is unknown, or an input is not
            used by that kind of filter; the message says why.
    """
    filter_type, mode = params.filter_type.lower(), params.mode.lower()
    modes = [m for t, m in _USED_INPUTS if t == filter_type]
    if not modes:
        raise ToolFailure(
            f"Unknown filter_type '{filter_type}'. Use 'categorical' or 'quantitative'."
        )
    if mode not in modes:
        raise ToolFailure(
            f"Unknown mode '{mode}' for {filter_type} filter. Use: {', '.join(modes)}"
        )
    apply_to = params.apply_to.lower()
    if apply_to not in ("total", "rows"):
        raise ToolFailure(f"Unknown apply_to '{apply_to}'. Use 'total' or 'rows'.")
    if apply_to == "rows" and filter_type == "categorical":
        raise ToolFailure(
            "apply_to 'rows' is not used by categorical filters; omit it."
        )
    given = {
        "values": params.values,
        "min_value": params.min_value,
        "max_value": params.max_value,
    }
    used = _USED_INPUTS[(filter_type, mode)]
    unused = [name for name, value in given.items() if value and name not in used]
    if not unused:
        return
    if len(unused) == 1:
        raise ToolFailure(
            f"{unused[0]} is not used by {filter_type} filters with mode '{mode}'; omit it."
        )
    listed = f"{', '.join(unused[:-1])} and {unused[-1]}"
    raise ToolFailure(
        f"{listed} are not used by {filter_type} filters with mode '{mode}'; omit them."
    )


def _is_measure(col: etree._Element) -> bool:
    """Tell whether a resolved field is a measure column, not a set, group or dimension.

    Returns:
        True for a ``<column>`` with role measure.
    """
    return col.tag == "column" and col.get("role") == "measure"


def _row_info(info: dict[str, Any], ds_name: str, field_name: str) -> dict[str, Any]:
    """Return the info of a filter on single rows: the measure as [none:<field>:qk].

    A dimension, group, set or date has no total to filter, so its info stays.

    Returns:
        The info of the row form for a number measure; ``info`` unchanged otherwise.

    Raises:
        ToolFailure: If the field has a typed prefix, is aggregated or is not a
            number; the message says why.
    """
    col = info["column_elem"]
    if info["explicit"]:
        raise ToolFailure(
            f"apply_to 'rows' takes the plain field name; '{field_name}' has a prefix. "
            "none:<field>:qk alone already filters single rows."
        )
    if not _is_measure(col):
        return info
    label = col.get("caption") or str(info["internal_name"])
    if _is_aggregated(col):
        raise ToolFailure(
            f"'{label}' is already aggregated, so it can't filter single rows."
        )
    if col.get("datatype") not in ("real", "integer"):
        raise ToolFailure(f"'{label}' is not a number, so it can't filter single rows.")
    return _field_info(col, ds_name, ("none",), "qk")


def _kind_notes(view: etree._Element, info: dict[str, Any], ds_name: str) -> list[str]:
    """Say what a quantitative filter on a measure filters, and name the other kind that stays.

    Returns:
        "It filters single rows." or "It filters the total per mark.", plus the
        sentence about the view's filter of the other kind on the same field; [] for
        a field that is no measure.
    """
    col = info["column_elem"]
    if not _is_measure(col):
        return []
    rows = info["base_prefix"] == "none"
    text = "It filters single rows." if rows else "It filters the total per mark."
    if _is_aggregated(col):
        return [text]
    if rows:
        other = _field_info(col, ds_name)
    else:
        other = _field_info(col, ds_name, ("none",), "qk")
    other_ref = str(other["qualified_ref"])
    if other_ref == info["qualified_ref"]:
        return [text]
    if not any(f.get("column") == other_ref for f in view.findall("filter")):
        return [text]
    kind = "the total" if rows else "single rows"
    return [text, f"The filter {_short_ref(other_ref)} on {kind} stays."]


@mcp.tool(
    annotations=tool_labels(
        read_only=False,
        destructive=False,
        # A shared filter gets a new filter-group number on every call
        idempotent=False,
        title="Add a Filter to a Worksheet",
    ),
)
async def add_worksheet_filter(params: AddWorksheetFilterInput) -> str:
    """Add a categorical or quantitative filter to a worksheet.

    Supports:
    - Categorical include: keep only specified values
    - Categorical exclude: remove specified values
    - Categorical all: keep all values and show a filter box on the sheet
    - Quantitative range: filter by min/max numeric or date range
    - Quantitative min/max: filter by single bound

    Inputs the chosen filter_type and mode don't use are an error. The new filter
    replaces a filter of the view on the same field and derivation.

    With shared_worksheet_names all named sheets share one filter; to change it,
    name them all again. Without values (mode include) they join a named sheet's
    filter on the field. The filter box shows on worksheet_name only.

    Returns:
        One line: added or replaced, the resolved field in short form
        (``none:Region:nk``) and the worksheet or, for a shared filter, the
        worksheets of each, for a measure range whether it filters single rows
        or the total, plus the other sheets that keep the replaced filter's
        shared filter group, the sheets of a shared filter whose filter cards
        stay and the dashboards and stories whose filter cards of the replaced
        filter were removed.

    Raises:
        ToolFailure: If the inputs don't fit, or the worksheet, datasource or field
            is not found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    _check_unused_inputs(params)
    # _check_unused_inputs has accepted filter_type and mode
    filter_type = params.filter_type.lower()
    mode = params.mode.lower()
    shared = params.shared_worksheet_names
    if shared is not None:
        _check_shared_type(filter_type)
        if mode == "exclude" and not params.values:
            raise ToolFailure(
                "mode 'exclude' is not used without values, as the copied filter"
                " decides include or exclude; omit it, or give values."
            )
    join = shared is not None and mode == "include" and not params.values
    root = tree.getroot()
    ws = _worksheet_named(root, params.worksheet_name)
    name = ws.get("name", "")

    ds_elem = _pick_datasource(root, params.data_source_name)
    sheets = None if shared is None else _shared_worksheets(root, ws, shared, ds_elem)

    # Resolve the field
    info = _resolve_sheet_field(
        root, params.field_name, ds_elem, data_source_parameter=True
    )
    if info is None:
        raise ToolFailure(
            f"Could not resolve field '{params.field_name}' in datasource."
            f" {_FIELD_NAMES_HINT}"
        )
    ds_name = ds_elem.get("name", "")
    if params.apply_to.lower() == "rows":
        info = _row_info(info, ds_name, params.field_name)
    values = _bin_filter_values(
        root, ds_elem, str(info["qualified_name"]), filter_type, params.values
    )

    # Build the filter detached; it goes into the view once all checks passed.
    source = group = ""
    if join and sheets is not None:
        # The copied filter's field may be another form than the input's
        filt, info, source = _join_filter(root, sheets, info, ds_elem)
        group = filt.get("filter-group", "")
    elif filter_type == "categorical":
        filt = _categorical_filter(
            values,
            mode,
            str(info["qualified_ref"]),
            str(info["qualified_name"]),
            info["column_elem"],
        )
    else:
        filt = _quantitative_filter(
            params.min_value, params.max_value, mode, str(info["qualified_ref"])
        )
    qualified_ref = str(info["qualified_ref"])

    def show_box_and_store() -> None:
        if mode == "all":
            _show_filter_box(root, name, _sheet_view(ws), qualified_ref)
        _store_workbook(params.file_path, tree)

    if sheets is not None:
        group = group or str(_next_filter_group(root))
        results = _share_filter(root, sheets, filt, info, ds_elem, group)
        show_box_and_store()
        return _shared_reply(
            root, sheets, results, qualified_ref, group, copied_from=source
        )
    result = _replace_filter(
        root, ws, filt, info, ds_elem, legacy_ref=_legacy_ref(info)
    )
    show_box_and_store()
    notes = result.notes
    if filter_type == "quantitative":
        notes += _kind_notes(_sheet_view(ws), info, ds_name)
    verb = "Replaced" if result.removed else "Added"
    return _reply(
        f"{verb} filter {_short_ref(qualified_ref)} on '{name}'.",
        *notes,
        _sharing_note(root, name, result.removed, replaced=True),
        _also("removed", [_board_zones_note(result.zones, "filter card")]),
        *result.repairs,
    )


class RemoveWorksheetFilterInput(ToolInput):
    """Input for removing filters from a worksheet."""

    file_path: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    field_name: str | None = Field(
        default=None, description="Field whose filter to remove"
    )
    remove_all: RemoveAll = False


@mcp.tool(
    description="Remove a filter from a worksheet: give field_name, or remove_all=true for all filters.",
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def remove_worksheet_filter(params: RemoveWorksheetFilterInput) -> str:
    """Remove filters from a worksheet.

    Returns:
        One line: the number of removed filters, the worksheet, the other
        worksheets that keep a removed shared filter, and the dashboards and
        stories whose filter cards were removed.

    Raises:
        ToolFailure: If the worksheet is not found, no filter matches, or not
            exactly one of field_name and remove_all is given; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)
    ds, _ = _find_ws_datasource(root, ws)

    filters = ws.findall(".//filter")
    names = (_stored_field_name(root, ds, f.get("column", "")) for f in filters)
    nothing = "No matching filters found. list_filters shows the filters."
    target = _removal_target(
        params.field_name,
        params.remove_all,
        list(dict.fromkeys(names)),
        f"filters on '{params.worksheet_name}'",
        "field_name",
        nothing=nothing,
    )
    matches = _field_matcher(root, ds, target or "")
    removed: list[etree._Element] = []
    zones: list[str] = []
    repairs: list[str] = []
    for filt in filters:
        if target and not matches(filt.get("column", "")):
            continue
        parent = filt.getparent()
        if parent is not None:
            column = filt.get("column", "")
            _remove_filter_box(root, params.worksheet_name, parent, column)
            labels, notes = _remove_filter_zones(root, params.worksheet_name, column)
            zones += labels
            repairs += notes
            parent.remove(filt)
        removed.append(filt)

    if not removed:
        raise ToolFailure(nothing)

    _store_workbook(params.file_path, tree)
    return _reply(
        f"Removed {_count(len(removed), 'filter')} from '{params.worksheet_name}'.",
        _sharing_note(root, params.worksheet_name, removed, replaced=False),
        _also("removed", [_board_zones_note(zones, "filter card")]),
        *repairs,
    )


class AddRelativeDateFilterInput(ToolInput):
    """Input for adding a relative date filter to a worksheet."""

    file_path: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    field_name: str = Field(..., description="Date field name (e.g., 'Order Date')")
    period_type: str = Field(
        ..., description="Period: 'years', 'quarters', 'months', 'weeks', 'days'"
    )
    range_type: str = Field(
        ...,
        description="'last'/'lastn' or 'next'/'nextn' (need range_n), 'current', 'todate'",
    )
    range_n: int | None = Field(
        default=None,
        description="Number of periods (1 or more) for last/lastn/next/nextn; not allowed for current/todate",
    )
    include_null: bool = Field(default=False, description="Include null dates")
    data_source_name: str | None = Field(
        default=None,
        description="Datasource name (detected from the worksheet if omitted)",
    )


@mcp.tool(
    description=(
        "Add a relative date filter (Last N months, YTD, current quarter, etc.). "
        "Supports: last/next/current/todate/lastn/nextn with years/quarters/months/weeks/days."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def add_relative_date_filter(params: AddRelativeDateFilterInput) -> str:
    """Add a relative date filter to a worksheet.

    The new filter replaces a filter of the view on the same field and derivation.

    Returns:
        One line: added or replaced, the field and the worksheet, plus the other
        sheets that keep the replaced filter's shared filter group, the dashboards
        and stories whose filter cards of the replaced filter were removed and the
        datasource the tool picked among several.

    Raises:
        ToolFailure: If the period or range is invalid, or the worksheet or date
            field is not found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)
    ds, ds_name = _find_ws_datasource(root, ws, params.data_source_name)

    p = params.period_type.lower()
    rt = _RANGE_TYPES.get(params.range_type.lower())
    if rt is None:
        raise ToolFailure(
            f"Invalid range_type '{params.range_type}'. Use: {', '.join(_RANGE_TYPES)}"
        )
    period = _PERIODS.get(p)
    if period is None:
        raise ToolFailure(f"Invalid period. Use: {', '.join(_PERIODS)}")
    n = params.range_n
    if rt in ("last", "next") and (n is None or n < 1):
        raise ToolFailure(
            f"range_type '{params.range_type}' needs range_n of 1 or more."
        )
    if rt in ("current", "todate") and n is not None:
        raise ToolFailure(
            f"range_n is not allowed with range_type '{params.range_type}'."
        )

    col = _find_column_in_ds(ds, params.field_name)
    if col is None:
        raise ToolFailure(f"Field '{params.field_name}' not found. {_FIELD_NAMES_HINT}")
    if col.get("datatype") not in ("date", "datetime"):
        raise ToolFailure(
            f"Field '{params.field_name}' is not a date or datetime field."
        )

    info = _field_info(col, ds_name, ("none",), "qk")
    qualified = str(info["qualified_ref"])

    # Offsets relative to the current period (0)
    if rt == "last" and n is not None:
        first, last = -(n - 1), 0
    elif rt == "next" and n is not None:
        first, last = 1, n
    else:
        first, last = 0, 0

    filt = etree.Element("filter")
    filt.set("class", "relative-date")
    filt.set("column", qualified)
    filt.set("first-period", str(first))
    filt.set("last-period", str(last))
    filt.set("include-future", "false" if rt == "todate" else "true")
    filt.set("include-null", str(params.include_null).lower())
    v2 = _manifest_has(root, "ISO8601PeriodTypes")
    filt.set("period-type-v2" if v2 else "period-type", period)

    result = _replace_filter(root, ws, filt, info, ds)

    _store_workbook(params.file_path, tree)
    verb = "Replaced" if result.removed else "Added"
    return _reply(
        f"{verb} relative date filter of '{params.field_name}' on "
        f"'{params.worksheet_name}'.",
        *result.notes,
        _sharing_note(root, params.worksheet_name, result.removed, replaced=True),
        _also("removed", [_board_zones_note(result.zones, "filter card")]),
        *result.repairs,
        _datasource_note(root, params.data_source_name, ds),
    )
