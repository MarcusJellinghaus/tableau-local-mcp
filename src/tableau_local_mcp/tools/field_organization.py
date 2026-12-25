"""MCP tools that add value aliases, field folders and table calculations."""

import os
from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit
from tableau_local_mcp.xml_helpers import (
    _find_column_in_ds,
    _find_datasource,
    _insert_after_last,
    _insert_in_ds_order,
)

# Children of a <column> that come before its <aliases>
_ALIASES_PRECEDING = ("server-captions", "calculation", "utility-members")


class AddAliasInput(BaseModel):
    """Input for adding aliases (renaming field values) to a field."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    field_name: str = Field(
        ..., description="The dimension field to add aliases to (e.g., 'Ship Mode')"
    )
    aliases: dict[Any, Any] = Field(
        ...,
        description="Mapping of original value to alias. Example: {'Standard Class': 'Standard', 'First Class': 'Express'}",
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
    name="tableau_add_alias",
    annotations=ToolAnnotations(
        title="Add Aliases to a Field",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_add_alias(params: AddAliasInput) -> str:
    """Add aliases (renamed display values) to a dimension field.

    Example: Rename 'Standard Class' to 'Standard', 'First Class' to 'Express'.
    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, datasource_name, field_name, and aliases dict.

    Returns:
        str: Confirmation with alias details.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        target_col = _find_column_in_ds(ds, params.field_name, ignore_case=True)
        if target_col is None:
            return (
                f"Error: Field '{params.field_name}' not found in datasource "
                f"'{ds_caption}'."
            )

        old_aliases = target_col.find("aliases")
        if old_aliases is not None:
            target_col.remove(old_aliases)

        # The schema allows no 'enabled' attribute on a column's <aliases>
        aliases_elem = etree.Element("aliases")
        for original, alias in params.aliases.items():
            alias_elem = etree.SubElement(aliases_elem, "alias")
            alias_elem.set("key", f'"{original}"')
            alias_elem.set("value", alias)
        _insert_after_last(target_col, aliases_elem, _ALIASES_PRECEDING)

        summary = ", ".join(f"'{k}' → '{v}'" for k, v in params.aliases.items())
        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"Successfully added aliases to field in datasource '{ds_caption}':\n\n"
            f"- **Field:** {params.field_name}\n"
            f"- **Aliases:** {summary}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error adding aliases: {type(e).__name__}: {e}"


class OrganizeFoldersInput(BaseModel):
    """Input for creating/managing field folders in a datasource."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    folder_name: str = Field(
        ..., description="Name of the folder to create or update", min_length=1
    )
    role: str = Field(
        default="dimensions",
        description="No effect: folders hold dimensions and measures.",
    )
    field_names: list[str] = Field(
        ..., description="List of field names to include in this folder"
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

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        """Check that the role is 'dimensions' or 'measures'.

        Returns:
            The unchanged role.

        Raises:
            ValueError: If the role is anything else.
        """
        if v not in ("dimensions", "measures"):
            raise ValueError("role must be 'dimensions' or 'measures'")
        return v


@mcp.tool(
    name="tableau_organize_folders",
    annotations=ToolAnnotations(
        title="Organize Fields into Folders",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_organize_folders(params: OrganizeFoldersInput) -> str:
    """Create or update a folder in a datasource to organize fields.

    Fields placed in folders appear grouped in the data pane for cleaner navigation.
    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, datasource_name, folder_name, role, field_names.

    Returns:
        str: Confirmation with folder details.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        # Resolve every field before anything is created
        cols = [
            _find_column_in_ds(ds, field, ignore_case=True)
            for field in params.field_names
        ]
        missing = [
            f for f, c in zip(params.field_names, cols, strict=True) if c is None
        ]
        if missing:
            return (
                f"Error: Field(s) not found in datasource '{ds_caption}': "
                f"{', '.join(missing)}"
            )

        # Folders must live inside <folders-common>, not directly in datasource
        folders_common = ds.find("folders-common")
        if folders_common is None:
            folders_common = _insert_in_ds_order(ds, "folders-common")

        target_folder = None
        for folder in folders_common.findall("folder"):
            if folder.get("name", "").lower() == params.folder_name.lower():
                target_folder = folder
                break

        if target_folder is None:
            target_folder = etree.SubElement(folders_common, "folder")
            target_folder.set("name", params.folder_name)
            # Note: Tableau's <folder> inside <folders-common> does NOT use a 'role' attribute
        else:
            for item in target_folder.findall("folder-item"):
                target_folder.remove(item)

        for col in (c for c in cols if c is not None):
            item = etree.SubElement(target_folder, "folder-item")
            # The column's internal name, already bracketed
            item.set("name", col.get("name", ""))
            item.set("type", "field")

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"Successfully organized folder in datasource '{ds_caption}':\n\n"
            f"- **Folder:** {params.folder_name}\n"
            f"- **Fields ({len(params.field_names)}):** {', '.join(params.field_names)}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error organizing folders: {type(e).__name__}: {e}"


