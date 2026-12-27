"""MCP tools that hide fields and set their description, aggregation, role and geographic role."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.field_columns import _editable_column
from tableau_local_mcp.field_uses import _find_uses
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import _dimension_type, _find_datasource


def _target_column(
    tree: etree._ElementTree, datasource_name: str | None, field_name: str
) -> etree._Element:
    """Find a field's editable <column> in the chosen datasource.

    Returns:
        The column element.

    Raises:
        ToolFailure: If the field is not found; the message says why.
    """
    target_ds, _ = _find_datasource(tree, datasource_name)
    col = _editable_column(target_ds, field_name)
    if col is None:
        raise ToolFailure(f"Field '{field_name}' not found.")
    return col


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


@mcp.tool(
    name="tableau_hide_field",
    description="Hide or unhide a field in the data pane. A field that a sheet uses directly can't be hidden, and a hidden field can't be put on a sheet.",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_hide_field(params: HideFieldInput) -> str:
    """Hide or unhide a field in the data pane.

    Tableau empties a sheet whose field is hidden, so a field a sheet uses stays visible.

    Returns:
        One line naming the field hidden or unhidden.

    Raises:
        ToolFailure: If a sheet uses the field to hide directly; the message names
            the sheets.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    col = _target_column(tree, params.datasource_name, params.field_name)

    if params.hidden:
        sheets = _sheets_using(tree.getroot(), col)
        if sheets:
            listed = ", ".join(f"'{s}'" for s in sheets[:_MAX_SHEETS])
            if len(sheets) > _MAX_SHEETS:
                listed += f" and {len(sheets) - _MAX_SHEETS} more"
            raise ToolFailure(
                f"'{params.field_name}' stays visible: {listed} use it directly, and"
                " Tableau empties a sheet whose field is hidden. Take it off these"
                " sheets first."
            )
        col.set("hidden", "true")
    else:
        if "hidden" in col.attrib:
            del col.attrib["hidden"]

    action = "Hid" if params.hidden else "Unhid"
    _store_workbook(params.filepath, tree)
    return _reply(f"{action} field '{params.field_name}'.")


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

    # Find or create desc element
    desc = col.find("desc")
    if desc is None:
        desc = etree.SubElement(col, "desc")
    # Clear existing
    for child in list(desc):
        desc.remove(child)

    ft = etree.SubElement(desc, "formatted-text")
    run = etree.SubElement(ft, "run")
    run.text = params.description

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

    agg_map = {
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
    agg_val = agg_map.get(params.aggregation.lower())
    if not agg_val:
        raise ToolFailure(f"Invalid aggregation. Use: {', '.join(agg_map.keys())}")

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

    geo_map = {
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

    role_key = params.geo_role.lower()
    if role_key == "none":
        if "semantic-role" in col.attrib:
            del col.attrib["semantic-role"]
        _store_workbook(params.filepath, tree)
        return _reply(f"Removed geographic role of '{params.field_name}'.")

    sem_role = geo_map.get(role_key)
    if not sem_role:
        raise ToolFailure(
            f"Unknown geo role '{params.geo_role}'. Use: {', '.join(geo_map.keys())}"
        )

    col.set("semantic-role", sem_role)

    _store_workbook(params.filepath, tree)
    return _reply(f"Set geographic role of '{params.field_name}'.")
