"""MCP tools that format fields, axes and worksheets."""

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _check_color, _check_font
from tableau_local_mcp.field_columns import _editable_column
from tableau_local_mcp.field_refs import _check_prefix, _resolve_any_field
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _FIELD_NAMES_HINT, _reply
from tableau_local_mcp.sheet_lookup import _worksheet_named
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import (
    _GRID_DIRECTIONS,
    _GRID_HIDING,
    _hidden_gridlines,
)
from tableau_local_mcp.xml_helpers import (
    _find_datasource,
    _find_ws_datasource,
    _table_style_rule,
)


class ModifyFieldFormatInput(ToolInput):
    """Input for setting number/date format on a field."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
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


@mcp.tool(
    annotations=ToolAnnotations(
        title="Format a Field",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def modify_field_format(params: ModifyFieldFormatInput) -> str:
    """Set the default number or date format of a field in a datasource.

    Writes the field's default format, which every worksheet showing the
    field uses unless it sets its own format.
    Common format strings: '$#,##0', '0.0%', '#,##0.00', 'MM/DD/YYYY',
    '$#,##0.00', '0.0', '#,##0'.

    Args:
        params: Contains file_path, data_source_name, field_name, format_string.

    Returns:
        One-line confirmation naming the field.

    Raises:
        ToolFailure: If the field is not found in the datasource; the message says
            why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)

    target_col = _editable_column(ds, params.field_name, ignore_case=True)
    if target_col is None:
        raise ToolFailure(
            f"Field '{params.field_name}' not found in datasource '{ds_caption}'."
            f" {_FIELD_NAMES_HINT}"
        )

    # Tableau stores a field's default format as the column's
    # default-format attribute, the format string behind a leading '*'.
    target_col.set("default-format", f"*{params.format_string}")

    _store_workbook(params.file_path, tree)
    return _reply(f"Set format of '{params.field_name}'.")


def _find_worksheet(
    root: etree._Element, name: str, table_path: str
) -> tuple[etree._Element, etree._Element]:
    """Find a worksheet as ``_worksheet_named`` does, and its ``<table>``.

    Returns:
        The ``<worksheet>`` element and its ``<table>`` at ``table_path``.

    Raises:
        ToolFailure: If no worksheet has that name or it has no table; the message
            says why.
    """
    ws = _worksheet_named(root, name)
    table = ws.find(table_path)
    if table is None:
        raise ToolFailure(f"Worksheet '{ws.get('name')}' has no table.")
    return ws, table


