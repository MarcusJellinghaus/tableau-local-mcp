"""MCP tools that list, add and remove calculated fields in a datasource."""

import re

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.models_common import DatasourceSelector, WorkbookPath
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.xml_helpers import (
    _find_datasource,
    _own_columns,
)
from tableau_local_mcp.xml_order import _insert_in_ds_order


def _sanitize_field_name(name: str) -> str:
    """Convert a display name to a Tableau internal column name.

    Returns:
        The internal column name, like [Calculation_XXX].
    """
    safe = re.sub(r"[^a-zA-Z0-9_]", "_", name)
    return f"[Calculation_{safe}]"


def _field_label(col: etree._Element) -> str:
    """Return the column's caption, or its name without brackets when it has no caption."""
    caption = col.get("caption")
    if caption is not None:
        return caption
    name = col.get("name", "")
    if name.startswith("[") and name.endswith("]"):
        return name[1:-1]
    return name


@mcp.tool(
    name="tableau_list_calculated_fields",
    annotations=ToolAnnotations(
        title="List Calculated Fields with Formulas",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_list_calculated_fields(params: DatasourceSelector) -> str:
    """List all calculated fields and their formulas in a datasource.

    Args:
        params (DatasourceSelector): Contains filepath and optional datasource_name.

    Returns:
        str: Markdown list of calculated fields with their Tableau formulas.
    """
    try:
        tree = _parse_workbook(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        calcs = []
        for col in ds.findall("column"):
            calc_elem = col.find("calculation")
            calc_attr = col.get("calculation")
            if calc_elem is not None or calc_attr:
                name = col.get("caption", col.get("name", "?"))
                formula = ""
                if calc_elem is not None:
                    formula = calc_elem.get("formula", calc_elem.text or "")
                elif calc_attr:
                    formula = calc_attr
                dtype = col.get("datatype", "?")
                calcs.append((name, dtype, formula.strip()))

        if not calcs:
            return f"No calculated fields found in datasource '{ds_caption}'."

        lines = [f"# Calculated Fields in '{ds_caption}'\n"]
        for name, dtype, formula in calcs:
            lines.append(f"### {name}")
            lines.append(f"- **Type:** {dtype}")
            lines.append(f"- **Formula:** `{formula}`\n")

        lines.append(f"**Total calculated fields:** {len(calcs)}")
        return "\n".join(lines)

    except Exception as e:
        return f"Error listing calculated fields: {type(e).__name__}: {e}"


class AddCalculatedFieldInput(BaseModel):
    """Input for adding a calculated field."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None,
        description="Datasource name. If omitted and only one datasource exists, it is used automatically.",
    )
    field_name: str = Field(
        ...,
        description="Display name for the new calculated field (e.g., 'Profit Margin')",
        min_length=1,
        max_length=200,
    )
    formula: str = Field(
        ...,
        description="Tableau calculation formula (e.g., '[Profit] / [Sales]')",
        min_length=1,
    )
    datatype: str = Field(
        default="real",
        description="Data type: 'string', 'integer', 'real', 'boolean', 'date', 'datetime'",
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

    @field_validator("datatype")
    @classmethod
    def validate_datatype(cls, v: str) -> str:
        """Check that the datatype is one Tableau supports for calculated fields.

        Returns:
            The unchanged datatype.

        Raises:
            ValueError: If the datatype is not allowed.
        """
        allowed = {"string", "integer", "real", "boolean", "date", "datetime"}
        if v not in allowed:
            raise ValueError(f"datatype must be one of: {', '.join(sorted(allowed))}")
        return v


@mcp.tool(
    name="tableau_add_calculated_field",
    annotations=ToolAnnotations(
        title="Add a Calculated Field",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
async def tableau_add_calculated_field(params: AddCalculatedFieldInput) -> str:
    """Add a new calculated field to a datasource in a Tableau workbook.

    The field is injected into the TWB XML as a <column> element with a nested
    <calculation> element. You must call tableau_save_workbook afterwards to
    persist the change to disk.

    Args:
        params (AddCalculatedFieldInput): Contains filepath, datasource_name,
            field_name, formula, and datatype.

    Returns:
        str: Confirmation message with the field details, or error description.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        # Check for duplicate names
        for col in _own_columns(ds):
            if _field_label(col).lower() == params.field_name.lower():
                return (
                    f"Error: A field named '{params.field_name}' already exists in "
                    f"datasource '{ds_caption}'. Use a different name or remove the "
                    f"existing field first with tableau_remove_calculated_field."
                )

        # Build the internal name
        internal_name = _sanitize_field_name(params.field_name)

        # Create the <column> element
        col_elem = _insert_in_ds_order(ds, "column")
        col_elem.set("caption", params.field_name)
        col_elem.set("datatype", params.datatype)
        col_elem.set("name", internal_name)
        col_elem.set(
            "role", "measure" if params.datatype in ("integer", "real") else "dimension"
        )
        col_elem.set(
            "type",
            "quantitative" if params.datatype in ("integer", "real") else "nominal",
        )

        # Create the nested <calculation> element
        calc_elem = etree.SubElement(col_elem, "calculation")
        calc_elem.set("class", "tableau")
        calc_elem.set("formula", params.formula)

        # Update cache
        _store_workbook(params.filepath, tree)

        return (
            f"Successfully added calculated field to datasource '{ds_caption}':\n\n"
            f"- **Name:** {params.field_name}\n"
            f"- **Internal:** `{internal_name}`\n"
            f"- **Formula:** `{params.formula}`\n"
            f"- **Type:** {params.datatype}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change to disk."
        )

    except Exception as e:
        return f"Error adding calculated field: {type(e).__name__}: {e}"


class RemoveCalculatedFieldInput(BaseModel):
    """Input for removing a calculated field."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    field_name: str = Field(
        ..., description="Name of the calculated field to remove", min_length=1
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
    name="tableau_remove_calculated_field",
    annotations=ToolAnnotations(
        title="Remove a Calculated Field",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_remove_calculated_field(params: RemoveCalculatedFieldInput) -> str:
    """Remove a calculated field from a datasource.

    Only calculated fields (those with a <calculation> element) can be removed.
    Native database columns cannot be removed. Call tableau_save_workbook
    afterwards to persist.

    Args:
        params (RemoveCalculatedFieldInput): Contains filepath, datasource_name, field_name.

    Returns:
        str: Confirmation or error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        # Direct columns first, so an own field wins over a connection column of the
        # same name. Only a direct child with a calculation is removed.
        wanted = params.field_name.lower()
        for col in ds.findall("column") + _own_columns(ds):
            if _field_label(col).lower() != wanted:
                continue
            if col.getparent() is not ds or (
                col.find("calculation") is None and col.get("calculation") is None
            ):
                return f"Error: '{params.field_name}' is not a calculated field and cannot be removed."
            ds.remove(col)
            _store_workbook(params.filepath, tree)
            return (
                f"Removed calculated field '{params.field_name}' from '{ds_caption}'.\n\n"
                f"**Important:** Call `tableau_save_workbook` to persist this change."
            )

        return f"Error: Field '{params.field_name}' not found in datasource '{ds_caption}'."

    except Exception as e:
        return f"Error removing field: {type(e).__name__}: {e}"
