"""MCP tools that add and remove worksheet filters, including relative date filters."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _filter_zones_note, _remove_filter_zones
from tableau_local_mcp.field_lookup import (
    _add_dependencies,
    _field_info,
    _remove_same_field_filters,
)
from tableau_local_mcp.field_refs import _field_matcher, _resolve_sheet_field
from tableau_local_mcp.filter_groups import _sharing_note
from tableau_local_mcp.formula_text import _short_ref
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _also, _count, _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import (
    _TABLE_ORDER,
    _datasource_note,
    _remove_filter_box,
    _show_filter_box,
)
from tableau_local_mcp.xml_helpers import (
    _find_column_in_ds,
    _find_ws_datasource,
    _pick_datasource,
)
from tableau_local_mcp.xml_order import (
    _VIEW_PRECEDING,
    _insert_after_last,
    _insert_in_order,
    _manifest_has,
)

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

_USER_NS = "{http://www.tableausoftware.com/xml/user}"


def _member(value: str, column: etree._Element) -> str:
    """Quote a member value for a string field; other datatypes stay as given.

    Tableau stores string members in quotes, as ``tableau_add_datasource_filter``
    writes them; a value already in quotes stays as is.

    Returns:
        The value to write into the ``member`` attribute.
    """
    if column.get("datatype", "string") == "string" and not value.startswith('"'):
        return f'"{value}"'
    return value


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


class AddWorksheetFilterInput(BaseModel):
    """Input for adding a filter to a worksheet."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    filepath: WorkbookPath
    worksheet_name: str = Field(
        ..., min_length=1, description="Name of the worksheet to add the filter to"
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
        description="Values to include/exclude for categorical filters (e.g., ['East', 'West'])",
    )
    min_value: str | None = Field(
        default=None,
        description="Minimum value for quantitative filters (e.g., '1000', '#2022-01-01#' for dates)",
    )
    max_value: str | None = Field(
        default=None,
        description="Maximum value for quantitative filters (e.g., '50000', '#2025-12-31#' for dates)",
    )
    datasource_name: str | None = Field(
        default=None,
        description="Datasource name. If omitted and only one datasource exists, it is used automatically.",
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
    """Reject an unknown filter_type or mode, then inputs that kind of filter doesn't use.

    filter_type and mode are compared in lower case; an empty list or text counts
    as not given.

    Raises:
        ToolFailure: If filter_type or mode is unknown, or an input is not used by
            that kind of filter; the message says why.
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


def _categorical_filter(
    params: AddWorksheetFilterInput,
    mode: str,
    qualified_ref: str,
    qualified_name: str,
    column: etree._Element,
) -> etree._Element:
    """Build a detached categorical ``<filter>`` for mode include, exclude or all.

    Returns:
        The filter element.

    Raises:
        ToolFailure: If include or exclude come without values; the message says
            why.
    """
    nsmap = {"user": "http://www.tableausoftware.com/xml/user"}
    filt = etree.Element("filter", nsmap=nsmap)
    filt.set("class", "categorical")
    filt.set("column", qualified_ref)

    if mode == "all":
        # All values; the tool shows the filter box for this mode
        gf = etree.SubElement(filt, "groupfilter")
        gf.set("function", "level-members")
        gf.set("level", qualified_name)
        gf.set(f"{_USER_NS}ui-enumeration", "all")
        gf.set(f"{_USER_NS}ui-marker", "enumerate")
        return filt

    values = params.values
    if not values:
        raise ToolFailure(f"'values' required for categorical {mode} filter.")

    if mode == "include":
        gf = etree.SubElement(filt, "groupfilter")
        if len(values) == 1:
            # Single value — use member function
            gf.set("function", "member")
            gf.set("level", qualified_name)
            gf.set("member", _member(values[0], column))
            gf.set(f"{_USER_NS}ui-domain", "relevant")
        else:
            # Multiple values — use union
            gf.set("function", "union")
            gf.set(f"{_USER_NS}ui-domain", "database")
        gf.set(f"{_USER_NS}ui-enumeration", "inclusive")
        gf.set(f"{_USER_NS}ui-marker", "enumerate")
        if len(values) > 1:
            for val in values:
                member = etree.SubElement(gf, "groupfilter")
                member.set("function", "member")
                member.set("level", qualified_name)
                member.set("member", _member(val, column))
    else:
        gf = etree.SubElement(filt, "groupfilter")
        gf.set("function", "except")
        gf.set(f"{_USER_NS}ui-domain", "database")
        gf.set(f"{_USER_NS}ui-enumeration", "inclusive")
        gf.set(f"{_USER_NS}ui-marker", "enumerate")

        # All members
        all_members = etree.SubElement(gf, "groupfilter")
        all_members.set("function", "level-members")
        all_members.set("level", qualified_name)

        # Members to exclude
        if len(values) == 1:
            exc = etree.SubElement(gf, "groupfilter")
            exc.set("function", "member")
            exc.set("level", qualified_name)
            exc.set("member", _member(values[0], column))
        else:
            exc_union = etree.SubElement(gf, "groupfilter")
            exc_union.set("function", "union")
            for val in values:
                member = etree.SubElement(exc_union, "groupfilter")
                member.set("function", "member")
                member.set("level", qualified_name)
                member.set("member", _member(val, column))

    return filt


def _quantitative_filter(
    params: AddWorksheetFilterInput, mode: str, qualified_ref: str
) -> etree._Element:
    """Build a detached quantitative ``<filter>`` for mode range, min or max.

    Returns:
        The filter element.

    Raises:
        ToolFailure: If a bound the mode needs is missing; the message says why.
    """
    nsmap = {"user": "http://www.tableausoftware.com/xml/user"}
    filt = etree.Element("filter", nsmap=nsmap)
    filt.set("class", "quantitative")
    filt.set("column", qualified_ref)
    filt.set("included-values", "in-range")

    if mode == "range":
        if not params.min_value or not params.max_value:
            raise ToolFailure(
                "Both 'min_value' and 'max_value' required for quantitative range filter."
            )
        etree.SubElement(filt, "min").text = params.min_value
        etree.SubElement(filt, "max").text = params.max_value
        return filt

    if mode == "min":
        if not params.min_value:
            raise ToolFailure("'min_value' required for quantitative min filter.")
        etree.SubElement(filt, "min").text = params.min_value
        return filt

    if not params.max_value:
        raise ToolFailure("'max_value' required for quantitative max filter.")
    etree.SubElement(filt, "max").text = params.max_value
    return filt


@mcp.tool(
    name="tableau_add_worksheet_filter",
    annotations=tool_labels(
        read_only=False,
        destructive=False,
        idempotent=True,
        title="Add a Filter to a Worksheet",
    ),
)
async def tableau_add_worksheet_filter(params: AddWorksheetFilterInput) -> str:
    """Add a categorical or quantitative filter to a worksheet.

    Supports:
    - Categorical include: keep only specified values
    - Categorical exclude: remove specified values
    - Categorical all: keep all values and show a filter box on the sheet
    - Quantitative range: filter by min/max numeric or date range
    - Quantitative min/max: filter by single bound

    Inputs the chosen filter_type and mode don't use are an error. The new filter
    replaces a filter of the view on the same field and derivation.

    Returns:
        One line: added or replaced, the resolved field in short form
        (``none:Region:nk``) and the worksheet, plus the other sheets that keep
        the replaced filter's shared filter group and the dashboards and stories
        whose filter cards of the replaced filter were removed.

    Raises:
        ToolFailure: If the inputs don't fit, or the worksheet, datasource or field
            is not found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    _check_unused_inputs(params)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)

    # Find the <view> element inside <table>
    table = ws.find(".//table")
    if table is None:
        raise ToolFailure(
            f"Worksheet '{params.worksheet_name}' has no <table> element."
        )

    ds_elem = _pick_datasource(root, params.datasource_name)

    # Resolve the field
    info = _resolve_sheet_field(root, params.field_name, ds_elem, ds_param=True)
    if info is None:
        raise ToolFailure(
            f"Could not resolve field '{params.field_name}' in datasource."
        )

    qualified_ref = str(info["qualified_ref"])
    qualified_name = str(info["qualified_name"])
    column = info["column_elem"]

    # Build the filter detached; it goes into the view once all checks passed.
    # _check_unused_inputs has accepted filter_type and mode.
    filter_type = params.filter_type.lower()
    mode = params.mode.lower()
    if filter_type == "categorical":
        filt = _categorical_filter(params, mode, qualified_ref, qualified_name, column)
    else:
        filt = _quantitative_filter(params, mode, qualified_ref)

    view = table.find("view")
    if view is None:
        view = _insert_in_order(table, "view", _TABLE_ORDER)
    removed = _remove_same_field_filters(view, qualified_ref)
    zones: list[str] = []
    for old in removed:
        if (old_ref := old.get("column", "")) != qualified_ref:
            _remove_filter_box(root, params.worksheet_name, view, old_ref)
            zones += _remove_filter_zones(root, params.worksheet_name, old_ref)
    _insert_after_last(view, filt, _VIEW_PRECEDING)
    if mode == "all":
        _show_filter_box(root, params.worksheet_name, view, filt.get("column", ""))
    notes = _add_dependencies(view, ds_elem, [info])

    _store_workbook(params.filepath, tree)

    verb = "Replaced" if removed else "Added"
    return _reply(
        f"{verb} filter {_short_ref(qualified_ref)} on '{params.worksheet_name}'.",
        *notes,
        _sharing_note(root, params.worksheet_name, removed, replaced=True),
        _also("removed", [_filter_zones_note(zones)]),
    )


