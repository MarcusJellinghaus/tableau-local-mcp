"""MCP tools that list, add, remove and modify workbook parameters."""

import re
from copy import deepcopy
from urllib.parse import unquote

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.field_removal import _remove_unused
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.reply_stop import _fit, _matches, _wrap
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.xml_helpers import _dependency_copies
from tableau_local_mcp.xml_order import _insert_in_ds_order

# domain_type input -> param-domain-type in the XML; the schema calls "all" "any"
_DOMAIN = {"range": "range", "list": "list", "all": "any"}

# A normal reply of the list tool, a failure of the remove and modify tools.
_NO_PARAMETERS = "No parameters found in this workbook."


class ListParametersInput(BaseModel):
    """Input for listing a workbook's parameters."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    name: str | None = Field(
        default=None,
        description="Show details of the items whose caption or internal name contains this text",
    )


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
async def tableau_list_parameters(params: ListParametersInput) -> str:
    """List a workbook's parameters, one line each.

    Shown by the caption the other parameter tools take. With name, matches show
    every value.

    Args:
        params: Contains filepath and optional name.

    Returns:
        str: One line per parameter, or the details of the matching parameters.
    """
    tree = _parse_workbook(params.filepath)
    params_ds = tree.getroot().find(".//datasource[@name='Parameters']")
    if params_ds is None:
        return _NO_PARAMETERS
    cols = params_ds.findall("column")
    if not cols:
        return "Parameters datasource exists but contains no parameters."

    if params.name:
        needle = params.name
        hits = [
            c for c in cols if _matches(needle, c.get("caption", ""), c.get("name", ""))
        ]
        if not hits:
            return f"No parameter matches '{needle}'."
        return _fit(
            [_parameter_details(c) for c in hits],
            head=f"{len(hits)} of {len(cols)} parameters match '{needle}'",
            hint="name",
        )
    return _fit(
        [_parameter_line(c) for c in cols],
        head=f"{len(cols)} parameters",
        hint="name",
    )


def _range_text(col: etree._Element) -> str:
    """Write the parameter's range bounds.

    Returns:
        ``range <min> to <max>``, or "" when the column has no bounds.
    """
    range_elem = col.find("range")
    if range_elem is None or not (range_elem.get("min") or range_elem.get("max")):
        return ""
    return f"range {range_elem.get('min', '')} to {range_elem.get('max', '')}"


def _step(col: etree._Element) -> str:
    """Read the parameter's step size.

    Returns:
        The range's granularity, or "" when it has none.
    """
    range_elem = col.find("range")
    return range_elem.get("granularity", "") if range_elem is not None else ""


def _list_values(col: etree._Element) -> list[str]:
    """Read the parameter's list values, as written in the workbook.

    Returns:
        The member values, in order.
    """
    return [m.get("value", "?") for m in col.iterfind("members/member")]


def _parameter_line(col: etree._Element) -> str:
    """Write the parameter's caption, type, value and domain in one line.

    Returns:
        ``<caption>: <type>, <value>`` followed by ``range <min> to <max> step <step>``
        or ``list of N values`` when the parameter has one.
    """
    parts = [col.get("datatype", "?")]
    if col.get("value") is not None:
        parts.append(col.get("value", ""))
    bounds = _range_text(col)
    if bounds:
        step = _step(col)
        parts.append(f"{bounds} step {step}" if step else bounds)
    values = _list_values(col)
    if values:
        parts.append(f"list of {len(values)} value{'' if len(values) == 1 else 's'}")
    caption = col.get("caption") or col.get("name", "?")
    return f"{caption}: {', '.join(parts)}"


def _parameter_details(col: etree._Element) -> str:
    """Write the parameter's internal name, type, value, domain and every list value.

    Returns:
        The lines of the parameter, joined by newlines.
    """
    caption = col.get("caption") or col.get("name", "?")
    parts = [f"internal {col.get('name', '?')}", col.get("datatype", "?")]
    if col.get("value") is not None:
        parts.append(f"current {col.get('value')}")
    if col.get("param-domain-type"):
        parts.append(f"domain {col.get('param-domain-type')}")
    bounds = _range_text(col)
    if bounds:
        parts.append(bounds)
    if _step(col):
        parts.append(f"step {_step(col)}")
    lines = [f"{caption}: {', '.join(parts)}"]
    values = _list_values(col)
    if values:
        lines += _wrap("values", values)
    return "\n".join(lines)


def _next_parameter_name(root: etree._Element) -> str:
    """Return the lowest [Parameter N] that occurs nowhere in the workbook.

    The search covers every attribute and text, percent-decoded and ignoring case, so
    a new parameter never takes over a formula, link or copy that still names a
    removed one. The existing parameters' own names are part of the text.

    Returns:
        The internal name, e.g. "[Parameter 3]".
    """
    text = unquote(etree.tostring(root, encoding="unicode"))
    used = {int(n) for n in re.findall(r"\[parameter (\d+)\]", text, re.IGNORECASE)}
    n = 1
    while n in used:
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
    and all-value parameters.

    Args:
        params: Contains filepath, param_name, datatype, current_value,
            domain_type, and optional range/list constraints.

    Returns:
        str: One line with the parameter's name and internal name.

    Raises:
        ToolFailure: If a parameter of that name exists; the message says why.
    """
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

    for col in params_ds.findall("column"):
        existing = col.get("caption", col.get("name", ""))
        if existing.lower() == params.param_name.lower():
            raise ToolFailure(f"Parameter '{params.param_name}' already exists.")

    internal_name = _next_parameter_name(root)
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

    _store_workbook(params.filepath, tree)
    return _reply(f"Added parameter '{params.param_name}' ({internal_name}).")


