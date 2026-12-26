"""MCP tool that applies a formatting theme to a workbook."""

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_xml import _check_color
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import _color_field, _palette_encoding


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
        description="Dashboard whose background should be set. If omitted, skipped.",
    )

    # -- Colours --
    background_color: str | None = Field(
        default=None,
        description="Worksheet/pane/cell background, #RRGGBB or #AARRGGBB (e.g. '#0B0D17'). Use #AARRGGBB for transparency.",
    )
    text_color: str | None = Field(
        default=None,
        description="Default text colour for data cells/labels, #RRGGBB or #AARRGGBB (e.g. '#CCCCCC').",
    )
    header_font_color: str | None = Field(
        default=None,
        description="Header text colour, #RRGGBB or #AARRGGBB (e.g. '#FFFFFF').",
    )
    dashboard_background_color: str | None = Field(
        default=None,
        description="Dashboard outer background, #RRGGBB or #AARRGGBB (e.g. '#15151A').",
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
            "Colour palette name (e.g. 'tableau10_0'), applied to every targeted "
            "worksheet that has a colour encoding."
        ),
    )


@mcp.tool(
    name="tableau_apply_theme",
    annotations=ToolAnnotations(title="Apply Corporate Theme", readOnlyHint=False),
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
        Markdown summary of the applied theme, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()
        changes: list[str] = []

        # ── Helper: upsert a <format> inside a <style-rule> ──────────
        def _set_fmt(
            rule: etree._Element,
            attr: str,
            value: str,
            **extra: str,
        ) -> None:
            """Set a <format> tag, matching by attr + any extra qualifiers."""
            query = f"format[@attr='{attr}']"
            for k, v in extra.items():
                query += f"[@{k}='{v}']"
            fmt = rule.find(query)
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
                return f"Error: Worksheet(s) not found: {', '.join(unknown)}"
            target_ws = [
                ws for ws in all_ws if ws.get("name") in params.worksheet_names
            ]
        else:
            target_ws = all_ws

        dash: etree._Element | None = None
        if params.dashboard_name:
            for d in root.findall(".//dashboard"):
                if d.get("name") == params.dashboard_name:
                    dash = d
                    break
            if dash is None:
                return f"Error: Dashboard '{params.dashboard_name}' not found."
        if params.dashboard_background_color and dash is None:
            return "Error: dashboard_background_color needs dashboard_name."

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
            return "No theme properties were provided."

        colors = (
            params.background_color,
            params.text_color,
            params.header_font_color,
            params.dashboard_background_color,
            params.border_color,
            params.row_band_color,
            params.mark_color,
        )
        try:
            for color in colors:
                if color:
                    _check_color(color, alpha=True)
        except (ValueError, ToolFailure) as e:
            return f"Error: {e}"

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
                return (
                    "Error: No targeted worksheet has a color encoding for "
                    "mark_palette."
                )

        ws_names_str = ", ".join(ws.get("name", "?") for ws in target_ws)

        # ── PASS 1: Purge old color formats ──────────────────────────
        purge_attrs = {"background-color", "band-color", "color"}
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

            def _get_rule(
                element: str, style: etree._Element = style
            ) -> etree._Element:
                r = style.find(f"style-rule[@element='{element}']")
                if r is None:
                    r = etree.SubElement(style, "style-rule", element=element)
                return r

            # 2a) Background colour on worksheet, pane, header, cell
            if params.background_color:
                bg = params.background_color
                for el in ("worksheet", "pane", "header", "cell"):
                    rule = _get_rule(el)
                    _set_fmt(rule, "background-color", bg)
                    if el in ("pane", "header", "cell"):
                        _set_fmt(
                            rule, "background-color", bg, **{"data-class": "subtotal"}
                        )
                        _set_fmt(
                            rule, "background-color", bg, **{"data-class": "total"}
                        )

            # 2b) Text colour
            if params.text_color:
                for el in ("cell", "pane", "label", "legend"):
                    _set_fmt(_get_rule(el), "color", params.text_color)

            # 2c) Header text colour & font
            if params.header_font_color:
                for el in ("header", "title"):
                    _set_fmt(_get_rule(el), "color", params.header_font_color)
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

            # 2g) Row banding
            if params.row_band_color:
                for el in ("pane", "header", "cell"):
                    _set_fmt(
                        _get_rule(el), "band-color", params.row_band_color, scope="rows"
                    )
                _set_fmt(_get_rule("table"), "band-size", "1", scope="rows")

            # 2h) Mark colour
            if params.mark_color:
                _set_fmt(_get_rule("mark"), "mark-color", params.mark_color)

        # ── Mark palette (table mark style rule of colour-encoded sheets) ──
        if params.mark_palette:
            for table, field in palette_targets:
                _palette_encoding(table, field).set("palette", params.mark_palette)
            changes.append(f"Mark Palette → {params.mark_palette}")
            if no_color_sheets:
                changes.append(
                    "Sheets without a color encoding: " + ", ".join(no_color_sheets)
                )

        # ── Dashboard background ─────────────────────────────────────
        if params.dashboard_background_color and dash is not None:
            ds = dash.find("style")
            if ds is None:
                # <style> follows <layout-options> or, in its place,
                # <repository-location> in the schema
                before = next(
                    (
                        child
                        for child in dash
                        if child.tag in ("layout-options", "repository-location")
                    ),
                    None,
                )
                idx = dash.index(before) + 1 if before is not None else 0
                ds = etree.Element("style")
                dash.insert(idx, ds)
            dr = ds.find("style-rule[@element='dashboard']")
            if dr is None:
                dr = etree.SubElement(ds, "style-rule", element="dashboard")
            _set_fmt(dr, "background-color", params.dashboard_background_color)
            changes.append(f"Dashboard BG → {params.dashboard_background_color}")

        # ── Build change report ──────────────────────────────────────
        if params.background_color:
            changes.append(f"Background → {params.background_color}")
        if params.text_color:
            changes.append(f"Text → {params.text_color}")
        if params.header_font_color:
            changes.append(f"Header Text → {params.header_font_color}")
        if params.header_font_family:
            changes.append(f"Header Font → {params.header_font_family}")
        if params.font_family:
            changes.append(f"Font → {params.font_family}")
        if params.hide_gridlines:
            changes.append("Gridlines → hidden")
        if params.border_color:
            changes.append(f"Borders → {params.border_color}")
        if params.row_band_color:
            changes.append(f"Row Band → {params.row_band_color}")
        if params.mark_color:
            changes.append(f"Mark Colour → {params.mark_color}")

        _store_workbook(params.filepath, tree)
        return (
            f"Successfully applied theme **{params.theme_name}** "
            f"to {len(target_ws)} worksheet(s): {ws_names_str}\n\n"
            + "\n".join(f"- {c}" for c in changes)
            + "\n\n"
            "**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error applying theme: {type(e).__name__}: {e}"
