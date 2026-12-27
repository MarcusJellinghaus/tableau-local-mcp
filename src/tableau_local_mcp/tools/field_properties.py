"""MCP tools that rename and hide fields and set their description, aggregation, role and geographic role."""

from typing import Annotated, Literal

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.field_columns import _editable_column
from tableau_local_mcp.field_lookup import _find_set
from tableau_local_mcp.field_rename import _rename_field, _Renamed
from tableau_local_mcp.field_uses import _find_uses
from tableau_local_mcp.formula_fields import _parameters_ds
from tableau_local_mcp.formula_text import _unbracket
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _also, _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import (
    _dimension_type,
    _find_column_in_ds,
    _find_datasource,
)

# Tool input -> the aggregation attribute Tableau writes
_AGGREGATIONS = {
    "sum": "Sum",
    "avg": "Avg",
    "min": "Min",
    "max": "Max",
    "count": "Count",
    "countd": "CountD",
    "median": "Median",
    "attr": "Attr",
    "none": "None",
}

# Tool input -> the semantic-role attribute Tableau writes; "none" removes it
_GEO_ROLES = {
    "country": "[Country].[Name]",
    "state": "[State].[Name]",
    "city": "[City].[Name]",
    "zipcode": "[ZipCode].[Name]",
    "county": "[County].[Name]",
    "cbsa": "[CBSA/MSA].[Name]",
    "areacode": "[AreaCode].[Name]",
    "latitude": "[Geographical].[Latitude]",
    "longitude": "[Geographical].[Longitude]",
}

_NOT_SET = "(not set)"

_ONLY_FIELDS = "This tool changes fields, calculated fields, groups and bins"


def _target_column(
    tree: etree._ElementTree,
    datasource_name: str | None,
    field_name: str,
    *,
    ignore_case: bool = False,
) -> etree._Element:
    """Find a field's editable <column> in the chosen datasource.

    With ``ignore_case`` the name matches in any letter case, and a name that is no
    field but a set of the datasource or a parameter is named as such.

    Returns:
        The column element.

    Raises:
        ToolFailure: If the field is not found; the message says why.
    """
    target_ds, _ = _find_datasource(tree, datasource_name)
    col = _editable_column(target_ds, field_name, ignore_case=ignore_case)
    if col is not None:
        return col
    if not ignore_case:
        raise ToolFailure(f"Field '{field_name}' not found.")
    if _find_set(target_ds, field_name) is not None:
        raise ToolFailure(
            f"'{field_name}' is a set. {_ONLY_FIELDS}; change a set with"
            " tableau_modify_set."
        )
    params = _parameters_ds(tree.getroot())
    if params is not None and (
        _find_column_in_ds(params, field_name, ignore_case=True) is not None
    ):
        raise ToolFailure(
            f"'{field_name}' is a parameter. {_ONLY_FIELDS}; change a parameter with"
            " tableau_modify_parameter."
        )
    raise ToolFailure(f"Field '{field_name}' not found.")


class HideFieldInput(BaseModel):
    """Input for hiding or unhiding a field."""

    filepath: WorkbookPath
    field_name: str = Field(..., description="Field name to hide/unhide")
    hidden: bool = Field(default=True, description="True to hide, False to unhide")
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto if only one)"
    )


_MAX_SHEETS = 10  # sheets the refusal names before "and N more"


def _sheets_using(root: etree._Element, col: etree._Element) -> list[str]:
    """Return the sheets that use a field directly, each once, in file order.

    Uses through a calculation, group or set are not direct; Measure Values are.

    Returns:
        The sheet names.
    """
    ds = next(col.iterancestors("datasource"))
    uses = _find_uses(root, ds, col)
    names = [u.name for u in uses if u.direct and u.role == "use" and u.kind == "sheet"]
    return list(dict.fromkeys(names))


def _check_can_hide(root: etree._Element, col: etree._Element, name: str) -> None:
    """Refuse to hide a field that a sheet uses directly.

    Tableau empties a sheet whose field is hidden.

    Raises:
        ToolFailure: If a sheet uses the field directly; the message names at most
            ``_MAX_SHEETS`` sheets.
    """
    sheets = _sheets_using(root, col)
    if not sheets:
        return
    listed = ", ".join(f"'{s}'" for s in sheets[:_MAX_SHEETS])
    if len(sheets) > _MAX_SHEETS:
        listed += f" and {len(sheets) - _MAX_SHEETS} more"
    raise ToolFailure(
        f"'{name}' stays visible: {listed} use it directly, and"
        " Tableau empties a sheet whose field is hidden. Take it off these"
        " sheets first."
    )