class RemoveWorksheetFilterInput(BaseModel):
    """Input for removing filters from a worksheet."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    field_name: str | None = Field(
        default=None,
        description="Field name of filter to remove. If omitted, removes all filters.",
    )


@mcp.tool(
    name="tableau_remove_worksheet_filter",
    description="Remove a filter from a worksheet. Specify field_name to remove specific filter, or omit to remove all.",
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_remove_worksheet_filter(params: RemoveWorksheetFilterInput) -> str:
    """Remove filters from a worksheet.

    Returns:
        One line: the number of removed filters, the worksheet, the other
        worksheets that keep a removed shared filter, and the dashboards and
        stories whose filter cards were removed.

    Raises:
        ToolFailure: If the worksheet is not found or no filter matches; the
            message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)
    ds, _ = _find_ws_datasource(root, ws)

    matches = _field_matcher(root, ds, params.field_name or "")
    removed: list[etree._Element] = []
    zones: list[str] = []
    for filt in ws.findall(".//filter"):
        if params.field_name and not matches(filt.get("column", "")):
            continue
        parent = filt.getparent()
        if parent is not None:
            _remove_filter_box(
                root, params.worksheet_name, parent, filt.get("column", "")
            )
            zones += _remove_filter_zones(
                root, params.worksheet_name, filt.get("column", "")
            )
            parent.remove(filt)
        removed.append(filt)

    if not removed:
        raise ToolFailure("No matching filters found.")

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Removed {_count(len(removed), 'filter')} from '{params.worksheet_name}'.",
        _sharing_note(root, params.worksheet_name, removed, replaced=False),
        _also("removed", [_filter_zones_note(zones)]),
    )


