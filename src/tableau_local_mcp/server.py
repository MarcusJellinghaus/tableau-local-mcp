# mypy: ignore-errors
# ruff: noqa: D101, D102, D103, D205, D212, D415
# ruff: noqa: F541, F841
# ruff: noqa: UP006, UP035, UP045
# pylint: disable=f-string-without-interpolation,unused-variable
"""
Tableau Local Workbook MCP Server
=================================
A custom MCP server for reading and modifying Tableau Workbook (.twb/.twbx) files locally.
Designed for use with Claude Desktop via stdio transport.

Tools (Workbook Structure — Read):
  - tableau_read_workbook_structure: Parse and display workbook structure
  - tableau_list_fields: List all fields/columns in a datasource
  - tableau_list_calculated_fields: List all calculated fields with formulas
  - tableau_list_parameters: List all parameters in a workbook
  - tableau_list_sets: List all sets in a datasource

Tools (Workbook Structure — Write):
  - tableau_add_calculated_field: Add a new calculated field to a datasource
  - tableau_remove_calculated_field: Remove a calculated field from a datasource
  - tableau_add_parameter: Add a new parameter (range, list, or all-value)
  - tableau_remove_parameter: Remove a parameter
  - tableau_modify_parameter: Modify a parameter's value, range, or allowed values
  - tableau_add_set: Add a manual or Top N set
  - tableau_remove_set: Remove a set
  - tableau_add_group: Create custom groups (combine dimension values)
  - tableau_add_bin: Create bin fields (numeric ranges)
  - tableau_format_field: Set number/date format on a field
  - tableau_add_alias: Add display aliases to a field's values
  - tableau_organize_folders: Create/update field folders
  - tableau_add_datasource_filter: Add pre-filters at datasource level
  - tableau_modify_connection: Change datasource connection details
  - tableau_save_workbook: Save the modified workbook (creates backup first)

Tools (Visual Analysis — Read):
  - tableau_analyze_visuals: Analyze worksheet/dashboard visual configuration
  - tableau_list_custom_sql: Extract all Custom SQL queries from datasources
  - tableau_get_field_dependencies: Trace where a field is used across the workbook
  - tableau_list_actions: List all dashboard actions with full details
  - tableau_list_filters: List all filters with types and values
  - tableau_list_tooltips: List tooltip configurations for all worksheets

Tools (Dashboard & Worksheet — Write):
  - tableau_add_action: Add filter/highlight/URL actions to dashboards
  - tableau_remove_action: Remove an action by name
  - tableau_rename_worksheet: Rename worksheet and update all references
  - tableau_set_tooltip: Set or replace customized tooltips on worksheets
  - tableau_create_worksheet: Create a new worksheet with fields, marks, and encodings

Tools (Data Query via Hyper API):
  - tableau_list_hyper_tables: List all tables in a .hyper extract file
  - tableau_describe_hyper_table: Show column names, types, and row count for a table
  - tableau_query_hyper: Run SQL queries against .hyper extract data
"""

import os
from typing import List, Optional

from lxml import etree
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.tools import (  # noqa: F401
    actions,
    analysis_visuals,
    annotations,
    calc_fields,
    custom_sql,
    dashboard_layout,
    dashboards,
    encodings,
    field_dependencies,
    field_organization,
    field_properties,
    filters,
    filters_worksheet,
    formatting,
    groups_bins,
    hyper,
    parameters,
    sets,
    themes,
    tooltips,
    workbook,
    worksheets_combo,
    worksheets_create,
    worksheets_manage,
    worksheets_modify,
)
from tableau_local_mcp.workbook_io import _parse_workbook
from tableau_local_mcp.xml_helpers import (
    _find_column_in_ds,
    _find_datasource,
    _find_ws_datasource,
    _insert_in_ds_order,
)

# =============================================================================
# Input Models (Pydantic v2)
# =============================================================================


# --- Tier 2: Groups, Bins, Formatting, Aliases, Folders, Filters ---


