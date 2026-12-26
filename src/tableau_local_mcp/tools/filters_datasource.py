"""MCP tools that add and remove datasource filters."""

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import (
    _find_column_in_ds,
    _find_datasource,
    _ref_matches_field,
)
from tableau_local_mcp.xml_order import _insert_in_ds_order


class AddDatasourceFilterInput(BaseModel):
    """Input for adding a datasource-level filter."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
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


def _check_unused_inputs(params: AddDatasourceFilterInput) -> str | None:
    """Reject criteria of more than one kind: include, exclude, or a range.

    An empty list or text counts as not given.

    Returns:
        An ``Error …`` reply naming every given criterion, or None.
    """
    given = {
        "include_values": params.include_values,
        "exclude_values": params.exclude_values,
        "min_value": params.min_value,
        "max_value": params.max_value,
    }
    names = [name for name, value in given.items() if value]
    kinds = sum(
        bool(kind)
        for kind in (
            params.include_values,
            params.exclude_values,
            params.min_value or params.max_value,
        )
    )
    if kinds > 1:
        listed = f"{', '.join(names[:-1])} and {names[-1]}"
        return f"Error: {listed} can't be combined; give only one kind."
    return None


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
    categorical include/exclude and range filters. Criteria of different kinds
    (include, exclude, range) are an error.
    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, datasource_name, field_name, and filter criteria.

    Returns:
        str: Confirmation with filter details.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        error = _check_unused_inputs(params)
        if error:
            return error
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        # Validate everything before the tree changes
        if not (
            params.include_values
            or params.exclude_values
            or params.min_value
            or params.max_value
        ):
            return (
                "Error: Provide include_values, exclude_values, or min_value/max_value."
            )
        col = _find_column_in_ds(ds, params.field_name, ignore_case=True)
        if col is None:
            return (
                f"Error: Field '{params.field_name}' not found in datasource "
                f"'{ds_caption}'."
            )
        field_ref = col.get("name", "")

        # A field has at most one datasource filter: the new one replaces the old
        for old in ds.findall("filter"):
            if old.get("column") == field_ref:
                ds.remove(old)

        filter_elem = _insert_in_ds_order(ds, "filter")
        values = params.include_values or params.exclude_values

        if values:
            filter_elem.set("class", "categorical")
            filter_elem.set("column", field_ref)
            if params.include_values:
                enumeration = "inclusive"
                detail = f"Include: {', '.join(values)}"
            else:
                enumeration = "exclusive"
                detail = f"Exclude: {', '.join(values)}"

            groupfilter = etree.SubElement(filter_elem, "groupfilter")
            groupfilter.set("function", "union")
            groupfilter.set(
                "{http://www.tableausoftware.com/xml/user}ui-domain", "relevant"
            )
            groupfilter.set(
                "{http://www.tableausoftware.com/xml/user}ui-enumeration", enumeration
            )
            groupfilter.set(
                "{http://www.tableausoftware.com/xml/user}ui-marker", "enumerate"
            )

            for val in values:
                gf = etree.SubElement(groupfilter, "groupfilter")
                gf.set("function", "member")
                gf.set("level", field_ref)
                gf.set("member", f'"{val}"')

        else:
            filter_elem.set("class", "quantitative")
            filter_elem.set("column", field_ref)
            filter_elem.set("included-values", "in-range")

            # The schema allows the bounds only as child elements
            if params.min_value:
                etree.SubElement(filter_elem, "min").text = params.min_value
            if params.max_value:
                etree.SubElement(filter_elem, "max").text = params.max_value

            detail = (
                f"Range: {params.min_value or '...'} to {params.max_value or '...'}"
            )

        _store_workbook(params.filepath, tree)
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

    filepath: WorkbookPath
    field_name: str | None = Field(
        default=None,
        description="Field name to remove filter for. If omitted, removes all.",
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
        ds, _ = _find_datasource(tree, params.datasource_name)

        removed = 0
        for filt in ds.findall("filter"):
            if params.field_name is None or _ref_matches_field(
                ds, filt.get("column", ""), params.field_name
            ):
                ds.remove(filt)
                removed += 1

        if removed == 0:
            return "No matching datasource filters found."

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Removed {removed} datasource filter(s)\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
