"""MCP tools that add and remove worksheet filters, including relative date filters."""

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import _TABLE_ORDER, _add_dependencies
from tableau_local_mcp.xml_helpers import (
    _find_column_in_ds,
    _find_ws_datasource,
    _ref_matches_field,
    _resolve_field_full,
)
from tableau_local_mcp.xml_order import (
    _VIEW_PRECEDING,
    _insert_after_last,
    _insert_in_order,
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

# Accepted period types -> the period-type-v2 value
_PERIODS = {
    "years": "year",
    "quarters": "quarter",
    "months": "month",
    "weeks": "week",
    "days": "day",
}


def _remove_same_field_filters(view: etree._Element, column_ref: str) -> None:
    """Remove filters on the same datasource and prefix:name as column_ref, any suffix.

    A new filter replaces an old one on the same field and derivation, so a
    ``none:`` filter goes whatever its suffix, while date-part filters on the
    same field (``yr:``, ``mn:`` ...) stay.
    """

    def key(ref: str) -> str:
        return ref.rsplit(":", 1)[0] if ref.count(":") >= 2 else ref

    wanted = key(column_ref)
    for filt in view.findall("filter"):
        if key(filt.get("column", "")) == wanted:
            view.remove(filt)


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
            "'exclude' (remove listed values), 'all' (show all - quick filter). "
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


def _check_unused_inputs(params: AddWorksheetFilterInput) -> str | None:
    """Reject an unknown filter_type or mode, then inputs that kind of filter doesn't use.

    filter_type and mode are compared in lower case; an empty list or text counts
    as not given.

    Returns:
        An ``Error …`` reply, or None when the inputs fit the filter.
    """
    filter_type, mode = params.filter_type.lower(), params.mode.lower()
    modes = [m for t, m in _USED_INPUTS if t == filter_type]
    if not modes:
        return f"Error: Unknown filter_type '{filter_type}'. Use 'categorical' or 'quantitative'."
    if mode not in modes:
        return f"Error: Unknown mode '{mode}' for {filter_type} filter. Use: {', '.join(modes)}"
    given = {
        "values": params.values,
        "min_value": params.min_value,
        "max_value": params.max_value,
    }
    used = _USED_INPUTS[(filter_type, mode)]
    unused = [name for name, value in given.items() if value and name not in used]
    if not unused:
        return None
    if len(unused) == 1:
        return f"Error: {unused[0]} is not used by {filter_type} filters with mode '{mode}'; omit it."
    listed = f"{', '.join(unused[:-1])} and {unused[-1]}"
    return f"Error: {listed} are not used by {filter_type} filters with mode '{mode}'; omit them."


@mcp.tool(
    name="tableau_add_worksheet_filter",
    annotations=ToolAnnotations(
        title="Add a Filter to a Worksheet", readOnlyHint=False
    ),
)
async def tableau_add_worksheet_filter(params: AddWorksheetFilterInput) -> str:
    """Add a categorical or quantitative filter to a worksheet.

    Supports:
    - Categorical include: keep only specified values
    - Categorical exclude: remove specified values
    - Categorical all: show all values (useful for quick filter display)
    - Quantitative range: filter by min/max numeric or date range
    - Quantitative min/max: filter by single bound

    Inputs the chosen filter_type and mode don't use are an error.
    Call tableau_save_workbook afterwards to persist.

    Returns:
        Markdown summary of the filter, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        error = _check_unused_inputs(params)
        if error:
            return error
        root = tree.getroot()
        nsmap = {"user": "http://www.tableausoftware.com/xml/user"}

        # Find the worksheet
        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            available = [w.get("name", "") for w in root.findall(".//worksheet")]
            return f"Error: Worksheet '{params.worksheet_name}' not found. Available: {', '.join(available)}"

        # Find the <view> element inside <table>
        table = ws.find(".//table")
        if table is None:
            return f"Error: Worksheet '{params.worksheet_name}' has no <table> element."

        # Resolve datasource
        datasources = [
            ds
            for ds in root.findall("./datasources/datasource")
            if ds.get("name", "") != "Parameters"
        ]
        if not datasources:
            return "Error: No datasources found in workbook."

        ds_elem = None
        if params.datasource_name:
            for ds in datasources:
                if (
                    ds.get("name") == params.datasource_name
                    or ds.get("caption") == params.datasource_name
                ):
                    ds_elem = ds
                    break
            if ds_elem is None:
                names = [
                    f"{ds.get('caption', '')} ({ds.get('name', '')})"
                    for ds in datasources
                ]
                return f"Datasource not found. Available: {', '.join(names)}"
        elif len(datasources) == 1:
            ds_elem = datasources[0]
        else:
            names = [
                f"{ds.get('caption', '')} ({ds.get('name', '')})" for ds in datasources
            ]
            return f"Multiple datasources. Please specify datasource_name. Available: {', '.join(names)}"

        ds_name = ds_elem.get("name", "")

        # Resolve the field
        info = _resolve_field_full(params.field_name, ds_elem, ds_name)
        if info is None:
            return (
                f"Error: Could not resolve field '{params.field_name}' in datasource."
            )

        qualified_ref = info["qualified_ref"]
        qualified_name = info["qualified_name"]
        column = info["column_elem"]

        # Build the filter detached; it goes into the view once all checks passed
        filter_type = params.filter_type.lower()
        mode = params.mode.lower()

        if filter_type == "categorical":
            filt = etree.Element("filter", nsmap=nsmap)
            filt.set("class", "categorical")
            filt.set("column", qualified_ref)

            if mode == "all":
                # Show all values — quick filter
                gf = etree.SubElement(filt, "groupfilter")
                gf.set("function", "level-members")
                gf.set("level", qualified_name)
                gf.set("{http://www.tableausoftware.com/xml/user}ui-enumeration", "all")
                gf.set(
                    "{http://www.tableausoftware.com/xml/user}ui-marker", "enumerate"
                )
                desc = "all values (quick filter)"

            elif mode == "include":
                if not params.values:
                    return "Error: 'values' required for categorical include filter."

                if len(params.values) == 1:
                    # Single value — use member function
                    gf = etree.SubElement(filt, "groupfilter")
                    gf.set("function", "member")
                    gf.set("level", qualified_name)
                    gf.set("member", _member(params.values[0], column))
                    gf.set(
                        "{http://www.tableausoftware.com/xml/user}ui-domain", "relevant"
                    )
                    gf.set(
                        "{http://www.tableausoftware.com/xml/user}ui-enumeration",
                        "inclusive",
                    )
                    gf.set(
                        "{http://www.tableausoftware.com/xml/user}ui-marker",
                        "enumerate",
                    )
                else:
                    # Multiple values — use union
                    gf = etree.SubElement(filt, "groupfilter")
                    gf.set("function", "union")
                    gf.set(
                        "{http://www.tableausoftware.com/xml/user}ui-domain", "database"
                    )
                    gf.set(
                        "{http://www.tableausoftware.com/xml/user}ui-enumeration",
                        "inclusive",
                    )
                    gf.set(
                        "{http://www.tableausoftware.com/xml/user}ui-marker",
                        "enumerate",
                    )
                    for val in params.values:
                        member = etree.SubElement(gf, "groupfilter")
                        member.set("function", "member")
                        member.set("level", qualified_name)
                        member.set("member", _member(val, column))
                desc = f"include {len(params.values)} values: {', '.join(params.values[:5])}"
                if len(params.values) > 5:
                    desc += f"... (+{len(params.values) - 5} more)"

            elif mode == "exclude":
                if not params.values:
                    return "Error: 'values' required for categorical exclude filter."

                gf = etree.SubElement(filt, "groupfilter")
                gf.set("function", "except")
                gf.set("{http://www.tableausoftware.com/xml/user}ui-domain", "database")
                gf.set(
                    "{http://www.tableausoftware.com/xml/user}ui-enumeration",
                    "inclusive",
                )
                gf.set(
                    "{http://www.tableausoftware.com/xml/user}ui-marker", "enumerate"
                )

                # All members
                all_members = etree.SubElement(gf, "groupfilter")
                all_members.set("function", "level-members")
                all_members.set("level", qualified_name)

                # Members to exclude
                if len(params.values) == 1:
                    exc = etree.SubElement(gf, "groupfilter")
                    exc.set("function", "member")
                    exc.set("level", qualified_name)
                    exc.set("member", _member(params.values[0], column))
                else:
                    exc_union = etree.SubElement(gf, "groupfilter")
                    exc_union.set("function", "union")
                    for val in params.values:
                        member = etree.SubElement(exc_union, "groupfilter")
                        member.set("function", "member")
                        member.set("level", qualified_name)
                        member.set("member", _member(val, column))

                desc = f"exclude {len(params.values)} values: {', '.join(params.values[:5])}"
                if len(params.values) > 5:
                    desc += f"... (+{len(params.values) - 5} more)"
            else:
                return f"Error: Unknown mode '{mode}' for categorical filter. Use 'include', 'exclude', or 'all'."

        elif filter_type == "quantitative":
            filt = etree.Element("filter", nsmap=nsmap)
            filt.set("class", "quantitative")
            filt.set("column", qualified_ref)
            filt.set("included-values", "in-range")

            if mode == "range":
                if not params.min_value or not params.max_value:
                    return "Error: Both 'min_value' and 'max_value' required for quantitative range filter."
                mn = etree.SubElement(filt, "min")
                mn.text = params.min_value
                mx = etree.SubElement(filt, "max")
                mx.text = params.max_value
                desc = f"range {params.min_value} to {params.max_value}"

            elif mode == "min":
                if not params.min_value:
                    return "Error: 'min_value' required for quantitative min filter."
                filt.set("included-values", "in-range")
                mn = etree.SubElement(filt, "min")
                mn.text = params.min_value
                desc = f"min {params.min_value}"

            elif mode == "max":
                if not params.max_value:
                    return "Error: 'max_value' required for quantitative max filter."
                filt.set("included-values", "in-range")
                mx = etree.SubElement(filt, "max")
                mx.text = params.max_value
                desc = f"max {params.max_value}"

            else:
                return f"Error: Unknown mode '{mode}' for quantitative filter. Use 'range', 'min', or 'max'."

        else:
            return f"Error: Unknown filter_type '{filter_type}'. Use 'categorical' or 'quantitative'."

        view = table.find("view")
        if view is None:
            view = _insert_in_order(table, "view", _TABLE_ORDER)
        _remove_same_field_filters(view, qualified_ref)
        _insert_after_last(view, filt, _VIEW_PRECEDING)
        _add_dependencies(view, ds_elem, [info])

        # Cache modified tree
        _store_workbook(params.filepath, tree)

        return (
            f"✅ Added **{filter_type}** filter to worksheet **{params.worksheet_name}**\n\n"
            f"**Field:** {params.field_name}\n"
            f"**Column:** `{qualified_ref}`\n"
            f"**Filter:** {desc}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )

    except Exception as e:
        return f"Error adding filter: {type(e).__name__}: {e}"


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
)
async def tableau_remove_worksheet_filter(params: RemoveWorksheetFilterInput) -> str:
    """Remove filters from a worksheet.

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

        ds, _ = _find_ws_datasource(root, ws)

        removed = 0
        for filt in ws.findall(".//filter"):
            if params.field_name:
                if _ref_matches_field(ds, filt.get("column", ""), params.field_name):
                    parent = filt.getparent()
                    if parent is not None:
                        parent.remove(filt)
                    removed += 1
            else:
                parent = filt.getparent()
                if parent is not None:
                    parent.remove(filt)
                removed += 1

        if removed == 0:
            return "No matching filters found."

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Removed {removed} filter(s) from **{params.worksheet_name}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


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
)
async def tableau_add_relative_date_filter(params: AddRelativeDateFilterInput) -> str:
    """Add a relative date filter to a worksheet.

    Returns:
        Markdown confirmation, or a one-line error message.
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

        ds, ds_name = _find_ws_datasource(root, ws, params.datasource_name)

        p = params.period_type.lower()
        rt = _RANGE_TYPES.get(params.range_type.lower())
        if rt is None:
            return (
                f"Error: Invalid range_type '{params.range_type}'. "
                f"Use: {', '.join(_RANGE_TYPES)}"
            )
        period = _PERIODS.get(p)
        if period is None:
            return f"Error: Invalid period. Use: {', '.join(_PERIODS)}"
        n = params.range_n
        if rt in ("last", "next") and (n is None or n < 1):
            return (
                f"Error: range_type '{params.range_type}' needs range_n of 1 or more."
            )
        if rt in ("current", "todate") and n is not None:
            return (
                f"Error: range_n is not allowed with range_type '{params.range_type}'."
            )

        col = _find_column_in_ds(ds, params.field_name)
        if col is None:
            return f"Error: Field '{params.field_name}' not found."
        if col.get("datatype") not in ("date", "datetime"):
            return (
                f"Error: Field '{params.field_name}' is not a date or datetime field."
            )

        col_name = col.get("name", "").strip("[]")
        info = _resolve_field_full(f"none:{col_name}:qk", ds, ds_name)
        if info is None:
            return f"Error: Field '{params.field_name}' not found."
        qualified = str(info["qualified_ref"])

        # Offsets relative to the current period (0)
        if rt == "last" and n is not None:
            first, last, desc = -(n - 1), 0, f"last {n} {p}"
        elif rt == "next" and n is not None:
            first, last, desc = 1, n, f"next {n} {p}"
        elif rt == "current":
            first, last, desc = 0, 0, f"current {period}"
        else:
            first, last, desc = 0, 0, f"{period} to date"

        table = ws.find(".//table")
        if table is None:
            return "Error: No table element."

        filt = etree.Element("filter")
        filt.set("class", "relative-date")
        filt.set("column", qualified)
        filt.set("first-period", str(first))
        filt.set("last-period", str(last))
        filt.set("include-future", "false" if rt == "todate" else "true")
        filt.set("include-null", str(params.include_null).lower())
        filt.set("period-type-v2", period)

        view = table.find("view")
        if view is None:
            view = _insert_in_order(table, "view", _TABLE_ORDER)
        _remove_same_field_filters(view, qualified)
        _insert_after_last(view, filt, _VIEW_PRECEDING)
        _add_dependencies(view, ds, [info])

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Added relative date filter on **{params.field_name}**: **{desc}**\n\n"
            f"**Worksheet:** {params.worksheet_name}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
