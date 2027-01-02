"""MCP tools that list, add, remove and modify workbook parameters."""

import re
from copy import deepcopy
from urllib.parse import unquote

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _board_zones_note, _remove_board_zones
from tableau_local_mcp.describe.data_sources import ParameterInfo, _read_parameters
from tableau_local_mcp.field_removal import _remove_unused
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _also, _reply
from tableau_local_mcp.reply_stop import _fit, _matches, _wrap
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.xml_helpers import (
    _NO_PARAMETERS,
    _dependency_copies,
    _parameter_column,
)
from tableau_local_mcp.xml_order import _insert_in_ds_order

# allowable_values input -> param-domain-type in the XML; the schema calls "all" "any"
_DOMAIN = {"range": "range", "list": "list", "all": "any"}


class ListParametersInput(ToolInput):
    """Input for listing a workbook's parameters."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    parameter_name: str | None = Field(
        default=None,
        description="Show details of the items whose caption or internal name contains this text",
    )


@mcp.tool(
    annotations=ToolAnnotations(
        title="List Workbook Parameters",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def list_parameters(params: ListParametersInput) -> str:
    """List a workbook's parameters, one line each.

    Shown by the caption the other parameter tools take. With parameter_name, matches show
    every value.

    Args:
        params: Contains file_path and optional parameter_name.

    Returns:
        str: One line per parameter, or the details of the matching parameters.
    """
    tree = _parse_workbook(params.file_path)
    parameters_ds = tree.getroot().find(".//datasource[@name='Parameters']")
    if parameters_ds is None:
        return _NO_PARAMETERS
    cols = parameters_ds.findall("column")
    if not cols:
        return "Parameters datasource exists but contains no parameters."

    infos = _read_parameters(parameters_ds)
    if params.parameter_name:
        needle = params.parameter_name
        hits = [
            info
            for c, info in zip(cols, infos, strict=True)
            if _matches(needle, c.get("caption", ""), c.get("name", ""))
        ]
        if not hits:
            return f"No parameter matches '{needle}'."
        return _fit(
            [_parameter_details(p) for p in hits],
            head=f"{len(hits)} of {len(cols)} parameters match '{needle}'",
            hint="parameter_name",
        )
    return _fit(
        [_parameter_line(p) for p in infos],
        head=f"{len(cols)} parameters",
        hint="parameter_name",
    )


def _range_text(parameter: ParameterInfo) -> str:
    """Write the parameter's range bounds.

    Returns:
        ``range <min> to <max>``, or "" when the parameter has no bounds.
    """
    if not (parameter.range_min or parameter.range_max):
        return ""
    return f"range {parameter.range_min} to {parameter.range_max}"


def _parameter_line(parameter: ParameterInfo) -> str:
    """Write the parameter's caption, type, value and domain in one line.

    Returns:
        ``<caption>: <type>, <value>`` followed by ``range <min> to <max> step <step>``
        or ``list of N values`` when the parameter has one.
    """
    parts = [parameter.datatype]
    if parameter.value is not None:
        parts.append(parameter.value)
    bounds = _range_text(parameter)
    if bounds:
        parts.append(f"{bounds} step {parameter.step}" if parameter.step else bounds)
    values = parameter.values
    if values:
        parts.append(f"list of {len(values)} value{'' if len(values) == 1 else 's'}")
    return f"{parameter.caption}: {', '.join(parts)}"


def _parameter_details(parameter: ParameterInfo) -> str:
    """Write the parameter's internal name, type, value, domain and every list value.

    Returns:
        The lines of the parameter, joined by newlines.
    """
    parts = [f"internal {parameter.internal}", parameter.datatype]
    if parameter.value is not None:
        parts.append(f"current {parameter.value}")
    if parameter.domain:
        parts.append(f"domain {parameter.domain}")
    bounds = _range_text(parameter)
    if bounds:
        parts.append(bounds)
    if parameter.step:
        parts.append(f"step {parameter.step}")
    lines = [f"{parameter.caption}: {', '.join(parts)}"]
    if parameter.values:
        lines += _wrap("values", parameter.values)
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


def _format_parameter_value(value: str, datatype: str) -> str:
    """Format a parameter value for Tableau XML (strings get quotes).

    Returns:
        The value, double-quoted for string parameters.
    """
    if datatype == "string" and not value.startswith('"'):
        value = f'"{value}"'
    return value


class AddParameterInput(ToolInput):
    """Input for adding a parameter to a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    parameter_name: str = Field(
        ...,
        description="Display name for the parameter (e.g., 'Discount Threshold')",
        min_length=1,
        max_length=200,
    )
    data_type: str = Field(
        default="real", description="Data type: 'string', 'integer', 'real', 'date'"
    )
    current_value: str = Field(
        ...,
        description="Default/current value for the parameter (e.g., '0.2', '100', '\"West\"' for strings)",
    )
    allowable_values: str = Field(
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
    values: list[str] | None = Field(
        default=None,
        description="List of allowed values (for list domain, e.g., ['East', 'West', 'Central'])",
    )

    @field_validator("data_type")
    @classmethod
    def validate_data_type(cls, v: str) -> str:
        """Check that the data type is one Tableau parameters support.

        Returns:
            The unchanged data type.

        Raises:
            ValueError: If the data type is not supported.
        """
        allowed = {"string", "integer", "real", "date"}
        if v not in allowed:
            raise ValueError(f"data_type must be one of: {', '.join(sorted(allowed))}")
        return v

    @field_validator("allowable_values")
    @classmethod
    def validate_allowable_values(cls, v: str) -> str:
        """Check that the word is range, list or all.

        Returns:
            The unchanged word.

        Raises:
            ValueError: If the word is not supported.
        """
        allowed = {"range", "list", "all"}
        if v not in allowed:
            raise ValueError(
                f"allowable_values must be one of: {', '.join(sorted(allowed))}"
            )
        return v


@mcp.tool(
    annotations=tool_labels(
        read_only=False, destructive=False, idempotent=True, title="Add a Parameter"
    ),
)
async def add_parameter(params: AddParameterInput) -> str:
    """Add a new parameter to a Tableau workbook.

    Creates a parameter with the specified type, default value, and constraints.
    Supports range parameters (with min/max/step), list parameters (dropdown),
    and all-value parameters.

    Args:
        params: Contains file_path, parameter_name, data_type, current_value,
            allowable_values, and optional range/list constraints.

    Returns:
        str: One line with the parameter's name and internal name.

    Raises:
        ToolFailure: If a parameter of that name exists; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()

    # Find or create the Parameters datasource
    parameters_ds = root.find(".//datasource[@name='Parameters']")
    if parameters_ds is None:
        datasources = root.find("datasources")
        if datasources is None:
            datasources = etree.SubElement(root, "datasources")
        parameters_ds = etree.SubElement(datasources, "datasource")
        parameters_ds.set("name", "Parameters")
        parameters_ds.set("hasconnection", "false")
        parameters_ds.set("inline", "true")

    for col in parameters_ds.findall("column"):
        existing = col.get("caption", col.get("name", ""))
        if existing.lower() == params.parameter_name.lower():
            raise ToolFailure(
                f"Parameter '{params.parameter_name}' already exists. "
                "To change it, use modify_parameter."
            )

    internal_name = _next_parameter_name(root)
    value = _format_parameter_value(params.current_value, params.data_type)

    col_elem = _insert_in_ds_order(parameters_ds, "column")
    col_elem.set("caption", params.parameter_name)
    col_elem.set("datatype", params.data_type)
    col_elem.set("name", internal_name)
    col_elem.set("param-domain-type", _DOMAIN[params.allowable_values])
    col_elem.set("value", value)

    if params.data_type in ("integer", "real"):
        col_elem.set("role", "measure")
        col_elem.set("type", "quantitative")
    else:
        col_elem.set("role", "dimension")
        col_elem.set("type", "nominal")

    calc_elem = etree.SubElement(col_elem, "calculation")
    calc_elem.set("class", "tableau")
    calc_elem.set("formula", value)

    if params.allowable_values == "range" and (params.min_value or params.max_value):
        range_elem = etree.SubElement(col_elem, "range")
        if params.min_value:
            range_elem.set("min", params.min_value)
        if params.max_value:
            range_elem.set("max", params.max_value)
        if params.step_size:
            range_elem.set("granularity", params.step_size)

    if params.allowable_values == "list" and params.values:
        members_elem = etree.SubElement(col_elem, "members")
        for val in params.values:
            member = etree.SubElement(members_elem, "member")
            member.set("value", _format_parameter_value(val, params.data_type))

    _store_workbook(params.file_path, tree)
    return _reply(f"Added parameter '{params.parameter_name}' ({internal_name}).")


class RemoveParameterInput(ToolInput):
    """Input for removing a parameter from a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    parameter_name: str = Field(
        ..., description="Name of the parameter to remove", min_length=1
    )


@mcp.tool(
    annotations=ToolAnnotations(
        title="Remove a Parameter",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def remove_parameter(params: RemoveParameterInput) -> str:
    """Remove a parameter from a workbook.

    Its controls on dashboards and stories go too; any other use refuses, naming where.

    Args:
        params: Contains file_path and parameter_name.

    Returns:
        str: One line naming the removed parameter and the boards that lost its
        controls.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    parameters_ds, col = _parameter_column(root, params.parameter_name)
    caption = col.get("caption", col.get("name", ""))
    column = f"[Parameters].{col.get('name', '')}"
    # The controls go first, so the check below neither sees nor names them; a
    # refusal throws the whole working copy away, the controls included.
    labels, repairs = _remove_board_zones(root, "parameter", column)
    note = _remove_unused(root, parameters_ds, col)
    _store_workbook(params.file_path, tree)
    return _reply(
        f"Removed parameter '{caption}'.",
        _also("removed", [_board_zones_note(labels, "parameter control")]),
        note,
        *repairs,
    )


class ModifyParameterInput(ToolInput):
    """Input for modifying an existing parameter."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    parameter_name: str = Field(
        ..., description="Name of the parameter to modify", min_length=1
    )
    current_value: str | None = Field(
        default=None, description="New current/default value"
    )
    min_value: str | None = Field(
        default=None,
        description="New minimum value; makes the parameter a range parameter",
    )
    max_value: str | None = Field(
        default=None,
        description="New maximum value; makes the parameter a range parameter",
    )
    step_size: str | None = Field(
        default=None,
        description="New step size; makes the parameter a range parameter",
    )
    values: list[str] | None = Field(
        default=None,
        description=(
            "New list of allowed values; makes the parameter a list parameter."
            " Not together with min_value, max_value or step_size"
        ),
    )


def _update_copies(root: etree._Element, parameter_col: etree._Element) -> None:
    """Write the parameter's value, formula, domain type and range or list into its copies.

    A copy gets a setting only if it already holds it: ``value`` if it has a value,
    the formula if it has a <calculation>, the domain if it has ``param-domain-type``,
    <range> or <members>. Its old <range> or <members> is replaced by a deep copy of the
    parameter's, as the last child; everything else in the copy stays.
    """
    calc = parameter_col.find("calculation")
    own = parameter_col.findall("range") + parameter_col.findall("members")
    domain = parameter_col.get("param-domain-type")
    for col in _dependency_copies(root, "Parameters", parameter_col.get("name", "")):
        if col.get("value") is not None:
            col.set("value", parameter_col.get("value", ""))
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
    annotations=tool_labels(
        read_only=False, destructive=True, idempotent=True, title="Modify a Parameter"
    ),
)
async def modify_parameter(params: ModifyParameterInput) -> str:
    """Modify an existing parameter's value, range, or allowed values.

    Only the attributes you provide will be changed; others remain untouched.
    New range bounds turn a list parameter into a range parameter, new allowed
    values turn a range parameter into a list parameter; one call can't do both.

    Args:
        params: Contains file_path, parameter_name, and optional new values.

    Returns:
        str: One line naming the modified parameter.

    Raises:
        ToolFailure: If the inputs don't fit, nothing is to change or the parameter
            is not found; the message says why.
    """
    new_range = (
        params.min_value is not None
        or params.max_value is not None
        or params.step_size is not None
    )
    if new_range and params.values is not None:
        raise ToolFailure("Give either list values or range bounds, not both.")
    if params.values == []:
        raise ToolFailure("values is empty. Give at least one value, or leave it out.")
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    _, target_col = _parameter_column(root, params.parameter_name)
    if params.current_value is None and not new_range and params.values is None:
        raise ToolFailure(
            "No changes specified. Provide at least one of: current_value, min_value, "
            "max_value, step_size, values."
        )

    datatype = target_col.get("datatype", "string")

    if params.current_value is not None:
        formatted = _format_parameter_value(params.current_value, datatype)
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
        if params.min_value is not None:
            range_elem.set("min", params.min_value)
        if params.max_value is not None:
            range_elem.set("max", params.max_value)
        if params.step_size is not None:
            range_elem.set("granularity", params.step_size)

    if params.values is not None:
        for old in (target_col.find("members"), target_col.find("range")):
            if old is not None:
                target_col.remove(old)
        target_col.set("param-domain-type", "list")
        members_elem = etree.SubElement(target_col, "members")
        for val in params.values:
            member = etree.SubElement(members_elem, "member")
            member.set("value", _format_parameter_value(val, datatype))

    _update_copies(root, target_col)
    _store_workbook(params.file_path, tree)
    caption = target_col.get("caption", target_col.get("name", ""))
    return _reply(f"Modified parameter '{caption}'.")
