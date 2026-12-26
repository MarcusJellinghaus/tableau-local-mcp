"""MCP tools that list, add, remove and modify workbook parameters."""

import re
from copy import deepcopy

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.models_common import ReadWorkbookInput, WorkbookPath
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.xml_helpers import _dependency_copies
from tableau_local_mcp.xml_order import _insert_in_ds_order

# domain_type input -> param-domain-type in the XML; the schema calls "all" "any"
_DOMAIN = {"range": "range", "list": "list", "all": "any"}


@mcp.tool(
    name="tableau_list_parameters",
    annotations=ToolAnnotations(
        title="List Workbook Parameters",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_list_parameters(params: ReadWorkbookInput) -> str:
    """List all parameters defined in a Tableau workbook with their values and types.

    Args:
        params (ReadWorkbookInput): Contains filepath to the workbook.

    Returns:
        str: Markdown-formatted list of parameters.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()
        params_ds = root.find(".//datasource[@name='Parameters']")
        if params_ds is None:
            return "No parameters found in this workbook."

        columns = params_ds.findall(".//column")
        if not columns:
            return "Parameters datasource exists but contains no parameters."

        lines = ["# Workbook Parameters\n"]
        for col in columns:
            name = col.get("caption", col.get("name", "?"))
            dtype = col.get("datatype", "?")
            value = col.get("value", "N/A")
            param_domain = col.get("param-domain-type", "")
            lines.append(f"### {name}")
            lines.append(f"- **Type:** {dtype}")
            if value != "N/A":
                lines.append(f"- **Current Value:** {value}")
            if param_domain:
                lines.append(f"- **Domain:** {param_domain}")

            # Check for range constraints
            range_elem = col.find("range")
            if range_elem is not None:
                rmin = range_elem.get("min", "")
                rmax = range_elem.get("max", "")
                granularity = range_elem.get("granularity", "")
                if rmin or rmax:
                    lines.append(f"- **Range:** {rmin} to {rmax}")
                if granularity:
                    lines.append(f"- **Step Size:** {granularity}")

            # Check for list members
            members = col.findall(".//member")
            if members:
                vals = [m.get("value", "?") for m in members[:10]]
                lines.append(f"- **Allowed Values:** {', '.join(vals)}")
                if len(members) > 10:
                    lines.append(f"  _(and {len(members) - 10} more)_")

            lines.append("")

        return "\n".join(lines)

    except Exception as e:
        return f"Error listing parameters: {type(e).__name__}: {e}"


def _next_parameter_name(params_ds: etree._Element) -> str:
    """Find the next available [Parameter N] internal name.

    Returns:
        The internal name, e.g. "[Parameter 3]".
    """
    existing = set()
    for col in params_ds.findall("column"):
        name = col.get("name", "")
        m = re.match(r"\[Parameter (\d+)\]", name)
        if m:
            existing.add(int(m.group(1)))
    n = 1
    while n in existing:
        n += 1
    return f"[Parameter {n}]"


def _format_param_value(value: str, datatype: str) -> str:
    """Format a parameter value for Tableau XML (strings get quotes).

    Returns:
        The value, double-quoted for string parameters.
    """
    if datatype == "string" and not value.startswith('"'):
        value = f'"{value}"'
    return value


class AddParameterInput(BaseModel):
    """Input for adding a parameter to a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    param_name: str = Field(
        ...,
        description="Display name for the parameter (e.g., 'Discount Threshold')",
        min_length=1,
        max_length=200,
    )
    datatype: str = Field(
        default="real", description="Data type: 'string', 'integer', 'real', 'date'"
    )
    current_value: str = Field(
        ...,
        description="Default/current value for the parameter (e.g., '0.2', '100', '\"West\"' for strings)",
    )
    domain_type: str = Field(
        default="range",
        description="'range' for min/max slider, 'list' for dropdown, 'all' for any value",
    )
    min_value: str | None = Field(
        default=None, description="Minimum value (for range domain)"
    )
    max_value: str | None = Field(
        default=None, description="Maximum value (for range domain)"
    )
    step_size: str | None = Field(
        default=None,
        description="Step/granularity (for range domain, e.g., '0.05', '1')",
    )
    allowed_values: list[str] | None = Field(
        default=None,
        description="List of allowed values (for list domain, e.g., ['East', 'West', 'Central'])",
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
        """Check that the datatype is one Tableau parameters support.

        Returns:
            The unchanged datatype.

        Raises:
            ValueError: If the datatype is not supported.
        """
        allowed = {"string", "integer", "real", "date"}
        if v not in allowed:
            raise ValueError(f"datatype must be one of: {', '.join(sorted(allowed))}")
        return v

    @field_validator("domain_type")
    @classmethod
    def validate_domain_type(cls, v: str) -> str:
        """Check that the domain type is range, list or all.

        Returns:
            The unchanged domain type.

        Raises:
            ValueError: If the domain type is not supported.
        """
        allowed = {"range", "list", "all"}
        if v not in allowed:
            raise ValueError(
                f"domain_type must be one of: {', '.join(sorted(allowed))}"
            )
        return v


@mcp.tool(
    name="tableau_add_parameter",
    annotations=ToolAnnotations(
        title="Add a Parameter",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
async def tableau_add_parameter(params: AddParameterInput) -> str:
    """Add a new parameter to a Tableau workbook.

    Creates a parameter with the specified type, default value, and constraints.
    Supports range parameters (with min/max/step), list parameters (dropdown),
    and all-value parameters. Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, param_name, datatype, current_value,
            domain_type, and optional range/list constraints.

    Returns:
        str: Confirmation message with parameter details.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        # Find or create the Parameters datasource
        params_ds = root.find(".//datasource[@name='Parameters']")
        if params_ds is None:
            datasources = root.find("datasources")
            if datasources is None:
                datasources = etree.SubElement(root, "datasources")
            params_ds = etree.SubElement(datasources, "datasource")
            params_ds.set("name", "Parameters")
            params_ds.set("hasconnection", "false")
            params_ds.set("inline", "true")

        # Check for duplicate
        for col in params_ds.findall("column"):
            existing = col.get("caption", col.get("name", ""))
            if existing.lower() == params.param_name.lower():
                return f"Error: Parameter '{params.param_name}' already exists."

        internal_name = _next_parameter_name(params_ds)
        value = _format_param_value(params.current_value, params.datatype)

        col_elem = _insert_in_ds_order(params_ds, "column")
        col_elem.set("caption", params.param_name)
        col_elem.set("datatype", params.datatype)
        col_elem.set("name", internal_name)
        col_elem.set("param-domain-type", _DOMAIN[params.domain_type])
        col_elem.set("value", value)

        if params.datatype in ("integer", "real"):
            col_elem.set("role", "measure")
            col_elem.set("type", "quantitative")
        else:
            col_elem.set("role", "dimension")
            col_elem.set("type", "nominal")

        calc_elem = etree.SubElement(col_elem, "calculation")
        calc_elem.set("class", "tableau")
        calc_elem.set("formula", value)

        if params.domain_type == "range" and (params.min_value or params.max_value):
            range_elem = etree.SubElement(col_elem, "range")
            if params.min_value:
                range_elem.set("min", params.min_value)
            if params.max_value:
                range_elem.set("max", params.max_value)
            if params.step_size:
                range_elem.set("granularity", params.step_size)

        if params.domain_type == "list" and params.allowed_values:
            members_elem = etree.SubElement(col_elem, "members")
            for val in params.allowed_values:
                member = etree.SubElement(members_elem, "member")
                member.set("value", _format_param_value(val, params.datatype))

        result = (
            f"Successfully added parameter:\n\n"
            f"- **Name:** {params.param_name}\n"
            f"- **Internal:** `{internal_name}`\n"
            f"- **Type:** {params.datatype}\n"
            f"- **Default Value:** {params.current_value}\n"
            f"- **Domain:** {params.domain_type}\n"
        )
        if params.domain_type == "range" and params.min_value:
            result += f"- **Range:** {params.min_value} to {params.max_value}"
            if params.step_size:
                result += f" (step: {params.step_size})"
            result += "\n"
        if params.domain_type == "list" and params.allowed_values:
            result += f"- **Allowed Values:** {', '.join(params.allowed_values)}\n"
        result += (
            "\n**Important:** Call `tableau_save_workbook` to persist this change."
        )
        _store_workbook(params.filepath, tree)
        return result

    except Exception as e:
        return f"Error adding parameter: {type(e).__name__}: {e}"


class RemoveParameterInput(BaseModel):
    """Input for removing a parameter from a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    param_name: str = Field(
        ..., description="Name of the parameter to remove", min_length=1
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
    name="tableau_remove_parameter",
    annotations=ToolAnnotations(
        title="Remove a Parameter",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_remove_parameter(params: RemoveParameterInput) -> str:
    """Remove a parameter from a Tableau workbook.

    Args:
        params: Contains filepath and param_name.

    Returns:
        str: Confirmation or error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()
        params_ds = root.find(".//datasource[@name='Parameters']")
        if params_ds is None:
            return "No parameters found in this workbook."

        for col in params_ds.findall("column"):
            caption = col.get("caption", col.get("name", ""))
            if caption.lower() == params.param_name.lower():
                params_ds.remove(col)
                _store_workbook(params.filepath, tree)
                return (
                    f"Successfully removed parameter '{caption}'.\n\n"
                    f"**Important:** Call `tableau_save_workbook` to persist this change."
                )

        available = [
            col.get("caption", col.get("name", "?"))
            for col in params_ds.findall("column")
        ]
        return f"Parameter '{params.param_name}' not found. Available: {', '.join(available)}"

    except Exception as e:
        return f"Error removing parameter: {type(e).__name__}: {e}"


class ModifyParameterInput(BaseModel):
    """Input for modifying an existing parameter."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    param_name: str = Field(
        ..., description="Name of the parameter to modify", min_length=1
    )
    new_value: str | None = Field(default=None, description="New current/default value")
    new_min: str | None = Field(
        default=None,
        description="New minimum value; makes the parameter a range parameter",
    )
    new_max: str | None = Field(
        default=None,
        description="New maximum value; makes the parameter a range parameter",
    )
    new_step: str | None = Field(
        default=None,
        description="New step size; makes the parameter a range parameter",
    )
    new_allowed_values: list[str] | None = Field(
        default=None,
        description=(
            "New list of allowed values; makes the parameter a list parameter."
            " Not together with new_min, new_max or new_step"
        ),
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


def _update_copies(root: etree._Element, param_col: etree._Element) -> None:
    """Write the parameter's value, formula, domain type and range or list into its copies.

    A copy gets a setting only if it already holds it: ``value`` if it has a value,
    the formula if it has a <calculation>, the domain if it has ``param-domain-type``,
    <range> or <members>. Its old <range> or <members> is replaced by a deep copy of the
    parameter's, as the last child; everything else in the copy stays.
    """
    calc = param_col.find("calculation")
    own = param_col.findall("range") + param_col.findall("members")
    domain = param_col.get("param-domain-type")
    for col in _dependency_copies(root, "Parameters", param_col.get("name", "")):
        if col.get("value") is not None:
            col.set("value", param_col.get("value", ""))
        col_calc = col.find("calculation")
        if col_calc is not None and calc is not None:
            col_calc.set("formula", calc.get("formula", ""))
        old = col.findall("range") + col.findall("members")
        if col.get("param-domain-type") is not None or old:
            for elem in old:
                col.remove(elem)
            if domain is None:
                col.attrib.pop("param-domain-type", "")
            else:
                col.set("param-domain-type", domain)
            for elem in own:
                col.append(deepcopy(elem))


@mcp.tool(
    name="tableau_modify_parameter",
    annotations=ToolAnnotations(
        title="Modify a Parameter",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_modify_parameter(params: ModifyParameterInput) -> str:
    """Modify an existing parameter's value, range, or allowed values.

    Only the attributes you provide will be changed; others remain untouched.
    New range bounds turn a list parameter into a range parameter, new allowed
    values turn a range parameter into a list parameter; one call can't do both.
    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, param_name, and optional new values.

    Returns:
        str: Summary of changes made.
    """
    new_range = (
        params.new_min is not None
        or params.new_max is not None
        or params.new_step is not None
    )
    if new_range and params.new_allowed_values is not None:
        return "Error: Give either list values or range bounds, not both."
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()
        params_ds = root.find(".//datasource[@name='Parameters']")
        if params_ds is None:
            return "No parameters found in this workbook."

        target_col = None
        for col in params_ds.findall("column"):
            caption = col.get("caption", col.get("name", ""))
            if caption.lower() == params.param_name.lower():
                target_col = col
                break

        if target_col is None:
            available = [
                col.get("caption", col.get("name", "?"))
                for col in params_ds.findall("column")
            ]
            return f"Parameter '{params.param_name}' not found. Available: {', '.join(available)}"

        changes = []
        datatype = target_col.get("datatype", "string")

        if params.new_value is not None:
            formatted = _format_param_value(params.new_value, datatype)
            target_col.set("value", formatted)
            calc = target_col.find("calculation")
            if calc is not None:
                calc.set("formula", formatted)
            changes.append(f"Value → {params.new_value}")

        # <members> and <range> exclude each other; both are the column's last child
        if new_range:
            old_members = target_col.find("members")
            if old_members is not None:
                target_col.remove(old_members)
            range_elem = target_col.find("range")
            if range_elem is None:
                range_elem = etree.SubElement(target_col, "range")
            target_col.set("param-domain-type", "range")
            if params.new_min is not None:
                range_elem.set("min", params.new_min)
                changes.append(f"Min → {params.new_min}")
            if params.new_max is not None:
                range_elem.set("max", params.new_max)
                changes.append(f"Max → {params.new_max}")
            if params.new_step is not None:
                range_elem.set("granularity", params.new_step)
                changes.append(f"Step → {params.new_step}")

        if params.new_allowed_values is not None:
            for old in (target_col.find("members"), target_col.find("range")):
                if old is not None:
                    target_col.remove(old)
            target_col.set("param-domain-type", "list")
            members_elem = etree.SubElement(target_col, "members")
            for val in params.new_allowed_values:
                member = etree.SubElement(members_elem, "member")
                member.set("value", _format_param_value(val, datatype))
            changes.append(f"Allowed values → {', '.join(params.new_allowed_values)}")

        if not changes:
            return "No changes specified. Provide at least one of: new_value, new_min, new_max, new_step, new_allowed_values."

        _update_copies(root, target_col)
        _store_workbook(params.filepath, tree)
        return (
            f"Modified parameter '{params.param_name}':\n\n"
            + "\n".join(f"- {c}" for c in changes)
            + "\n\n**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error modifying parameter: {type(e).__name__}: {e}"
