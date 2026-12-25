"""MCP tools that format fields, axes and worksheets."""

import os

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit
from tableau_local_mcp.xml_helpers import (
    _find_column_in_ds,
    _find_datasource,
    _find_ws_datasource,
)


class FormatFieldInput(BaseModel):
    """Input for setting number/date format on a field."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    field_name: str = Field(
        ..., description="The field to format (e.g., 'Sales', 'Profit Ratio')"
    )
    format_string: str = Field(
        ...,
        description="Tableau format string (e.g., '$#,##0', '0.0%', 'MM/DD/YYYY', '#,##0.00')",
        min_length=1,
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
    name="tableau_format_field",
    annotations=ToolAnnotations(
        title="Format a Field",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_format_field(params: FormatFieldInput) -> str:
    """Set the number or date format on a field in a datasource.

    Common format strings: '$#,##0', '0.0%', '#,##0.00', 'MM/DD/YYYY',
    '$#,##0.00', '0.0', '#,##0'.
    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, datasource_name, field_name, format_string.

    Returns:
        str: Confirmation with format details.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        target_col = None
        for col in ds.findall(".//column"):
            caption = col.get("caption", "")
            name = col.get("name", "").strip("[]")
            if params.field_name.lower() in (caption.lower(), name.lower()):
                target_col = col
                break

        if target_col is None:
            target_col = etree.SubElement(ds, "column")
            target_col.set("name", f"[{params.field_name}]")
            target_col.set("caption", params.field_name)

        for fmt in target_col.findall("format"):
            if fmt.get("attr") == "format-string":
                target_col.remove(fmt)

        fmt_elem = etree.SubElement(target_col, "format")
        fmt_elem.set("attr", "format-string")
        fmt_elem.set("value", params.format_string)

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"Successfully formatted field in datasource '{ds_caption}':\n\n"
            f"- **Field:** {params.field_name}\n"
            f"- **Format:** `{params.format_string}`\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error formatting field: {type(e).__name__}: {e}"


