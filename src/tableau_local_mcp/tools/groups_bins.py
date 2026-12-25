"""MCP tools that add custom groups and numeric bins to a datasource."""

import os
from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit
from tableau_local_mcp.xml_helpers import _find_datasource, _insert_in_ds_order


class AddGroupInput(BaseModel):
    """Input for adding a custom group to a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    group_name: str = Field(
        ...,
        description="Display name for the group (e.g., 'Region Groups')",
        min_length=1,
        max_length=200,
    )
    field_name: str = Field(
        ..., description="The dimension field to group (e.g., 'State/Province')"
    )
    groups: dict[Any, Any] = Field(
        ...,
        description="Mapping of group label to list of members. Example: {'Northeast': ['New York', 'Massachusetts'], 'West Coast': ['California', 'Oregon']}",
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
    name="tableau_add_group",
    annotations=ToolAnnotations(
        title="Add a Custom Group",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
async def tableau_add_group(params: AddGroupInput) -> str:
    """Add a custom group to a datasource (combines dimension values into named groups).

    Example: Group states into 'Northeast', 'West Coast', etc.
    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, datasource_name, group_name, field_name,
            and groups dict mapping group labels to member lists.

    Returns:
        str: Confirmation with group details.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        for grp in ds.findall("group"):
            if grp.get("caption", "").lower() == params.group_name.lower():
                return f"Error: A group named '{params.group_name}' already exists in '{ds_caption}'."

        internal_name = f"[{params.group_name}]"

        # 1. Add the Column definition (Tableau needs this for groups as dimensions)
        col_elem = _insert_in_ds_order(ds, "column")
        col_elem.set("caption", params.group_name)
        col_elem.set("datatype", "string")
        col_elem.set("name", internal_name)
        col_elem.set("role", "dimension")
        col_elem.set("type", "nominal")

        calc_elem = etree.SubElement(col_elem, "calculation")
        calc_elem.set("class", "categorical-bin")
        calc_elem.set("column", f"[{params.field_name}]")
        calc_elem.set("new-bin", "true")

        # 2. Add the Group definition
        group_elem = _insert_in_ds_order(ds, "group")
        group_elem.set("caption", params.group_name)
        group_elem.set("name", internal_name)
        group_elem.set("name-style", "unqualified")
        group_elem.set(
            "{http://www.tableausoftware.com/xml/user}ui-builder", "group-filter"
        )

        # Tableau requires exactly ONE root <groupfilter> inside <group>
        root_gf = etree.SubElement(group_elem, "groupfilter")
        root_gf.set("function", "union")
        root_gf.set("{http://www.tableausoftware.com/xml/user}ui-domain", "relevant")
        root_gf.set(
            "{http://www.tableausoftware.com/xml/user}ui-enumeration", "inclusive"
        )
        root_gf.set("{http://www.tableausoftware.com/xml/user}ui-marker", "enumerate")

        for group_label, members in params.groups.items():
            gf_group = etree.SubElement(root_gf, "groupfilter")
            gf_group.set("function", "union")
            gf_group.set(
                "{http://www.tableausoftware.com/xml/user}ui-marker", "group-member"
            )
            gf_group.set(
                "{http://www.tableausoftware.com/xml/user}ui-group-name", group_label
            )

            for member_val in members:
                gf_member = etree.SubElement(gf_group, "groupfilter")
                gf_member.set("function", "member")
                gf_member.set("level", f"[{params.field_name}]")
                gf_member.set("member", f'"{member_val}"')

        summary = ", ".join(
            f"{label} ({len(members)})" for label, members in params.groups.items()
        )
        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"Successfully added group to datasource '{ds_caption}':\n\n"
            f"- **Name:** {params.group_name}\n"
            f"- **Field:** {params.field_name}\n"
            f"- **Groups:** {summary}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error adding group: {type(e).__name__}: {e}"


class AddBinInput(BaseModel):
    """Input for adding a bin field to a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    field_name: str = Field(
        ..., description="The numeric measure field to bin (e.g., 'Sales')"
    )
    bin_size: float = Field(
        ..., description="Size of each bin (e.g., 1000 for $0-$1K, $1K-$2K, etc.)", gt=0
    )
    bin_name: str | None = Field(
        default=None, description="Custom display name (defaults to 'FieldName (bin)')"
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
    name="tableau_add_bin",
    annotations=ToolAnnotations(
        title="Add a Bin Field",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
async def tableau_add_bin(params: AddBinInput) -> str:
    """Add a bin field to a datasource (groups numeric values into ranges).

    Example: Sales binned at 1000 creates ranges $0-$1K, $1K-$2K, etc.
    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, datasource_name, field_name, bin_size,
            and optional bin_name.

    Returns:
        str: Confirmation with bin details.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        display_name = params.bin_name or f"{params.field_name} (bin)"
        internal_name = f"[{display_name}]"

        # Check for duplicate
        for col in ds.findall("column"):
            if col.get("caption", "").lower() == display_name.lower():
                return f"Error: A bin named '{display_name}' already exists in '{ds_caption}'."

        # Bins in Tableau are <column> elements with a <calculation class="bin"> child.
        # Real Tableau XML structure:
        #   <column aggregation='None' caption='Sales (bin)' datatype='integer'
        #          name='[Sales (bin)]' role='dimension' type='ordinal'>
        #     <calculation class='bin' decimals='0' formula='[Sales]' peg='0' size='500' />
        #   </column>
        col_elem = _insert_in_ds_order(ds, "column")
        col_elem.set("aggregation", "None")
        col_elem.set("caption", display_name)
        col_elem.set("datatype", "integer")
        col_elem.set("name", internal_name)
        col_elem.set("role", "dimension")
        col_elem.set("type", "ordinal")

        calc_elem = etree.SubElement(col_elem, "calculation")
        calc_elem.set("class", "bin")
        calc_elem.set("decimals", "0")
        calc_elem.set("formula", f"[{params.field_name}]")
        calc_elem.set("peg", "0")
        calc_elem.set(
            "size",
            str(int(params.bin_size))
            if params.bin_size == int(params.bin_size)
            else str(params.bin_size),
        )

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"Successfully added bin to datasource '{ds_caption}':\n\n"
            f"- **Name:** {display_name}\n"
            f"- **Field:** {params.field_name}\n"
            f"- **Bin Size:** {params.bin_size}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error adding bin: {type(e).__name__}: {e}"
