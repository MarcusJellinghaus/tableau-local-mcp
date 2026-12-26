"""MCP tools that format fields, axes and worksheets."""

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_xml import _check_color, _check_font
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import (
    _find_column_in_ds,
    _find_datasource,
    _find_ws_datasource,
    _resolve_field_full,
    _table_style_rule,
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
    """Set the default number or date format of a field in a datasource.

    Writes the field's default format, which every worksheet showing the
    field uses unless it sets its own format.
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

        target_col = _find_column_in_ds(ds, params.field_name, ignore_case=True)
        if target_col is None:
            return (
                f"Error: Field '{params.field_name}' not found in datasource "
                f"'{ds_caption}'."
            )

        # Tableau stores a field's default format as the column's
        # default-format attribute, the format string behind a leading '*'.
        target_col.set("default-format", f"*{params.format_string}")

        _store_workbook(params.filepath, tree)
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
        description=(
            "Field whose axis to configure (e.g., 'Sales'); must be a measure on Rows or "
            "Columns. Required for fixed_range_min / fixed_range_max. "
            "If omitted, formats apply to all axes."
        ),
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
    tick_color: str | None = Field(
        default=None, description="Tick mark color (#RRGGBB)"
    )


def _set_format(
    rule: etree._Element,
    attr: str,
    value: str,
    field: str | None = None,
    scope: str | None = None,
) -> None:
    """Upsert <format>, matching attr, field and scope; with a field also set class="0"."""
    for fmt in rule.findall("format"):
        if (fmt.get("attr"), fmt.get("field"), fmt.get("scope")) == (
            attr,
            field,
            scope,
        ):
            fmt.set("value", value)
            return
    fmt = etree.SubElement(rule, "format", attr=attr)
    if field is not None:
        fmt.set("class", "0")
        fmt.set("field", field)
    if scope is not None:
        fmt.set("scope", scope)
    fmt.set("value", value)


def _shelf_scope(table: etree._Element, field_ref: str) -> str | None:
    """Return "rows" or "cols" for the shelf that holds field_ref (Rows first), else None.

    Returns:
        The scope of the field's axis, or None when the field is on neither shelf.
    """
    for shelf in ("rows", "cols"):
        elem = table.find(shelf)
        if elem is not None and elem.text and field_ref in elem.text:
            return shelf
    return None


def _find_space_encoding(
    table: etree._Element, field_ref: str, scope: str
) -> etree._Element | None:
    """Find the axis range (<encoding attr="space">) of a field in <table><style>; never creates.

    Returns:
        The encoding element, or None when the field has no range yet.
    """
    style = table.find("style")
    if style is None:
        return None
    for rule in style.findall("style-rule"):
        if rule.get("element") != "axis":
            continue
        for enc in rule.findall("encoding"):
            if (enc.get("attr"), enc.get("field"), enc.get("scope")) == (
                "space",
                field_ref,
                scope,
            ):
                return enc
    return None


def _merge_end(new: float | None, old: str | None) -> float | None:
    """One end of an axis range: the new value if given, else the one already written.

    Returns:
        The value to write, or None when that end stays open.
    """
    if new is not None:
        return float(new)
    return float(old) if old is not None else None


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
        if params.tick_color:
            try:
                _check_color(params.tick_color)
            except ValueError as e:
                return f"Error: {e}"
        formats: list[tuple[str, str]] = []
        changes: list[str] = []
        if params.title is not None:
            formats.append(("title", params.title))
            changes.append(
                f"Title → '{params.title}'" if params.title else "Title hidden"
            )
        if params.subtitle is not None:
            formats.append(("subtitle", params.subtitle))
            formats.append(("auto-subtitle", "false"))
            changes.append(f"Subtitle → '{params.subtitle}'")
        if params.hide_axis is not None:
            formats.append(("display", "false" if params.hide_axis else "true"))
            changes.append(f"Axis {'hidden' if params.hide_axis else 'shown'}")
        if params.hide_gridlines is not None:
            formats.append(
                ("line-visibility", "off" if params.hide_gridlines else "on")
            )
            changes.append(
                f"Gridlines {'hidden' if params.hide_gridlines else 'shown'}"
            )
        if params.tick_color:
            formats.append(("tick-color", params.tick_color))
            changes.append(f"Tick color → {params.tick_color}")

        has_range = (
            params.fixed_range_min is not None or params.fixed_range_max is not None
        )
        if not formats and not has_range:
            return "No axis changes specified."

        # Check everything before touching the tree, so an invalid request
        # fails the call without writing any format or range.
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."
        table = ws.find(".//table")
        if table is None:
            return f"Error: Worksheet '{params.worksheet_name}' has no table."

        if has_range and not params.field_name:
            return "Error: fixed_range_min / fixed_range_max require field_name."

        field_ref: str | None = None
        field_type = ""
        scope: str | None = None
        if params.field_name:
            ds, ds_name = _find_ws_datasource(root, ws)
            info = _resolve_field_full(params.field_name, ds, ds_name)
            if info is None:
                return f"Error: Field '{params.field_name}' not found in datasource."
            if info["column_elem"].get("role") != "measure":
                return (
                    f"Error: Field '{params.field_name}' is not a measure, "
                    "so it has no axis."
                )
            field_ref = info["qualified_ref"]
            field_type = info["ci_type"]
            scope = _shelf_scope(table, info["qualified_ref"])
            if scope is None:
                return (
                    f"Error: Field '{params.field_name}' is on neither Rows nor "
                    f"Columns of '{params.worksheet_name}'."
                )

        encoding = None
        range_min = range_max = None
        if has_range and field_ref is not None and scope is not None:
            encoding = _find_space_encoding(table, field_ref, scope)
            range_min = _merge_end(
                params.fixed_range_min,
                encoding.get("min") if encoding is not None else None,
            )
            range_max = _merge_end(
                params.fixed_range_max,
                encoding.get("max") if encoding is not None else None,
            )
            if (
                range_min is not None
                and range_max is not None
                and range_min >= range_max
            ):
                return (
                    f"Error: Range min ({range_min}) must be below "
                    f"range max ({range_max})."
                )

        rule = _table_style_rule(table, "axis")
        for attr, value in formats:
            _set_format(rule, attr, value, field_ref, scope)

        if has_range and field_ref is not None and scope is not None:
            if encoding is None:
                encoding = etree.SubElement(rule, "encoding", attr="space")
                encoding.set("class", "0")
                encoding.set("field", field_ref)
                encoding.set("field-type", field_type)
                encoding.set("scope", scope)
                encoding.set("type", "space")
            if range_min is not None:
                encoding.set("min", str(range_min))
            if range_max is not None:
                encoding.set("max", str(range_max))
            if range_min is not None and range_max is not None:
                encoding.set("range-type", "fixed")
            else:
                encoding.set(
                    "range-type", "fixedmin" if range_min is not None else "fixedmax"
                )
            if params.fixed_range_min is not None:
                changes.append(f"Range min → {float(params.fixed_range_min)}")
            if params.fixed_range_max is not None:
                changes.append(f"Range max → {float(params.fixed_range_max)}")

        _store_workbook(params.filepath, tree)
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


_Format = tuple[str, str, str, str | None]  # (style-rule element, attr, value, scope)

_BORDER_WIDTHS = {"thin": "1", "medium": "2"}


def _worksheet_formats(
    params: SetWorksheetFormatInput,
) -> tuple[list[_Format], list[str]]:
    """Check the given options and turn them into <table><style> formats.

    An empty option counts as not given.

    Returns:
        The formats to write and one reply line per option.

    Raises:
        ValueError: If a colour is not #RRGGBB, a font size is not a whole number above 0,
            border_style is not none / thin / medium or mark_transparency is outside 0-255.
    """
    formats: list[_Format] = []
    changes: list[str] = []
    if params.background_color:
        formats.append(
            (
                "worksheet",
                "background-color",
                _check_color(params.background_color),
                None,
            )
        )
        changes.append(f"Background → {params.background_color}")
    if params.font_name:
        formats.append(("cell", "font-family", params.font_name, None))
        changes.append(f"Font → {params.font_name}")
    if params.font_size:
        _check_font(params.font_size, None)
        formats.append(("cell", "font-size", params.font_size, None))
        changes.append(f"Font size → {params.font_size}")
    if params.font_color:
        formats.append(("cell", "color", _check_color(params.font_color), None))
        changes.append(f"Font color → {params.font_color}")
    if params.border_color:
        formats.append(
            ("cell", "border-color", _check_color(params.border_color), None)
        )
        changes.append(f"Border color → {params.border_color}")
    if params.border_style:
        if params.border_style == "none":
            formats.append(("cell", "border-style", "none", None))
        elif params.border_style in _BORDER_WIDTHS:
            formats.append(("cell", "border-style", "solid", None))
            formats.append(
                ("cell", "border-width", _BORDER_WIDTHS[params.border_style], None)
            )
        else:
            raise ValueError(
                f"Border style '{params.border_style}' must be 'none', 'thin' or 'medium'."
            )
        changes.append(f"Border style → {params.border_style}")
    if params.header_font_size:
        _check_font(params.header_font_size, None)
        formats.append(("header", "font-size", params.header_font_size, None))
        changes.append(f"Header font size → {params.header_font_size}")
    if params.header_font_color:
        formats.append(
            ("header", "color", _check_color(params.header_font_color), None)
        )
        changes.append(f"Header font color → {params.header_font_color}")
    if params.mark_transparency is not None:
        if not 0 <= params.mark_transparency <= 255:
            raise ValueError(
                f"Mark transparency {params.mark_transparency} must be between 0 and 255."
            )
        formats.append(
            ("mark", "mark-transparency", str(params.mark_transparency), None)
        )
        changes.append(f"Mark transparency → {params.mark_transparency}")
    if params.mark_border_color:
        formats.append(
            ("mark", "stroke-color", _check_color(params.mark_border_color), None)
        )
        changes.append(f"Mark border → {params.mark_border_color}")
    if params.row_band_color:
        color = _check_color(params.row_band_color)
        formats.extend(
            (element, "band-color", color, "rows")
            for element in ("pane", "header", "cell")
        )
        formats.append(("table", "band-size", "1", "rows"))
        changes.append(f"Row band color → {params.row_band_color}")
    return formats, changes


@mcp.tool(
    name="tableau_set_worksheet_format",
    description=(
        "Set worksheet visual formatting: background color, fonts, mark transparency, "
        "borders, row banding. Colors are #RRGGBB. Applies to the worksheet's table style."
    ),
)
async def tableau_set_worksheet_format(params: SetWorksheetFormatInput) -> str:
    """Format a worksheet.

    Returns:
        Markdown list of the changes, or a one-line message when nothing changed or on error.
    """
    try:
        try:
            formats, changes = _worksheet_formats(params)
        except ValueError as e:
            return f"Error: {e}"
        if not formats:
            return "No format changes specified."

        tree = _parse_workbook_for_edit(params.filepath)
        ws = None
        for w in tree.getroot().findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."
        table = ws.find("table")
        if table is None:
            return f"Error: Worksheet '{params.worksheet_name}' has no table."

        for element, attr, value, scope in formats:
            _set_format(_table_style_rule(table, element), attr, value, scope=scope)

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Formatted worksheet **{params.worksheet_name}**\n\n"
            + "\n".join(f"- {c}" for c in changes)
            + "\n\n"
            "**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