class AddTableCalculationInput(BaseModel):
    """Input for adding a table calculation field to a datasource."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    field_name: str = Field(
        ...,
        description="Name for the table calculation field (e.g., 'Running Total Sales')",
    )
    formula: str = Field(
        ...,
        description="Tableau formula: e.g., 'RUNNING_SUM(SUM([Sales]))', 'WINDOW_AVG(SUM([Profit]))', 'TOTAL(SUM([Sales]))'",
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource (auto if only one)"
    )
    addressing: str | None = Field(
        default=None,
        description="Table calc addressing: comma-separated field names for 'compute using' (e.g., 'Category,Region')",
    )


@mcp.tool(
    name="tableau_add_table_calculation",
    description=(
        "Add a table calculation field (running totals, window averages, "
        "percent of total, rank, moving average, etc.). "
        "Common functions: RUNNING_SUM, RUNNING_AVG, WINDOW_SUM, WINDOW_AVG, "
        "TOTAL, RANK, INDEX, FIRST, LAST, LOOKUP, SIZE, PREVIOUS_VALUE."
    ),
)
async def tableau_add_table_calculation(params: AddTableCalculationInput) -> str:
    """Add a table calculation field to a datasource.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        target_ds, ds_caption = _find_datasource(tree, params.datasource_name)

        # Check for duplicate
        for existing in target_ds.findall("column"):
            if existing.get("caption") == params.field_name:
                return f"Error: Field '{params.field_name}' already exists."

        # Resolve the addressing fields before the column is inserted
        addr_fields = (
            [f.strip() for f in params.addressing.split(",") if f.strip()]
            if params.addressing
            else []
        )
        addr_cols = [
            _find_column_in_ds(target_ds, f, ignore_case=True) for f in addr_fields
        ]
        missing = [f for f, c in zip(addr_fields, addr_cols, strict=True) if c is None]
        if missing:
            return (
                f"Error: Field(s) not found in datasource '{ds_caption}': "
                f"{', '.join(missing)}"
            )
        ds_name = target_ds.get("name", "")
        addr_refs = [
            f"[{ds_name}].[{c.get('name', '').strip('[]')}]"
            for c in addr_cols
            if c is not None
        ]

        # Create the table calculation column
        safe_name = "Calculation_TC_" + params.field_name.replace(" ", "_").replace(
            "/", "_"
        )
        col = _insert_in_ds_order(target_ds, "column")
        col.set("caption", params.field_name)
        col.set("datatype", "real")
        col.set("name", f"[{safe_name}]")
        col.set("role", "measure")
        col.set("type", "quantitative")

        calc = etree.SubElement(col, "calculation")
        calc.set("class", "tableau")
        calc.set("formula", params.formula)

        # Table calc addressing: one field as ordering-field, several as <order>
        if addr_refs:
            table_calc = etree.SubElement(calc, "table-calc")
            table_calc.set("ordering-type", "Field")
            if len(addr_refs) == 1:
                table_calc.set("ordering-field", addr_refs[0])
            else:
                for ref in addr_refs:
                    etree.SubElement(table_calc, "order").set("field", ref)

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Created table calculation **{params.field_name}**\n\n"
            f"**Formula:** `{params.formula}`\n"
            + (f"**Addressing:** {params.addressing}\n" if params.addressing else "")
            + "\n**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