def _parameter_column(
    root: etree._Element, param_name: str
) -> tuple[etree._Element, etree._Element]:
    """Find a parameter by caption or name, ignoring case.

    Returns:
        The Parameters datasource and the parameter's column.

    Raises:
        ToolFailure: If the workbook has no parameters or none of that name; the
            message lists the parameters there are.
    """
    params_ds = root.find(".//datasource[@name='Parameters']")
    if params_ds is None:
        raise ToolFailure(_NO_PARAMETERS)
    for col in params_ds.findall("column"):
        if col.get("caption", col.get("name", "")).lower() == param_name.lower():
            return params_ds, col
    available = [
        col.get("caption", col.get("name", "?")) for col in params_ds.findall("column")
    ]
    raise ToolFailure(
        f"Parameter '{param_name}' not found. Available: {', '.join(available)}"
    )


class RemoveParameterInput(BaseModel):
    """Input for removing a parameter from a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    param_name: str = Field(
        ..., description="Name of the parameter to remove", min_length=1
    )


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

    A parameter still in use is not removed; the error says where it is used.

    Args:
        params: Contains filepath and param_name.

    Returns:
        str: One line naming the removed parameter.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    params_ds, col = _parameter_column(root, params.param_name)
    caption = col.get("caption", col.get("name", ""))
    note = _remove_unused(root, params_ds, col)
    _store_workbook(params.filepath, tree)
    return _reply(f"Removed parameter '{caption}'.", note)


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

    Args:
        params: Contains filepath, param_name, and optional new values.

    Returns:
        str: One line naming the modified parameter.

    Raises:
        ToolFailure: If the inputs don't fit, nothing is to change or the parameter
            is not found; the message says why.
    """
    new_range = (
        params.new_min is not None
        or params.new_max is not None
        or params.new_step is not None
    )
    if new_range and params.new_allowed_values is not None:
        raise ToolFailure("Give either list values or range bounds, not both.")
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    _, target_col = _parameter_column(root, params.param_name)
    if params.new_value is None and not new_range and params.new_allowed_values is None:
        raise ToolFailure(
            "No changes specified. Provide at least one of: new_value, new_min, "
            "new_max, new_step, new_allowed_values."
        )

    datatype = target_col.get("datatype", "string")

    if params.new_value is not None:
        formatted = _format_param_value(params.new_value, datatype)
        target_col.set("value", formatted)
        calc = target_col.find("calculation")
        if calc is not None:
            calc.set("formula", formatted)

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
        if params.new_max is not None:
            range_elem.set("max", params.new_max)
        if params.new_step is not None:
            range_elem.set("granularity", params.new_step)

    if params.new_allowed_values is not None:
        for old in (target_col.find("members"), target_col.find("range")):
            if old is not None:
                target_col.remove(old)
        target_col.set("param-domain-type", "list")
        members_elem = etree.SubElement(target_col, "members")
        for val in params.new_allowed_values:
            member = etree.SubElement(members_elem, "member")
            member.set("value", _format_param_value(val, datatype))

    _update_copies(root, target_col)
    _store_workbook(params.filepath, tree)
    caption = target_col.get("caption", target_col.get("name", ""))
    return _reply(f"Modified parameter '{caption}'.")