class SetAxisInput(BaseModel):
    """Input for changing a worksheet's axes."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    field_name: str | None = Field(
        default=None,
        description="Field whose axis to configure (e.g., 'Sales'). If None, configures all axes.",
    )
    title: str | None = Field(
        default=None, description="Axis title (empty string '' to hide)"
    )
    subtitle: str | None = Field(default=None, description="Axis subtitle")
    fixed_range_min: float | None = Field(
        default=None, description="Fixed axis minimum value"
    )
    fixed_range_max: float | None = Field(
        default=None, description="Fixed axis maximum value"
    )
    hide_axis: bool | None = Field(default=None, description="Hide the entire axis")
    hide_gridlines: bool | None = Field(default=None, description="Hide gridlines")
    tick_color: str | None = Field(default=None, description="Tick mark color (hex)")


@mcp.tool(
    name="tableau_set_axis",
    description="Configure axis properties: title, subtitle, range, visibility, gridlines, and tick marks.",
)
async def tableau_set_axis(params: SetAxisInput) -> str:
    """Change a worksheet's axes.

    Returns:
        Markdown list of the changes, or a one-line message when nothing changed or on error.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        changes = []

        # Find or create style
        style = ws.find("style")
        if style is None:
            style = etree.SubElement(ws, "style")

        # Find or create axis style-rule
        axis_rule = None
        for rule in style.findall("style-rule"):
            if rule.get("element") == "axis":
                axis_rule = rule
                break
        if axis_rule is None:
            axis_rule = etree.SubElement(style, "style-rule")
            axis_rule.set("element", "axis")

        def set_format(rule: etree._Element, attr: str, value: str) -> None:
            """Set or update a format attribute in a style-rule."""
            for fmt in rule.findall("format"):
                if fmt.get("attr") == attr:
                    fmt.set("value", str(value))
                    return
            fmt = etree.SubElement(rule, "format")
            fmt.set("attr", attr)
            fmt.set("value", str(value))

        if params.title is not None:
            set_format(axis_rule, "title", params.title)
            changes.append(
                f"Title → '{params.title}'" if params.title else "Title hidden"
            )

        if params.subtitle is not None:
            set_format(axis_rule, "subtitle", params.subtitle)
            set_format(axis_rule, "auto-subtitle", "false")
            changes.append(f"Subtitle → '{params.subtitle}'")

        if params.hide_axis is not None:
            set_format(axis_rule, "display", "false" if params.hide_axis else "true")
            changes.append(f"Axis {'hidden' if params.hide_axis else 'shown'}")

        if params.hide_gridlines is not None:
            set_format(
                axis_rule, "line-visibility", "off" if params.hide_gridlines else "on"
            )
            changes.append(
                f"Gridlines {'hidden' if params.hide_gridlines else 'shown'}"
            )

        if params.tick_color:
            set_format(axis_rule, "tick-color", params.tick_color)
            changes.append(f"Tick color → {params.tick_color}")

        # Handle fixed axis range
        if params.fixed_range_min is not None or params.fixed_range_max is not None:
            table = ws.find(".//table")
            if table is not None:
                view = table.find("view")
                if view is None:
                    view = etree.SubElement(table, "view")

                # Find the field to set range on
                if params.field_name:
                    ds, ds_name = _find_ws_datasource(root, ws)
                    field_col = _find_column_in_ds(ds, params.field_name)
                    if field_col:
                        col_name = field_col.get("name", "").strip("[]")
                        range_col = f"[{ds_name}].[sum:{col_name}:qk]"

                        # Find or create range element
                        range_elem = None
                        for r in view.findall("range"):
                            if r.get("column") == range_col:
                                range_elem = r
                                break
                        if range_elem is None:
                            range_elem = etree.SubElement(view, "range")
                            range_elem.set("column", range_col)

                        if params.fixed_range_min is not None:
                            range_elem.set("min", str(params.fixed_range_min))
                            changes.append(f"Range min → {params.fixed_range_min}")
                        if params.fixed_range_max is not None:
                            range_elem.set("max", str(params.fixed_range_max))
                            changes.append(f"Range max → {params.fixed_range_max}")

        if not changes:
            return "No axis changes specified."

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Updated axis on **{params.worksheet_name}**\n\n"
            + "\n".join(f"- {c}" for c in changes)
            + "\n\n"
            "**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetWorksheetFormatInput(BaseModel):
    """Input for formatting a worksheet."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    background_color: str | None = Field(
        default=None, description="Worksheet background color (hex, e.g., '#f5f5f5')"
    )
    font_name: str | None = Field(
        default=None,
        description="Font name for all text (e.g., 'Tableau Book', 'Arial')",
    )
    font_size: str | None = Field(
        default=None, description="Font size (e.g., '10', '12')"
    )
    font_color: str | None = Field(default=None, description="Font color (hex)")
    header_font_size: str | None = Field(default=None, description="Header font size")
    header_font_color: str | None = Field(
        default=None, description="Header font color (hex)"
    )
    mark_transparency: int | None = Field(
        default=None, description="Mark transparency 0-255 (255=opaque)"
    )
    mark_border_color: str | None = Field(
        default=None, description="Mark border/stroke color (hex)"
    )
    row_band_color: str | None = Field(
        default=None, description="Alternating row band color (hex)"
    )
    border_color: str | None = Field(
        default=None, description="Cell border color (hex)"
    )
    border_style: str | None = Field(
        default=None, description="Border style: 'none', 'thin', 'medium'"
    )


@mcp.tool(
    name="tableau_set_worksheet_format",
    description=(
        "Set worksheet visual formatting: background color, fonts, mark transparency, "
        "borders, row banding. Applies to the worksheet's style rules."
    ),
)
async def tableau_set_worksheet_format(params: SetWorksheetFormatInput) -> str:
    """Format a worksheet.

    Returns:
        Markdown list of the changes, or a one-line message when nothing changed or on error.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        style = ws.find("style")
        if style is None:
            style = etree.SubElement(ws, "style")

        def get_or_create_rule(element_name: str) -> etree._Element:
            for rule in style.findall("style-rule"):
                if rule.get("element") == element_name:
                    return rule
            rule = etree.SubElement(style, "style-rule")
            rule.set("element", element_name)
            return rule

        def set_fmt(rule: etree._Element, attr: str, value: str) -> None:
            for fmt in rule.findall("format"):
                if fmt.get("attr") == attr:
                    fmt.set("value", str(value))
                    return
            fmt = etree.SubElement(rule, "format")
            fmt.set("attr", attr)
            fmt.set("value", str(value))

        changes = []

        # Worksheet-level
        ws_rule = get_or_create_rule("worksheet")
        if params.background_color:
            set_fmt(ws_rule, "background-color", params.background_color)
            changes.append(f"Background → {params.background_color}")

        # Cell-level
        cell_rule = get_or_create_rule("cell")
        if params.font_name:
            set_fmt(cell_rule, "font-family", params.font_name)
            changes.append(f"Font → {params.font_name}")
        if params.font_size:
            set_fmt(cell_rule, "font-size", params.font_size)
            changes.append(f"Font size → {params.font_size}")
        if params.font_color:
            set_fmt(cell_rule, "font-color", params.font_color)
            changes.append(f"Font color → {params.font_color}")
        if params.border_color:
            set_fmt(cell_rule, "border-color", params.border_color)
            changes.append(f"Border color → {params.border_color}")
        if params.border_style:
            set_fmt(cell_rule, "border-style", params.border_style)
            changes.append(f"Border style → {params.border_style}")

        # Header
        header_rule = get_or_create_rule("header")
        if params.header_font_size:
            set_fmt(header_rule, "font-size", params.header_font_size)
            changes.append(f"Header font size → {params.header_font_size}")
        if params.header_font_color:
            set_fmt(header_rule, "font-color", params.header_font_color)
            changes.append(f"Header font color → {params.header_font_color}")

        # Mark styles
        mark_rule = get_or_create_rule("mark")
        if params.mark_transparency is not None:
            set_fmt(mark_rule, "mark-transparency", str(params.mark_transparency))
            changes.append(f"Mark transparency → {params.mark_transparency}")
        if params.mark_border_color:
            set_fmt(mark_rule, "stroke-color", params.mark_border_color)
            changes.append(f"Mark border → {params.mark_border_color}")

        # Row banding
        if params.row_band_color:
            band_rule = get_or_create_rule("table")
            set_fmt(band_rule, "band-color", params.row_band_color)
            set_fmt(band_rule, "band-size", "1")
            changes.append(f"Row band color → {params.row_band_color}")

        if not changes:
            return "No format changes specified."

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Formatted worksheet **{params.worksheet_name}**\n\n"
            + "\n".join(f"- {c}" for c in changes)
            + "\n\n"
            "**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