class AddRelativeDateFilterInput(BaseModel):
    """Input for adding a relative date filter to a worksheet."""

    filepath: WorkbookPath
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
    datasource_name: str | None = Field(
        default=None,
        description="Datasource name (detected from the worksheet if omitted)",
    )


@mcp.tool(
    name="tableau_add_relative_date_filter",
    description=(
        "Add a relative date filter (Last N months, YTD, current quarter, etc.). "
        "Supports: last/next/current/todate/lastn/nextn with years/quarters/months/weeks/days."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_add_relative_date_filter(params: AddRelativeDateFilterInput) -> str:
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
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)
    ds, ds_name = _find_ws_datasource(root, ws, params.datasource_name)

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
        raise ToolFailure(f"Field '{params.field_name}' not found.")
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

    table = ws.find(".//table")
    if table is None:
        raise ToolFailure(
            f"Worksheet '{params.worksheet_name}' has no <table> element."
        )

    filt = etree.Element("filter")
    filt.set("class", "relative-date")
    filt.set("column", qualified)
    filt.set("first-period", str(first))
    filt.set("last-period", str(last))
    filt.set("include-future", "false" if rt == "todate" else "true")
    filt.set("include-null", str(params.include_null).lower())
    v2 = _manifest_has(root, "ISO8601PeriodTypes")
    filt.set("period-type-v2" if v2 else "period-type", period)

    view = table.find("view")
    if view is None:
        view = _insert_in_order(table, "view", _TABLE_ORDER)
    removed = _remove_same_field_filters(view, qualified)
    zones: list[str] = []
    for old in removed:
        if (old_ref := old.get("column", "")) != qualified:
            _remove_filter_box(root, params.worksheet_name, view, old_ref)
            zones += _remove_filter_zones(root, params.worksheet_name, old_ref)
    _insert_after_last(view, filt, _VIEW_PRECEDING)
    notes = _add_dependencies(view, ds, [info])

    _store_workbook(params.filepath, tree)
    verb = "Replaced" if removed else "Added"
    return _reply(
        f"{verb} relative date filter of '{params.field_name}' on "
        f"'{params.worksheet_name}'.",
        *notes,
        _sharing_note(root, params.worksheet_name, removed, replaced=True),
        _also("removed", [_filter_zones_note(zones)]),
        _datasource_note(root, params.datasource_name, ds),
    )