@mcp.tool(
    name="tableau_hide_field",
    description="Hide or unhide a field in the data pane. A field that a sheet uses directly can't be hidden, and a hidden field can't be put on a sheet.",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_hide_field(params: HideFieldInput) -> str:
    """Hide or unhide a field in the data pane.

    Tableau empties a sheet whose field is hidden, so a field a sheet uses stays visible:
    ``_check_can_hide`` refuses it and names the sheets.

    Returns:
        One line naming the field hidden or unhidden.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    col = _target_column(tree, params.datasource_name, params.field_name)

    if params.hidden:
        _check_can_hide(tree.getroot(), col, params.field_name)
        col.set("hidden", "true")
    else:
        if "hidden" in col.attrib:
            del col.attrib["hidden"]

    action = "Hid" if params.hidden else "Unhid"
    _store_workbook(params.filepath, tree)
    return _reply(f"{action} field '{params.field_name}'.")


def _write_description(col: etree._Element, text: str) -> None:
    """Replace a field's description with one run of ``text``."""
    desc = col.find("desc")
    if desc is None:
        desc = etree.SubElement(col, "desc")
    for child in list(desc):
        desc.remove(child)
    run = etree.SubElement(etree.SubElement(desc, "formatted-text"), "run")
    run.text = text


class SetFieldDescriptionInput(BaseModel):
    """Input for setting a field's description."""

    filepath: WorkbookPath
    field_name: str = Field(..., description="Field name to add description to")
    description: str = Field(..., description="Description text for the field")
    datasource_name: str | None = Field(
        default=None, description="Datasource (auto if only one)"
    )


@mcp.tool(
    name="tableau_set_field_description",
    description="Set or update the description/comment on a field. Descriptions appear as tooltips in the data pane.",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_field_description(params: SetFieldDescriptionInput) -> str:
    """Set a field's description.

    Returns:
        One line naming the field.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    col = _target_column(tree, params.datasource_name, params.field_name)
    _write_description(col, params.description)

    _store_workbook(params.filepath, tree)
    return _reply(f"Set description of '{params.field_name}'.")


class SetDefaultAggregationInput(BaseModel):
    """Input for setting a field's default aggregation."""

    filepath: WorkbookPath
    field_name: str = Field(..., description="Field name")
    aggregation: str = Field(
        ...,
        description="Default aggregation: 'sum', 'avg', 'min', 'max', 'count', 'countd', 'median', 'attr', 'none'",
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource (auto if only one)"
    )


@mcp.tool(
    name="tableau_set_default_aggregation",
    description="Set the default aggregation for a measure field (sum, avg, min, max, count, countd, median, attr, none).",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_default_aggregation(params: SetDefaultAggregationInput) -> str:
    """Set a field's default aggregation.

    Returns:
        One line naming the field.

    Raises:
        ToolFailure: If the aggregation is unknown; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    col = _target_column(tree, params.datasource_name, params.field_name)

    agg_val = _AGGREGATIONS.get(params.aggregation.lower())
    if not agg_val:
        raise ToolFailure(
            f"Invalid aggregation. Use: {', '.join(_AGGREGATIONS.keys())}"
        )

    col.set("aggregation", agg_val)

    _store_workbook(params.filepath, tree)
    return _reply(f"Set default aggregation of '{params.field_name}'.")


class ConvertFieldRoleInput(BaseModel):
    """Input for converting a field to a dimension or measure."""

    filepath: WorkbookPath
    field_name: str = Field(..., description="Field name to convert")
    new_role: str = Field(..., description="New role: 'dimension' or 'measure'")
    datasource_name: str | None = Field(
        default=None, description="Datasource (auto if only one)"
    )


@mcp.tool(
    name="tableau_convert_field_role",
    description="Convert a field between dimension and measure roles. Equivalent to dragging a field between Dimensions and Measures in Tableau.",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_convert_field_role(params: ConvertFieldRoleInput) -> str:
    """Convert a field to a dimension or measure.

    Returns:
        One line naming the field with its old and new role.

    Raises:
        ToolFailure: If the role is neither dimension nor measure; the message says
            why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    col = _target_column(tree, params.datasource_name, params.field_name)

    new_role = params.new_role.lower()
    if new_role not in ("dimension", "measure"):
        raise ToolFailure("new_role must be 'dimension' or 'measure'.")

    old_role = col.get("role", "dimension")
    col.set("role", new_role)

    col.set(
        "type",
        "quantitative"
        if new_role == "measure"
        else _dimension_type(col.get("datatype", "string")),
    )

    _store_workbook(params.filepath, tree)
    return _reply(f"Converted '{params.field_name}': {old_role} → {new_role}.")


class SetGeoRoleInput(BaseModel):
    """Input for setting or removing a field's geographic role."""

    filepath: WorkbookPath
    field_name: str = Field(..., description="Field name to set geographic role on")
    geo_role: str = Field(
        ...,
        description="Geographic role: 'Country', 'State', 'City', 'ZipCode', 'County', 'CBSA', 'AreaCode', 'Latitude', 'Longitude', 'none'",
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource (auto if only one)"
    )


@mcp.tool(
    name="tableau_set_geo_role",
    description=(
        "Set the geographic role of a field for map visualizations. "
        "Roles: Country, State, City, ZipCode, County, CBSA, AreaCode, Latitude, Longitude, or 'none' to remove."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_geo_role(params: SetGeoRoleInput) -> str:
    """Set or remove a field's geographic role.

    Returns:
        One line naming the field whose geographic role was set or removed.

    Raises:
        ToolFailure: If the geographic role is unknown; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    col = _target_column(tree, params.datasource_name, params.field_name)

    role_key = params.geo_role.lower()
    if role_key == "none":
        if "semantic-role" in col.attrib:
            del col.attrib["semantic-role"]
        _store_workbook(params.filepath, tree)
        return _reply(f"Removed geographic role of '{params.field_name}'.")

    sem_role = _GEO_ROLES.get(role_key)
    if not sem_role:
        raise ToolFailure(
            f"Unknown geo role '{params.geo_role}'. Use: {', '.join(_GEO_ROLES.keys())}"
        )

    col.set("semantic-role", sem_role)

    _store_workbook(params.filepath, tree)
    return _reply(f"Set geographic role of '{params.field_name}'.")


def _lower(value: object) -> object:
    """Lower-case a text input, so ``Sum`` is read as ``sum``.

    Returns:
        The lower-cased text; any other value unchanged.
    """
    return value.lower() if isinstance(value, str) else value


_Lower = BeforeValidator(_lower)

_PROPERTIES = ("new_name", "description", "hidden", "aggregation", "role", "geo_role")


class SetFieldPropertiesInput(BaseModel):
    """Input for changing a field's name and properties."""

    model_config = ConfigDict(extra="forbid")

    filepath: WorkbookPath
    field_name: str = Field(..., description="Field to change")
    datasource_name: str | None = Field(
        default=None, description="Datasource (auto if only one)"
    )
    new_name: str | None = Field(default=None, description="New name of the field")
    description: str | None = Field(
        default=None, description="Description; '' removes it"
    )
    hidden: bool | None = Field(default=None, description="Hide in the data pane")
    aggregation: (
        Annotated[
            Literal[
                "sum",
                "avg",
                "min",
                "max",
                "count",
                "countd",
                "median",
                "attr",
                "none",
            ],
            _Lower,
        ]
        | None
    ) = Field(default=None, description="Default aggregation")
    role: Annotated[Literal["dimension", "measure"], _Lower] | None = Field(
        default=None, description="Dimension or measure"
    )
    geo_role: (
        Annotated[
            Literal[
                "country",
                "state",
                "city",
                "zipcode",
                "county",
                "cbsa",
                "areacode",
                "latitude",
                "longitude",
                "none",
            ],
            _Lower,
        ]
        | None
    ) = Field(default=None, description="Geographic role; 'none' removes it")


def _change(label: str, old: str, new: str) -> str:
    """Name one property change.

    Returns:
        ``"<label> <old> → <new>"``, or ``"<label> <old> (unchanged)"`` when equal.
    """
    return f"{label} {old} (unchanged)" if old == new else f"{label} {old} → {new}"


def _read_back(value: str | None, values: dict[str, str]) -> str:
    """Name a stored attribute by its tool input.

    Returns:
        The input key whose XML value matches, ignoring case; an unknown value as
        stored; ``(not set)`` when the attribute is missing.
    """
    if value is None:
        return _NOT_SET
    keys = {xml.lower(): key for key, xml in values.items()}
    return keys.get(value.lower(), value)


def _set_description(col: etree._Element, text: str) -> str:
    """Set or remove a field's description.

    Returns:
        ``description added|changed|removed|unchanged``; the text is never repeated.
    """
    desc = col.find("desc")
    old = "" if desc is None else "".join(r.text or "" for r in desc.iter("run"))
    if not text:
        if desc is None:
            return "description unchanged"
        col.remove(desc)
        return "description removed"
    if desc is not None and old == text:
        return "description unchanged"
    _write_description(col, text)
    return "description changed" if old else "description added"


def _set_hidden(col: etree._Element, hidden: bool) -> str:
    """Hide or unhide a field; the caller has checked that no sheet uses it.

    Returns:
        The change, e.g. ``hidden no → yes``.
    """
    old = "yes" if col.get("hidden") == "true" else "no"
    if hidden:
        col.set("hidden", "true")
    elif "hidden" in col.attrib:
        del col.attrib["hidden"]
    return _change("hidden", old, "yes" if hidden else "no")


def _set_role(col: etree._Element, role: str) -> str:
    """Make a field a dimension or a measure, with the type Tableau gives it.

    Returns:
        The change, e.g. ``role measure → dimension``.
    """
    old = col.get("role", "dimension")
    if role != old:
        col.set("role", role)
        datatype = col.get("datatype", "string")
        col.set(
            "type", "quantitative" if role == "measure" else _dimension_type(datatype)
        )
    return _change("role", old, role)


def _set_geo_role(col: etree._Element, geo_role: str) -> str:
    """Set or remove a field's geographic role.

    Returns:
        The change, e.g. ``geographic role (not set) → state``.
    """
    old = _read_back(col.get("semantic-role"), _GEO_ROLES)
    if geo_role == "none":
        if "semantic-role" in col.attrib:
            del col.attrib["semantic-role"]
        return _change("geographic role", old, _NOT_SET)
    col.set("semantic-role", _GEO_ROLES[geo_role])
    return _change("geographic role", old, geo_role)


def _rename_notes(renamed: _Renamed) -> list[str]:
    """Name what a rename also changed, kept and left untouched.

    Returns:
        The sentences of the reply after its head; empty strings for nothing.
    """
    n = renamed.copies
    copies = "" if n == 0 else f"{n} sheet cop{'y' if n == 1 else 'ies'}"
    names = ", ".join(f"'{a}'" for a in renamed.actions)
    actions = (
        f"action{'s' if len(renamed.actions) > 1 else ''} {names}" if names else ""
    )
    kept = [
        f"Kept '{renamed.old}' in the link of action '{a}': another datasource on"
        " its sheets has a field of that name."
        for a in renamed.kept
    ]
    untouched = (
        f"Not changed: '{renamed.old}' in {', '.join(renamed.untouched)}."
        if renamed.untouched
        else ""
    )
    return [_also("updated", [copies, actions]), *kept, untouched]


@mcp.tool(
    name="tableau_set_field_properties",
    description=(
        "Change a field's name, description, hidden state, default aggregation, role"
        " (dimension or measure) or geographic role. Only the given properties change;"
        " give at least one. Renaming changes only the name shown, so formulas and"
        " sheets keep working; highlight, filter and URL actions get the new name too."
        " A field that a sheet uses directly can't be hidden."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_field_properties(params: SetFieldPropertiesInput) -> str:
    """Change the given properties of a field, the name included.

    Returns:
        One line naming each given property as old → new, then what a rename also
        updated, kept or left untouched.

    Raises:
        ToolFailure: If no property is given, the field is not found, a sheet uses
            the field to hide directly, or the new name is refused; the message says
            why. The workbook is then unchanged.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    if all(getattr(params, name) is None for name in _PROPERTIES):
        raise ToolFailure(
            f"Give at least one property to change: {', '.join(_PROPERTIES)}."
        )
    root = tree.getroot()
    col = _target_column(
        tree, params.datasource_name, params.field_name, ignore_case=True
    )
    ds = next(col.iterancestors("datasource"))
    label = col.get("caption", "") or _unbracket(col.get("name", ""))
    if params.hidden:
        _check_can_hide(root, col, label)

    parts: list[str] = []
    notes: list[str] = []
    if params.new_name is not None:
        renamed = _rename_field(root, ds, col, params.new_name)
        parts.append(_change("name", f"'{renamed.old}'", f"'{renamed.new}'"))
        notes = _rename_notes(renamed)
    if params.description is not None:
        parts.append(_set_description(col, params.description))
    if params.hidden is not None:
        parts.append(_set_hidden(col, params.hidden))
    if params.aggregation is not None:
        old = _read_back(col.get("aggregation"), _AGGREGATIONS)
        col.set("aggregation", _AGGREGATIONS[params.aggregation])
        parts.append(_change("aggregation", old, params.aggregation))
    if params.role is not None:
        parts.append(_set_role(col, params.role))
    if params.geo_role is not None:
        parts.append(_set_geo_role(col, params.geo_role))

    _store_workbook(params.filepath, tree)
    return _reply(f"Changed field '{label}': {', '.join(parts)}.", *notes)
