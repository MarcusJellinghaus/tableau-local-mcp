"""MCP tools that add and remove datasource filters."""

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.field_refs import _field_matcher, _stored_field_name
from tableau_local_mcp.models_common import (
    RemoveAll,
    ToolInput,
    WorkbookPath,
    _removal_target,
)
from tableau_local_mcp.replies import _count, _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import _find_column_in_ds, _find_datasource
from tableau_local_mcp.xml_order import _insert_in_ds_order


class AddDatasourceFilterInput(ToolInput):
    """Input for adding a datasource-level filter."""

    model_config = ConfigDict(str_strip_whitespace=True)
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


def _check_unused_inputs(params: AddDatasourceFilterInput) -> None:
    """Reject criteria of more than one kind: include, exclude, or a range.

    An empty list or text counts as not given.

    Raises:
        ToolFailure: If criteria of more than one kind are given; the message
            names every given criterion.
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
        raise ToolFailure(f"{listed} can't be combined; give only one kind.")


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

    Args:
        params: Contains filepath, datasource_name, field_name, and filter criteria.

    Returns:
        One line: added or replaced, the field, and that the filter applies to all
        worksheets of the datasource.

    Raises:
        ToolFailure: If the criteria are missing or don't fit, or the field is not
            found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    _check_unused_inputs(params)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)

    # Validate everything before the tree changes
    if not (
        params.include_values
        or params.exclude_values
        or params.min_value
        or params.max_value
    ):
        raise ToolFailure(
            "Provide include_values, exclude_values, or min_value/max_value."
        )
    col = _find_column_in_ds(ds, params.field_name, ignore_case=True)
    if col is None:
        raise ToolFailure(
            f"Field '{params.field_name}' not found in datasource '{ds_caption}'."
        )
    field_ref = col.get("name", "")

    # A field has at most one datasource filter: the new one replaces the old
    replaced = False
    for old in ds.findall("filter"):
        if old.get("column") == field_ref:
            ds.remove(old)
            replaced = True

    filter_elem = _insert_in_ds_order(ds, "filter")
    values = params.include_values or params.exclude_values

    if values:
        filter_elem.set("class", "categorical")
        filter_elem.set("column", field_ref)
        enumeration = "inclusive" if params.include_values else "exclusive"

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

    _store_workbook(params.filepath, tree)
    verb = "Replaced" if replaced else "Added"
    return _reply(
        f"{verb} datasource filter on '{params.field_name}'; applies to all "
        f"worksheets of '{ds_caption}'."
    )


class RemoveDatasourceFilterInput(ToolInput):
    """Input for removing datasource filters."""

    filepath: WorkbookPath
    field_name: str | None = Field(
        default=None, description="Field whose filter to remove"
    )
    remove_all: RemoveAll = False
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto if only one)"
    )


@mcp.tool(
    name="tableau_remove_datasource_filter",
    description=(
        "Remove a datasource-level filter: give field_name, or remove_all=true for "
        "all filters of the one datasource."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_remove_datasource_filter(params: RemoveDatasourceFilterInput) -> str:
    """Remove datasource filters.

    Returns:
        One line: the number of removed filters and the datasource.

    Raises:
        ToolFailure: If the datasource is not found, no filter matches, or not
            exactly one of field_name and remove_all is given; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ds, ds_caption = _find_datasource(tree, params.datasource_name)
    filters = ds.findall("filter")
    names = (_stored_field_name(root, ds, f.get("column", "")) for f in filters)
    target = _removal_target(
        params.field_name,
        params.remove_all,
        list(dict.fromkeys(names)),
        f"filters of '{ds_caption}'",
        "field_name",
        nothing="No matching datasource filters found.",
    )
    matches = _field_matcher(root, ds, target or "", own_only=True)

    removed = 0
    for filt in filters:
        if target is None or matches(filt.get("column", "")):
            ds.remove(filt)
            removed += 1

    if removed == 0:
        raise ToolFailure("No matching datasource filters found.")

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Removed {_count(removed, 'datasource filter')} from '{ds_caption}'."
    )