class AddDatasourceFilterInput(BaseModel):
    """Input for adding a datasource-level filter."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    datasource_name: Optional[str] = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    field_name: str = Field(
        ..., description="The field to filter on (e.g., 'Region', 'Order Date')"
    )
    include_values: Optional[List[str]] = Field(
        default=None, description="Values to include (for categorical filters)"
    )
    exclude_values: Optional[List[str]] = Field(
        default=None, description="Values to exclude (for categorical filters)"
    )
    min_value: Optional[str] = Field(
        default=None, description="Minimum value (for range/date filters)"
    )
    max_value: Optional[str] = Field(
        default=None, description="Maximum value (for range/date filters)"
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


# =============================================================================
# Tier 2: Groups, Bins, Formatting, Aliases, Folders, Datasource Filters
# =============================================================================


@mcp.tool(
    name="tableau_add_datasource_filter",
    annotations={
        "title": "Add a Datasource Filter",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def tableau_add_datasource_filter(params: AddDatasourceFilterInput) -> str:
    """Add a pre-filter at the datasource level.

    Datasource filters apply to ALL worksheets using this datasource. Supports
    categorical include/exclude and range filters.
    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, datasource_name, field_name, and filter criteria.

    Returns:
        str: Confirmation with filter details.
    """
    try:
        tree = _parse_workbook(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        field_ref = f"[{params.field_name}]"

        if params.include_values:
            filter_elem = _insert_in_ds_order(ds, "filter")
            filter_elem.set("class", "categorical")
            filter_elem.set("column", field_ref)

            groupfilter = etree.SubElement(filter_elem, "groupfilter")
            groupfilter.set("function", "union")
            groupfilter.set(
                "{http://www.tableausoftware.com/xml/user}ui-domain", "relevant"
            )
            groupfilter.set(
                "{http://www.tableausoftware.com/xml/user}ui-enumeration", "inclusive"
            )
            groupfilter.set(
                "{http://www.tableausoftware.com/xml/user}ui-marker", "enumerate"
            )

            for val in params.include_values:
                gf = etree.SubElement(groupfilter, "groupfilter")
                gf.set("function", "member")
                gf.set("level", field_ref)
                gf.set("member", f'"{val}"')

            detail = f"Include: {', '.join(params.include_values)}"

        elif params.exclude_values:
            filter_elem = _insert_in_ds_order(ds, "filter")
            filter_elem.set("class", "categorical")
            filter_elem.set("column", field_ref)

            groupfilter = etree.SubElement(filter_elem, "groupfilter")
            groupfilter.set("function", "union")
            groupfilter.set(
                "{http://www.tableausoftware.com/xml/user}ui-domain", "relevant"
            )
            groupfilter.set(
                "{http://www.tableausoftware.com/xml/user}ui-enumeration", "exclusive"
            )
            groupfilter.set(
                "{http://www.tableausoftware.com/xml/user}ui-marker", "enumerate"
            )

            for val in params.exclude_values:
                gf = etree.SubElement(groupfilter, "groupfilter")
                gf.set("function", "member")
                gf.set("level", field_ref)
                gf.set("member", f'"{val}"')

            detail = f"Exclude: {', '.join(params.exclude_values)}"

        elif params.min_value or params.max_value:
            filter_elem = _insert_in_ds_order(ds, "filter")
            filter_elem.set("class", "quantitative")
            filter_elem.set("column", field_ref)
            filter_elem.set("included-values", "in-range")

            if params.min_value:
                filter_elem.set("min", params.min_value)
            if params.max_value:
                filter_elem.set("max", params.max_value)

            detail = (
                f"Range: {params.min_value or '...'} to {params.max_value or '...'}"
            )

        else:
            return (
                "Error: Provide include_values, exclude_values, or min_value/max_value."
            )

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"Successfully added datasource filter to '{ds_caption}':\n\n"
            f"- **Field:** {params.field_name}\n"
            f"- **Filter:** {detail}\n\n"
            f"This filter applies to ALL worksheets using this datasource.\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error adding datasource filter: {type(e).__name__}: {e}"


# --- Tier 4: Phase 2 God Mode Write Tools ---


# =============================================================================
# Tool #37: Add Sort to Worksheet
# =============================================================================


class AddSortInput(BaseModel):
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
    sort_by_field: Optional[str] = Field(
        default=None,
        description="For 'field' sort: the measure to sort by (e.g., 'Sales')",
    )
    sort_aggregation: str = Field(
        default="sum",
        description="Aggregation for sort-by-field: 'sum', 'avg', 'min', 'max', 'count'",
    )
    manual_order: Optional[List[str]] = Field(
        default=None, description="For 'manual' sort: ordered list of values"
    )
    datasource_name: Optional[str] = Field(
        default=None,
        description="Datasource name (auto-detects from worksheet if omitted)",
    )


@mcp.tool(
    name="tableau_add_sort",
    description="Add sorting to a worksheet field. Supports natural (alphabetic), field-based (by measure), and manual ordering.",
)
async def tableau_add_sort(params: AddSortInput) -> str:
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()
        nsmap = {"user": "http://www.tableausoftware.com/xml/user"}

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

        # Build qualified column reference for the field being sorted
        if role == "dimension":
            qualified = f"[{ds_name}].[none:{col_name}:nk]"
        else:
            qualified = f"[{ds_name}].[sum:{col_name}:qk]"

        # Find the table/view inside worksheet
        table = ws.find(".//table")
        if table is None:
            return f"Error: Worksheet '{params.worksheet_name}' has no table element."

        view = table.find("view")
        if view is None:
            return f"Error: Worksheet has no view element."

        # Remove existing sort on this field
        for existing_sort in view.findall("manual-sort"):
            if existing_sort.get("column") == qualified:
                view.remove(existing_sort)
        for existing_sort in view.findall("sort"):
            if existing_sort.get("column") == qualified:
                view.remove(existing_sort)

        direction = params.direction.upper()
        if direction not in ("ASC", "DESC"):
            return "Error: direction must be 'ASC' or 'DESC'"

        if params.sort_type == "natural":
            sort_elem = etree.SubElement(view, "sort")
            sort_elem.set("class", "natural")
            sort_elem.set("column", qualified)
            sort_elem.set("direction", direction)
            desc = f"natural {direction}"

        elif params.sort_type == "field":
            if not params.sort_by_field:
                return "Error: 'sort_by_field' required for field-based sort."

            # Resolve sort-by field
            sort_col = _find_column_in_ds(ds, params.sort_by_field)

            if sort_col is None:
                return f"Error: Sort-by field '{params.sort_by_field}' not found in datasource."

            sort_col_name = sort_col.get("name", "").strip("[]")
            sort_qualified = f"[{ds_name}].[{sort_col_name}]"

            sort_elem = etree.SubElement(view, "sort")
            sort_elem.set("class", "computed")
            sort_elem.set("column", qualified)
            sort_elem.set("direction", direction)
            sort_elem.set("using", sort_qualified)
            sort_elem.set(
                "{http://www.tableausoftware.com/xml/user}sort-by-field-aggregation",
                params.sort_aggregation,
            )
            desc = f"by {params.sort_by_field} ({params.sort_aggregation}) {direction}"

        elif params.sort_type == "manual":
            if not params.manual_order:
                return "Error: 'manual_order' required for manual sort."

            sort_elem = etree.SubElement(view, "manual-sort")
            sort_elem.set("column", qualified)
            sort_elem.set("direction", direction)
            for val in params.manual_order:
                member = etree.SubElement(sort_elem, "dictionary")
                member.set("member", val)
            desc = f"manual order ({len(params.manual_order)} values) {direction}"
        else:
            return f"Error: Unknown sort_type '{params.sort_type}'. Use 'natural', 'field', or 'manual'."

        _workbook_cache[os.path.expanduser(params.filepath)] = tree

        return (
            f"✅ Added sort to worksheet **{params.worksheet_name}**\n\n"
            f"**Field:** {params.field_name}\n"
            f"**Sort:** {desc}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


# =============================================================================
# Tool #53: Remove Sort
# =============================================================================


class RemoveSortInput(BaseModel):
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    field_name: Optional[str] = Field(
        default=None,
        description="Field name to remove sort from. If None, removes all sorts.",
    )


@mcp.tool(
    name="tableau_remove_sort",
    description="Remove a sort from a worksheet. Specify field_name for a specific sort, or omit to remove all sorts.",
)
async def tableau_remove_sort(params: RemoveSortInput) -> str:
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()

        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        removed = 0
        for sort_el in ws.findall(".//sort"):
            if params.field_name:
                col = sort_el.get("column", "")
                if params.field_name in col or params.field_name.lower() in col.lower():
                    sort_el.getparent().remove(sort_el)
                    removed += 1
            else:
                sort_el.getparent().remove(sort_el)
                removed += 1

        if removed == 0:
            return "No matching sorts found."

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Removed {removed} sort(s) from **{params.worksheet_name}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


# =============================================================================
# Tool #54: Remove Datasource Filter
# =============================================================================


class RemoveDatasourceFilterInput(BaseModel):
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    field_name: Optional[str] = Field(
        default=None, description="Field name to remove filter for. None = remove all."
    )
    datasource_name: Optional[str] = Field(
        default=None, description="Datasource name (auto if only one)"
    )


@mcp.tool(
    name="tableau_remove_datasource_filter",
    description="Remove a datasource-level filter. Specify field_name for a specific filter, or omit to remove all.",
)
async def tableau_remove_datasource_filter(params: RemoveDatasourceFilterInput) -> str:
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()

        removed = 0
        for ds in root.findall(".//datasource"):
            ds_caption = ds.get("caption", "")
            ds_name_attr = ds.get("name", "")
            if ds_name_attr == "Parameters":
                continue
            if params.datasource_name and params.datasource_name not in (
                ds_caption,
                ds_name_attr,
            ):
                continue
            for filt in ds.findall("filter"):
                if params.field_name:
                    col = filt.get("column", "")
                    if params.field_name in col:
                        ds.remove(filt)
                        removed += 1
                else:
                    ds.remove(filt)
                    removed += 1

        if removed == 0:
            return "No matching datasource filters found."

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Removed {removed} datasource filter(s)\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


# =============================================================================
# Main
# =============================================================================


def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