class ModifyAxisInput(ToolInput):
    """Input for changing a worksheet's axes."""

    file_path: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    field_name: str | None = Field(
        default=None,
        description=(
            "Measure on Rows or Columns whose axis to set; needed for fixed_range_*. "
            "Else all axes."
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
    hide_gridlines: bool | None = Field(
        default=None,
        description="Hide gridlines: of field_name's direction, else all",
    )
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


def _remove_if_empty(rule: etree._Element) -> None:
    """Remove a style rule that has no children left."""
    parent = rule.getparent()
    if len(rule) == 0 and parent is not None:
        parent.remove(rule)


def _write_gridlines(table: etree._Element, hidden: set[str]) -> None:
    """Replace the gridline rule's hiding formats by the given set of directions.

    Tableau hides grid lines only with ``stroke-size='0'`` and
    ``line-visibility='off'`` in the ``gridline`` rule. Both directions give one
    unscoped pair, one direction a pair with its ``scope``, none no pair. Only
    hiding formats (unscoped, rows or cols) are removed first, so other formats,
    such as a user's ``stroke-size='2'``, stay; a rule left empty goes.
    """
    for rule in table.findall("style/style-rule[@element='gridline']"):
        for fmt in rule.findall("format"):
            hides = (fmt.get("attr"), fmt.get("value")) in _GRID_HIDING
            scope = fmt.get("scope")
            if hides and (scope is None or scope in _GRID_DIRECTIONS):
                rule.remove(fmt)
        _remove_if_empty(rule)
    if not hidden:
        return
    rule = _table_style_rule(table, "gridline")
    scopes: list[str | None] = [None]
    if not hidden >= {"rows", "cols"}:
        scopes = list(hidden)  # one direction
    for scope in scopes:
        _set_format(rule, "stroke-size", "0", scope=scope)
        _set_format(rule, "line-visibility", "off", scope=scope)


def _drop_old_axis_lines(table: etree._Element) -> None:
    """Remove axis line-visibility formats with no stroke-size of the same field and scope.

    Older versions hid grid lines with such a format, which Tableau ignores; the pair
    modify_workbook_format writes into the ``axis`` rule stays. A rule left empty goes.
    """
    for rule in table.findall("style/style-rule[@element='axis']"):
        sizes = {
            (fmt.get("field"), fmt.get("scope"))
            for fmt in rule.findall("format[@attr='stroke-size']")
        }
        for fmt in rule.findall("format[@attr='line-visibility']"):
            if (fmt.get("field"), fmt.get("scope")) not in sizes:
                rule.remove(fmt)
        _remove_if_empty(rule)


def _merge_end(new: float | None, old: str | None) -> float | None:
    """One end of an axis range: the new value if given, else the one already written.

    Returns:
        The value to write, or None when that end stays open.
    """
    if new is not None:
        return float(new)
    return float(old) if old is not None else None


@mcp.tool(
    description="Set axis title, subtitle, range, visibility, gridlines and tick marks.",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def modify_axis(params: ModifyAxisInput) -> str:
    """Change a worksheet's axes.

    Returns:
        One-line confirmation naming the field, or all axes without one, and the
        worksheet.

    Raises:
        ToolFailure: If nothing is to change, field_name is empty, or the tick
            colour, worksheet, field or range is not valid; the message says why.
    """
    # An empty name must not count as left out, which means all axes
    if params.field_name is not None and not params.field_name.strip():
        raise ToolFailure(
            "field_name is empty. Name a measure, or leave it out for all axes."
        )
    if params.tick_color:
        _check_color(params.tick_color)
    formats: list[tuple[str, str]] = []
    if params.title is not None:
        formats.append(("title", params.title))
    if params.subtitle is not None:
        formats.append(("subtitle", params.subtitle))
        formats.append(("auto-subtitle", "false"))
    if params.hide_axis is not None:
        formats.append(("display", "false" if params.hide_axis else "true"))
    if params.tick_color:
        formats.append(("tick-color", params.tick_color))

    has_range = params.fixed_range_min is not None or params.fixed_range_max is not None
    if not formats and not has_range and params.hide_gridlines is None:
        raise ToolFailure("No axis changes specified.")

    # Check everything before touching the tree, so an invalid request
    # fails the call without writing any format or range.
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    ws, table = _find_worksheet(root, params.worksheet_name, ".//table")
    params.worksheet_name = ws.get("name", "")

    if has_range and not params.field_name:
        raise ToolFailure("fixed_range_min / fixed_range_max require field_name.")

    field_ref: str | None = None
    field_type = ""
    scope: str | None = None
    if params.field_name:
        ds, _ = _find_ws_datasource(root, ws)
        # Any datasource of the workbook: a sheet may blend two
        target, info = _resolve_any_field(root, params.field_name, ds)
        if target.get("name") == "Parameters":
            raise ToolFailure(
                f"{params.field_name} is a parameter, not a field of the sheet."
            )
        if info is None:
            raise ToolFailure(
                f"Field '{params.field_name}' not found in datasource."
                f" {_FIELD_NAMES_HINT}"
            )
        _check_prefix(params.field_name, info["prefix"])
        if info["column_elem"].get("role") != "measure":
            raise ToolFailure(
                f"Field '{params.field_name}' is not a measure, so it has no axis."
            )
        field_ref = info["qualified_ref"]
        field_type = info["ci_type"]
        scope = _shelf_scope(table, info["qualified_ref"])
        if scope is None:
            raise ToolFailure(
                f"Field '{params.field_name}' is on neither Rows nor "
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
        if range_min is not None and range_max is not None and range_min >= range_max:
            raise ToolFailure(
                f"Range min ({range_min}) must be below range max ({range_max})."
            )

    if formats:
        rule = _table_style_rule(table, "axis")
        for attr, value in formats:
            _set_format(rule, attr, value, field_ref, scope)

    if has_range and field_ref is not None and scope is not None:
        if encoding is None:
            encoding = etree.SubElement(
                _table_style_rule(table, "axis"), "encoding", attr="space"
            )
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

    if params.hide_gridlines is not None:
        hidden = _hidden_gridlines(table)
        if scope is None:
            hidden = {"rows", "cols"} if params.hide_gridlines else set()
        elif params.hide_gridlines:
            hidden.add(scope)
        else:
            hidden.discard(scope)
        _write_gridlines(table, hidden)
        _drop_old_axis_lines(table)

    _store_workbook(params.file_path, tree)
    if params.field_name:
        return _reply(
            f"Set axis of '{params.field_name}' on '{params.worksheet_name}'."
        )
    return _reply(f"Set axes on '{params.worksheet_name}'.")


class ModifyWorksheetFormatInput(ToolInput):
    """Input for formatting a worksheet."""

    file_path: WorkbookPath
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
    mark_opacity: int | None = Field(
        default=None, description="Mark opacity 0-255 (255=opaque)"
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
    params: ModifyWorksheetFormatInput,
) -> list[_Format]:
    """Check the given options and turn them into <table><style> formats.

    An empty option counts as not given.

    Returns:
        The formats to write.

    Raises:
        ToolFailure: If a colour is not #RRGGBB, a font size is not a whole number
            above 0, border_style is not none / thin / medium or mark_opacity is
            outside 0-255.
    """
    formats: list[_Format] = []
    if params.background_color:
        formats.append(
            (
                "table",
                "background-color",
                _check_color(params.background_color),
                None,
            )
        )
    if params.font_name:
        formats.append(("cell", "font-family", params.font_name, None))
    if params.font_size:
        _check_font(params.font_size, None)
        formats.append(("cell", "font-size", params.font_size, None))
    if params.font_color:
        formats.append(("cell", "color", _check_color(params.font_color), None))
    if params.border_color:
        formats.append(
            ("cell", "border-color", _check_color(params.border_color), None)
        )
    if params.border_style:
        if params.border_style == "none":
            formats.append(("cell", "border-style", "none", None))
        elif params.border_style in _BORDER_WIDTHS:
            formats.append(("cell", "border-style", "solid", None))
            formats.append(
                ("cell", "border-width", _BORDER_WIDTHS[params.border_style], None)
            )
        else:
            raise ToolFailure(
                f"Border style '{params.border_style}' must be 'none', 'thin' or 'medium'."
            )
    if params.header_font_size:
        _check_font(params.header_font_size, None)
        formats.append(("header", "font-size", params.header_font_size, None))
    if params.header_font_color:
        formats.append(
            ("header", "color", _check_color(params.header_font_color), None)
        )
    if params.mark_opacity is not None:
        if not 0 <= params.mark_opacity <= 255:
            raise ToolFailure(
                f"Mark opacity {params.mark_opacity} must be between 0 and 255."
            )
        formats.append(("mark", "mark-transparency", str(params.mark_opacity), None))
    if params.mark_border_color:
        formats.append(
            ("mark", "stroke-color", _check_color(params.mark_border_color), None)
        )
    if params.row_band_color:
        color = _check_color(params.row_band_color)
        formats.extend(
            (element, "band-color", color, "rows")
            for element in ("pane", "header", "cell")
        )
        formats.append(("table", "band-size", "1", "rows"))
    return formats


def _drop_worksheet_background(table: etree._Element) -> None:
    """Remove ``background-color`` from the sheet's ``worksheet`` rule.

    Tableau ignores a background there and shows the one of the ``table`` rule, so an
    old entry would only mislead a reader. The rule's other formats stay; a rule left
    empty goes.
    """
    for rule in table.findall("style/style-rule[@element='worksheet']"):
        for fmt in rule.findall("format[@attr='background-color']"):
            rule.remove(fmt)
        _remove_if_empty(rule)


@mcp.tool(
    description=(
        "Set worksheet visual formatting: background color, fonts, mark opacity, "
        "borders, row banding. Colors are #RRGGBB. Applies to the worksheet's table style."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def modify_worksheet_format(params: ModifyWorksheetFormatInput) -> str:
    """Format a worksheet.

    Returns:
        One-line confirmation naming the worksheet.

    Raises:
        ToolFailure: If nothing is to change or the worksheet is not found; the
            message says why.
    """
    formats = _worksheet_formats(params)
    if not formats:
        raise ToolFailure("No format changes specified.")

    tree = _parse_workbook_for_edit(params.file_path)
    ws, table = _find_worksheet(tree.getroot(), params.worksheet_name, "table")
    params.worksheet_name = ws.get("name", "")

    if params.background_color:
        _drop_worksheet_background(table)
    for element, attr, value, scope in formats:
        _set_format(_table_style_rule(table, element), attr, value, scope=scope)

    _store_workbook(params.file_path, tree)
    return _reply(f"Set format of '{params.worksheet_name}'.")
