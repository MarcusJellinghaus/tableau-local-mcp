"""MCP tools that add and remove datasource filters."""

import os

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit
from tableau_local_mcp.xml_helpers import _find_datasource, _insert_in_ds_order


class AddDatasourceFilterInput(BaseModel):
    """Input for adding a datasource-level filter."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    field_name: str = Field(
        ..., description="The field to filter on (e.g., 'Region', 'Order Date')"
    )
    include_values: list[str] | None = Field(
        default=None, description="Values to include (for categorical filters)"
    )
    exclude_values: list[str] | None = Field(
        default=None, description="Values to exclude (for categorical filters)"
    )
    min_value: str | None = Field(
        default=None, description="Minimum value (for range/date filters)"
    )
    max_value: str | None = Field(
        default=None, description="Maximum value (for range/date filters)"
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


@mcp.tool(
    name="tableau_add_datasource_filter",
    annotations=ToolAnnotations(
        title="Add a Datasource Filter",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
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
        tree = _parse_workbook_for_edit(params.filepath)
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


class RemoveDatasourceFilterInput(BaseModel):
    """Input for removing datasource filters."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    field_name: str | None = Field(
        default=None, description="Field name to remove filter for. None = remove all."
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto if only one)"
    )


@mcp.tool(
    name="tableau_remove_datasource_filter",
    description="Remove a datasource-level filter. Specify field_name for a specific filter, or omit to remove all.",
)
async def tableau_remove_datasource_filter(params: RemoveDatasourceFilterInput) -> str:
    """Remove datasource filters.

    Returns:
        Markdown confirmation, or a one-line message when nothing matched or on error.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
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
