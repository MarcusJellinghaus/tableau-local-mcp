"""MCP tool that applies a formatting theme to a workbook."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _check_color
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.palette_xml import (
    _color_field,
    _is_continuous,
    _palette_encoding,
    _sheets_coloured_by,
)
from tableau_local_mcp.replies import _also, _count, _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_order import _DASHBOARD_ORDER, _insert_in_order


class ApplyThemeInput(BaseModel):
    """Input for applying a comprehensive visual theme to worksheets and dashboards.

    This tool safely injects DTD-compliant style-rules into Tableau XML,
    handling backgrounds, text colors, borders, gridlines, row banding, and
    mark colors across all (or selected) worksheets.  It first *strips* any
    pre-existing background-color / band-color / color format attrs so they
    don't override the new theme.
    """

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    theme_name: str = Field(
        ..., description="Human-readable label for the theme (e.g. 'FinTech Dark')"
    )
    worksheet_names: list[str] | None = Field(
        default=None,
        description="Worksheets to style. If omitted, applies to ALL worksheets.",
    )
    dashboard_name: str | None = Field(
        default=None,
        description="Dashboard whose background and sheet title areas to colour.",
    )

    # -- Colours --
    background_color: str | None = Field(
        default=None,
        description=(
            "Sheet background, #RRGGBB or #AARRGGBB; with dashboard_name also its "
            "sheet title areas."
        ),
    )
    text_color: str | None = Field(
        default=None,
        description="Text colour of cells and labels; headers and titles too without header_font_color.",
    )
    header_font_color: str | None = Field(
        default=None,
        description="Header and title text colour.",
    )
    dashboard_background_color: str | None = Field(
        default=None,
        description="Dashboard background (needs dashboard_name).",
    )

    # -- Fonts --
    font_family: str | None = Field(
        default=None,
        description="Global font family (e.g. 'Tableau Bold', 'Inter').",
    )
    header_font_family: str | None = Field(
        default=None,
        description="Header-specific font family override.",
    )

    # -- Borders & gridlines --
    border_color: str | None = Field(
        default=None,
        description="Border/gridline colour, #RRGGBB or #AARRGGBB; '#00000000' hides it.",
    )
    hide_gridlines: bool = Field(
        default=False,
        description="If True, removes all gridlines / zeroline / dropline / refline / table-div strokes.",
    )

    # -- Row banding --
    row_band_color: str | None = Field(
        default=None,
        description="Alternating row band colour for crosstabs, #RRGGBB or #AARRGGBB (e.g. '#151828').",
    )

    # -- Mark colours --
    mark_color: str | None = Field(
        default=None,
        description="Default mark colour, #RRGGBB or #AARRGGBB (e.g. '#00D2D3').",
    )
    mark_palette: str | None = Field(
        default=None,
        description=(
            "Palette name (e.g. 'tableau10_0') for every targeted sheet with a colour "
            "field; for a text field it applies to every sheet coloured by it."
        ),
    )


def _dashboard_style(dash: etree._Element) -> etree._Element:
    """Find or create the dashboard's <style>, at its place (_DASHBOARD_ORDER).

    Returns:
        The dashboard's ``<style>`` child.
    """
    style = dash.find("style")
    if style is not None:
        return style
    return _insert_in_order(dash, "style", _DASHBOARD_ORDER)


def _style_rule(style: etree._Element, element: str) -> etree._Element:
    """Find or append the ``<style-rule>`` for ``element`` in a ``<style>``.

    Returns:
        The style rule.
    """
    rule = style.find(f"style-rule[@element='{element}']")
    if rule is None:
        rule = etree.SubElement(style, "style-rule", element=element)
    return rule


def _remove_format(style: etree._Element, element: str, attr: str) -> None:
    """Remove every ``attr`` format from the ``element`` rules of a ``<style>``.

    A rule left without children is removed too.
    """
    for rule in style.findall(f"style-rule[@element='{element}']"):
        for fmt in rule.findall(f"format[@attr='{attr}']"):
            rule.remove(fmt)
        if len(rule) == 0:
            style.remove(rule)


@mcp.tool(
    name="tableau_apply_theme",
    annotations=tool_labels(
        read_only=False,
        destructive=True,
        idempotent=True,
        title="Apply Corporate Theme",
    ),
)
async def tableau_apply_theme(params: ApplyThemeInput) -> str:
    """Apply a comprehensive visual theme across worksheets and dashboards.

    Performs a strict two-pass approach:
    1. **Purge** – removes all pre-existing background-color, band-color, and
       color format attrs from targeted style-rules so they don't override the
       new theme.
    2. **Inject** – writes fresh, DTD-compliant ``<format>`` tags under the
       correct ``<style-rule element='...'>`` elements.

    Only uses attribute values that Tableau's DTD accepts (no 'none', no
    'view-size', no 'font-color' – only 'color' for text).

    Returns:
        One line: the number of styled worksheets, the sheets mark_palette skipped
        for lack of a color encoding, and the untargeted sheets whose palette changes
        too, as they share a targeted sheet's non-continuous colour field.

    Raises:
        ToolFailure: If no theme property is given, a worksheet, the dashboard or a
            colour is not valid, or mark_palette has no sheet to go on; the message
            says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    # ── Helper: upsert a <format> inside a <style-rule> ──────────
    def _set_fmt(
        rule: etree._Element,
        attr: str,
        value: str,
        **extra: str,
    ) -> None:
        """Set a <format> tag, matching by attr + any extra qualifiers.

        Without a ``scope`` qualifier only an unscoped format matches, so a scoped
        one (one direction's grid lines, say) is never overwritten.
        """
        query = f"format[@attr='{attr}']"
        for k, v in extra.items():
            query += f"[@{k}='{v}']"
        fmt = next(
            (
                f
                for f in rule.findall(query)
                if "scope" in extra or f.get("scope") is None
            ),
            None,
        )
        if fmt is None:
            props: dict[str, str] = {"attr": attr, "value": value}
            props.update(extra)
            etree.SubElement(rule, "format", props)
        else:
            fmt.set("value", value)

    # ── Validate everything before the tree is touched ──────────
    all_ws = root.findall(".//worksheet")
    if params.worksheet_names:
        known = {ws.get("name") for ws in all_ws}
        unknown = [n for n in params.worksheet_names if n not in known]
        if unknown:
            raise ToolFailure(f"Worksheet(s) not found: {', '.join(unknown)}")
        target_ws = [ws for ws in all_ws if ws.get("name") in params.worksheet_names]
    else:
        target_ws = all_ws

    dash: etree._Element | None = None
    if params.dashboard_name:
        for d in root.findall(".//dashboard"):
            if d.get("name") == params.dashboard_name:
                dash = d
                break
        if dash is None:
            raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")
    if params.dashboard_background_color and dash is None:
        raise ToolFailure("dashboard_background_color needs dashboard_name.")

    settings = (
        params.background_color,
        params.text_color,
        params.header_font_color,
        params.dashboard_background_color,
        params.font_family,
        params.header_font_family,
        params.border_color,
        params.row_band_color,
        params.mark_color,
        params.mark_palette,
    )
    if not any(settings) and not params.hide_gridlines:
        raise ToolFailure("No theme properties were provided.")

    colors = (
        params.background_color,
        params.text_color,
        params.header_font_color,
        params.dashboard_background_color,
        params.border_color,
        params.row_band_color,
        params.mark_color,
    )
    for color in colors:
        if color:
            _check_color(color, alpha=True)

    palette_targets: list[tuple[etree._Element, str]] = []
    no_color_sheets: list[str] = []
    if params.mark_palette:
        for ws in target_ws:
            table = ws.find("table")
            field = _color_field(table) if table is not None else None
            if table is None or field is None:
                no_color_sheets.append(ws.get("name", "?"))
            else:
                palette_targets.append((table, field))
        if (
            not palette_targets
            and not any(settings[:-1])  # every setting but mark_palette
            and not params.hide_gridlines
        ):
            raise ToolFailure(
                "No targeted worksheet has a color encoding for mark_palette."
            )

    # ── PASS 1: Purge old color formats ──────────────────────────
    # band-size goes with band-color: left in place, a second identical call would
    # write the table's background after it and change the XML.
    purge_attrs = {"background-color", "band-color", "band-size", "color"}
    for ws in target_ws:
        table = ws.find("table")
        if table is None:
            continue
        style = table.find("style")
        if style is None:
            continue
        for rule in style.findall("style-rule"):
            for fmt in list(rule.findall("format")):
                if fmt.get("attr") in purge_attrs:
                    rule.remove(fmt)

    # ── PASS 2: Inject new styles ────────────────────────────────
    title_color = params.header_font_color or params.text_color
    for ws in target_ws:
        table = ws.find("table")
        if table is None:
            continue
        style = table.find("style")
        if style is None:
            # style sits between view and panes
            view = table.find("view")
            idx = list(table).index(view) + 1 if view is not None else 0
            style = etree.Element("style")
            table.insert(idx, style)

        def _get_rule(element: str, style: etree._Element = style) -> etree._Element:
            r = style.find(f"style-rule[@element='{element}']")
            if r is None:
                r = etree.SubElement(style, "style-rule", element=element)
            return r

        # 2a) Background colour on table (the sheet), pane, header, cell
        if params.background_color:
            bg = params.background_color
            for el in ("table", "pane", "header", "cell"):
                rule = _get_rule(el)
                _set_fmt(rule, "background-color", bg)
                if el in ("pane", "header", "cell"):
                    _set_fmt(rule, "background-color", bg, **{"data-class": "subtotal"})
                    _set_fmt(rule, "background-color", bg, **{"data-class": "total"})

        # 2b) Text colour
        if params.text_color:
            for el in ("cell", "pane", "label", "legend"):
                _set_fmt(_get_rule(el), "color", params.text_color)

        # 2c) Header text colour & font
        if title_color:
            for el in ("header", "title"):
                _set_fmt(_get_rule(el), "color", title_color)
        hf = params.header_font_family or params.font_family
        if hf:
            for el in ("header", "title"):
                _set_fmt(_get_rule(el), "font-family", hf)

        # 2d) Global font family
        if params.font_family:
            _set_fmt(_get_rule("worksheet"), "font-family", params.font_family)

        # 2e) Hide gridlines
        if params.hide_gridlines:
            for el in ("gridline", "zeroline", "dropline", "refline", "axis"):
                rule = _get_rule(el)
                _set_fmt(rule, "stroke-size", "0")
                _set_fmt(rule, "line-visibility", "off")
            td_rule = _get_rule("table-div")
            for scope in ("rows", "cols"):
                _set_fmt(td_rule, "stroke-size", "0", scope=scope)
                _set_fmt(td_rule, "line-visibility", "off", scope=scope)

        # 2f) Border colour
        if params.border_color:
            for el in ("cell", "header"):
                rule = _get_rule(el)
                _set_fmt(rule, "border-color", params.border_color)
                _set_fmt(rule, "border-style", "solid")

        # 2g) Row banding. The background as band colour hides Tableau's default
        # bands, which are near-white and make light text unreadable.
        band = params.row_band_color or params.background_color
        if band:
            for el in ("pane", "header", "cell"):
                _set_fmt(_get_rule(el), "band-color", band, scope="rows")
            _set_fmt(_get_rule("table"), "band-size", "1", scope="rows")

        # 2h) Mark colour
        if params.mark_color:
            _set_fmt(_get_rule("mark"), "mark-color", params.mark_color)

    # ── Mark palette (table mark style rule of colour-encoded sheets) ──
    untargeted: list[str] = []
    if params.mark_palette:
        targeted = {ws.get("name", "") for ws in target_ws}
        for table, field in palette_targets:
            if not _is_continuous(table, field):
                untargeted += [
                    name
                    for name in _sheets_coloured_by(root, field)
                    if name not in targeted and name not in untargeted
                ]
            _palette_encoding(root, table, field).set("palette", params.mark_palette)

    # ── Dashboard background and the sheets' title areas ─────────
    dash_bg = params.dashboard_background_color
    title_bg = params.background_color or dash_bg
    if dash is not None and title_bg:
        ds = _dashboard_style(dash)
        if dash_bg:
            _set_fmt(_style_rule(ds, "table"), "background-color", dash_bg)
            # Tableau ignores a background in the 'dashboard' rule
            _remove_format(ds, "dashboard", "background-color")
            if title_color:
                _set_fmt(_style_rule(ds, "dash-title"), "color", title_color)
            else:
                _remove_format(ds, "dash-title", "color")
        _set_fmt(_style_rule(ds, "dash-subtitle"), "background-color", title_bg)

    _store_workbook(params.filepath, tree)
    sheets = _count(len(target_ws), "worksheet") or "no worksheets"
    skipped = (
        f"Sheets without a color encoding: {', '.join(no_color_sheets)}."
        if no_color_sheets
        else ""
    )
    return _reply(
        f"Applied theme to {sheets}.",
        skipped,
        _also("changes the palette of", [f"'{name}'" for name in untargeted]),
    )
