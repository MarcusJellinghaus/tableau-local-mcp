"""MCP tools that hide fields and set their description, aggregation, role and geographic role."""

import os

from lxml import etree
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit
from tableau_local_mcp.xml_helpers import _find_column_in_ds


class HideFieldInput(BaseModel):
    """Input for hiding or unhiding a field."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    field_name: str = Field(..., description="Field name to hide/unhide")
    hidden: bool = Field(default=True, description="True to hide, False to unhide")
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto if only one)"
    )


@mcp.tool(
    name="tableau_hide_field",
    description="Hide or unhide a field in the data pane. Hidden fields don't appear in the field list but remain usable.",
)
async def tableau_hide_field(params: HideFieldInput) -> str:
    """Hide or unhide a field in the data pane.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        target_ds = None
        for ds in root.findall(".//datasource"):
            ds_name = ds.get("name", "")
            ds_caption = ds.get("caption", "")
            if ds_name == "Parameters":
                continue
            if params.datasource_name and params.datasource_name not in (
                ds_caption,
                ds_name,
            ):
                continue
            target_ds = ds
            break

        if target_ds is None:
            return "Error: Datasource not found."

        col = _find_column_in_ds(target_ds, params.field_name)
        if col is None:
            return f"Error: Field '{params.field_name}' not found."

        if params.hidden:
            col.set("hidden", "true")
        else:
            if "hidden" in col.attrib:
                del col.attrib["hidden"]

        action = "Hidden" if params.hidden else "Unhidden"
        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ {action} field **{params.field_name}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetFieldDescriptionInput(BaseModel):
    """Input for setting a field's description."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    field_name: str = Field(..., description="Field name to add description to")
    description: str = Field(..., description="Description text for the field")
    datasource_name: str | None = Field(
        default=None, description="Datasource (auto if only one)"
    )


@mcp.tool(
    name="tableau_set_field_description",
    description="Set or update the description/comment on a field. Descriptions appear as tooltips in the data pane.",
)
async def tableau_set_field_description(params: SetFieldDescriptionInput) -> str:
    """Set a field's description.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        target_ds = None
        for ds in root.findall(".//datasource"):
            ds_name = ds.get("name", "")
            ds_caption = ds.get("caption", "")
            if ds_name == "Parameters":
                continue
            if params.datasource_name and params.datasource_name not in (
                ds_caption,
                ds_name,
            ):
                continue
            target_ds = ds
            break

        if target_ds is None:
            return "Error: Datasource not found."

        col = _find_column_in_ds(target_ds, params.field_name)
        if col is None:
            return f"Error: Field '{params.field_name}' not found."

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

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f'✅ Set description on **{params.field_name}**: "{params.description}"\n\n'
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetDefaultAggregationInput(BaseModel):
    """Input for setting a field's default aggregation."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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
)
async def tableau_set_default_aggregation(params: SetDefaultAggregationInput) -> str:
    """Set a field's default aggregation.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        target_ds = None
        for ds in root.findall(".//datasource"):
            ds_name = ds.get("name", "")
            ds_caption = ds.get("caption", "")
            if ds_name == "Parameters":
                continue
            if params.datasource_name and params.datasource_name not in (
                ds_caption,
                ds_name,
            ):
                continue
            target_ds = ds
            break

        if target_ds is None:
            return "Error: Datasource not found."

        col = _find_column_in_ds(target_ds, params.field_name)
        if col is None:
            return f"Error: Field '{params.field_name}' not found."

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
            return f"Error: Invalid aggregation. Use: {', '.join(agg_map.keys())}"

        col.set("aggregation", agg_val)

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Set default aggregation on **{params.field_name}** → **{agg_val}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class ConvertFieldRoleInput(BaseModel):
    """Input for converting a field to a dimension or measure."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    field_name: str = Field(..., description="Field name to convert")
    new_role: str = Field(..., description="New role: 'dimension' or 'measure'")
    datasource_name: str | None = Field(
        default=None, description="Datasource (auto if only one)"
    )


@mcp.tool(
    name="tableau_convert_field_role",
    description="Convert a field between dimension and measure roles. Equivalent to dragging a field between Dimensions and Measures in Tableau.",
)
async def tableau_convert_field_role(params: ConvertFieldRoleInput) -> str:
    """Convert a field to a dimension or measure.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        target_ds = None
        for ds in root.findall(".//datasource"):
            ds_name = ds.get("name", "")
            ds_caption = ds.get("caption", "")
            if ds_name == "Parameters":
                continue
            if params.datasource_name and params.datasource_name not in (
                ds_caption,
                ds_name,
            ):
                continue
            target_ds = ds
            break

        if target_ds is None:
            return "Error: Datasource not found."

        col = _find_column_in_ds(target_ds, params.field_name)
        if col is None:
            return f"Error: Field '{params.field_name}' not found."

        new_role = params.new_role.lower()
        if new_role not in ("dimension", "measure"):
            return "Error: new_role must be 'dimension' or 'measure'."

        old_role = col.get("role", "dimension")
        col.set("role", new_role)

        if new_role == "measure":
            col.set("type", "quantitative")
        else:
            col.set("type", "nominal")

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Converted **{params.field_name}**: {old_role} → **{new_role}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetGeoRoleInput(BaseModel):
    """Input for setting or removing a field's geographic role."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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
)
async def tableau_set_geo_role(params: SetGeoRoleInput) -> str:
    """Set or remove a field's geographic role.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        target_ds = None
        for ds in root.findall(".//datasource"):
            ds_name = ds.get("name", "")
            ds_caption = ds.get("caption", "")
            if ds_name == "Parameters":
                continue
            if params.datasource_name and params.datasource_name not in (
                ds_caption,
                ds_name,
            ):
                continue
            target_ds = ds
            break

        if target_ds is None:
            return "Error: Datasource not found."

        col = _find_column_in_ds(target_ds, params.field_name)
        if col is None:
            return f"Error: Field '{params.field_name}' not found."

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
            _workbook_cache[os.path.expanduser(params.filepath)] = tree
            return (
                f"✅ Removed geographic role from **{params.field_name}**\n\n"
                f"**Important:** Call `tableau_save_workbook` to persist."
            )

        sem_role = geo_map.get(role_key)
        if not sem_role:
            return f"Error: Unknown geo role '{params.geo_role}'. Use: {', '.join(geo_map.keys())}"

        col.set("semantic-role", sem_role)

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Set geographic role on **{params.field_name}** → **{params.geo_role}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
