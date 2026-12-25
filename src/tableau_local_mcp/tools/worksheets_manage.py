"""MCP tools that list, rename, remove, title and size worksheets."""

import os

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.workbook_io import _parse_workbook, _parse_workbook_for_edit


class ListWorksheetsInput(BaseModel):
    """Input for listing a workbook's worksheets."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )


@mcp.tool(
    name="tableau_list_worksheets",
    description="List all worksheets in a workbook with basic info (name, mark type, datasource).",
)
async def tableau_list_worksheets(params: ListWorksheetsInput) -> str:
    """List the worksheets with their mark type and datasource.

    Returns:
        Markdown result, or an error message.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()

        worksheets = root.findall(".//worksheet")
        if not worksheets:
            return "No worksheets found."

        lines = [f"**Worksheets ({len(worksheets)}):**\n"]
        for ws in worksheets:
            name = ws.get("name", "?")
            mark = "?"
            for pane in ws.findall(".//pane"):
                mark_el = pane.find("mark")
                if mark_el is not None:
                    mark = mark_el.get("class", "Automatic")
                    break
            ds_deps = ws.findall(".//datasource-dependencies")
            ds_name = ds_deps[0].get("datasource", "?") if ds_deps else "?"
            lines.append(f"- **{name}** (mark: {mark}, ds: {ds_name})")

        return "\n".join(lines)
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class RenameWorksheetInput(BaseModel):
    """Input for renaming a worksheet."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    old_name: str = Field(
        ..., description="Current name of the worksheet", min_length=1
    )
    new_name: str = Field(
        ..., description="New name for the worksheet", min_length=1, max_length=200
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
    name="tableau_rename_worksheet",
    annotations=ToolAnnotations(
        title="Rename a Worksheet",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_rename_worksheet(params: RenameWorksheetInput) -> str:
    """Rename a worksheet and update all references throughout the workbook.

    Updates the worksheet name and finds all places that reference it:
    dashboard zones, actions (source/target), and window elements. This
    ensures the workbook remains consistent after the rename.

    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath, old_name, and new_name.

    Returns:
        str: Confirmation with count of updated references.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()
        old_name = params.old_name
        new_name = params.new_name

        target_ws = None
        for ws in root.findall(".//worksheet"):
            if ws.get("name", "") == old_name:
                target_ws = ws
                break
        if target_ws is None:
            for ws in root.findall(".//worksheet"):
                if ws.get("name", "").lower() == old_name.lower():
                    target_ws = ws
                    old_name = ws.get("name", "")
                    break
        if target_ws is None:
            available = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
            return (
                f"Worksheet '{old_name}' not found. Available: {', '.join(available)}"
            )

        for ws in root.findall(".//worksheet"):
            if ws.get("name", "").lower() == new_name.lower() and ws is not target_ws:
                return f"Error: A worksheet named '{new_name}' already exists."

        ref_count = 0

        target_ws.set("name", new_name)
        ref_count += 1

        for zone in root.findall(".//zone"):
            if zone.get("name") == old_name:
                zone.set("name", new_name)
                ref_count += 1
            if zone.get("param") == old_name:
                zone.set("param", new_name)
                ref_count += 1

        for action in root.findall(".//action"):
            for source in action.findall(".//source"):
                if source.get("worksheet") == old_name:
                    source.set("worksheet", new_name)
                    ref_count += 1
            for target in action.findall(".//target"):
                if target.get("worksheet") == old_name:
                    target.set("worksheet", new_name)
                    ref_count += 1

        for window in root.findall(".//window"):
            if window.get("name") == old_name:
                window.set("name", new_name)
                ref_count += 1
            for viewpoint in window.findall(".//viewpoint"):
                if viewpoint.get("name") == old_name:
                    viewpoint.set("name", new_name)
                    ref_count += 1

        _workbook_cache[os.path.expanduser(params.filepath)] = tree

        return (
            f"Successfully renamed worksheet '{old_name}' → '{new_name}'.\n\n"
            f"**Updated {ref_count} references** across the workbook "
            f"(worksheet element, dashboard zones, actions, windows).\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )

    except Exception as e:
        return f"Error renaming worksheet: {type(e).__name__}: {e}"


class RemoveWorksheetInput(BaseModel):
    """Input for removing a worksheet."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(
        ..., description="Name of the worksheet to remove", min_length=1
    )


@mcp.tool(
    name="tableau_remove_worksheet",
    description="Remove a worksheet and clean up all references (dashboard zones, actions, windows).",
)
async def tableau_remove_worksheet(params: RemoveWorksheetInput) -> str:
    """Remove a worksheet and the references to it.

    Returns:
        Markdown result, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        # Find the worksheet
        ws_elem = None
        for ws in root.findall(".//worksheet"):
            if ws.get("name") == params.worksheet_name:
                ws_elem = ws
                break

        if ws_elem is None:
            avail = [ws.get("name") for ws in root.findall(".//worksheet")]
            return f"Error: Worksheet '{params.worksheet_name}' not found.\nAvailable: {', '.join(avail)}"  # type: ignore[arg-type]  # a fallback name would change behaviour

        removed_refs = []

        # 1. Remove the worksheet element itself
        ws_parent = ws_elem.getparent()
        if ws_parent is not None:
            ws_parent.remove(ws_elem)
            removed_refs.append("worksheet element")

        # 2. Remove window entry
        for win in root.findall(".//window"):
            if win.get("name") == params.worksheet_name:
                parent = win.getparent()
                if parent is not None:
                    parent.remove(win)
                removed_refs.append("window entry")
                break

        # 3. Remove dashboard zones referencing this worksheet
        zone_count = 0
        for zone in root.findall(".//zone"):
            if zone.get("name") == params.worksheet_name:
                parent = zone.getparent()
                if parent is not None:
                    parent.remove(zone)
                    zone_count += 1
        if zone_count:
            removed_refs.append(f"{zone_count} dashboard zone(s)")

        # 4. Remove viewpoints referencing this worksheet
        vp_count = 0
        for vp in root.findall(".//viewpoint"):
            if vp.get("name") == params.worksheet_name:
                parent = vp.getparent()
                if parent is not None:
                    parent.remove(vp)
                vp_count += 1
        if vp_count:
            removed_refs.append(f"{vp_count} viewpoint(s)")

        # 5. Clean up actions referencing this worksheet
        action_count = 0
        for action in root.findall(".//action"):
            sources = action.findall(".//source")
            targets = action.findall(".//target")

            remove_action = False
            for s in sources:
                if s.get("worksheet") == params.worksheet_name:
                    remove_action = True
                    break
            for t in targets:
                if t.get("worksheet") == params.worksheet_name:
                    remove_action = True
                    break

            if remove_action:
                parent = action.getparent()
                if parent is not None:
                    parent.remove(action)
                action_count += 1
        if action_count:
            removed_refs.append(f"{action_count} action(s)")

        _workbook_cache[os.path.expanduser(params.filepath)] = tree

        return (
            f"✅ Removed worksheet **{params.worksheet_name}**\n\n"
            f"**Cleaned up:** {', '.join(removed_refs)}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetWorksheetTitleInput(BaseModel):
    """Input for setting or hiding a worksheet title."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    title_text: str = Field(
        ...,
        description="Title text. Use <field> placeholders for dynamic fields (e.g., '<Sheet Name>').",
    )
    font_name: str | None = Field(
        default=None, description="Font name (e.g., 'Tableau Semibold')"
    )
    font_size: str | None = Field(default=None, description="Font size (e.g., '15')")
    font_color: str | None = Field(
        default=None, description="Font color hex (e.g., '#333333')"
    )
    hide_title: bool | None = Field(
        default=None, description="Set True to hide the title entirely"
    )


@mcp.tool(
    name="tableau_set_worksheet_title",
    description="Set or hide a worksheet title with formatted text, font, size, and color.",
)
async def tableau_set_worksheet_title(params: SetWorksheetTitleInput) -> str:
    """Set or hide a worksheet title.

    Returns:
        Markdown result, or an error message.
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

        table = ws.find(".//table")
        if table is None:
            return "Error: No table element."

        view = table.find("view")
        if view is None:
            view = etree.SubElement(table, "view")

        if params.hide_title:
            # Set title to hidden
            title_el = ws.find("title")
            if title_el is not None:
                ws.remove(title_el)
            # Use style-rule to hide
            style = ws.find("style")
            if style is None:
                style = etree.SubElement(ws, "style")
            for rule in style.findall("style-rule"):
                if rule.get("element") == "title":
                    style.remove(rule)
            rule = etree.SubElement(style, "style-rule")
            rule.set("element", "title")
            fmt = etree.SubElement(rule, "format")
            fmt.set("attr", "display")
            fmt.set("value", "false")
            _workbook_cache[os.path.expanduser(params.filepath)] = tree
            return (
                f"✅ Hidden title on **{params.worksheet_name}**\n\n"
                f"**Important:** Call `tableau_save_workbook` to persist."
            )

        # Set title
        title_el = ws.find("title")
        if title_el is None:
            title_el = etree.SubElement(ws, "title")
        # Clear existing content
        for child in list(title_el):
            title_el.remove(child)

        ft = etree.SubElement(title_el, "formatted-text")
        run = etree.SubElement(ft, "run")
        if params.font_name:
            run.set("fontname", params.font_name)
        if params.font_size:
            run.set("fontsize", params.font_size)
        if params.font_color:
            run.set("fontcolor", params.font_color)
        run.text = params.title_text

        # Make sure title is visible
        style = ws.find("style")
        if style is not None:
            for rule in style.findall("style-rule"):
                if rule.get("element") == "title":
                    for fmt in rule.findall("format"):
                        if fmt.get("attr") == "display" and fmt.get("value") == "false":
                            rule.remove(fmt)

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f'✅ Set title on **{params.worksheet_name}**: "{params.title_text}"\n\n'
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetWorksheetSizeInput(BaseModel):
    """Input for setting a worksheet's size mode."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    fit: str = Field(
        default="standard",
        description="Size mode: 'standard', 'fit-width', 'fit-height', 'entire-view', 'fixed'",
    )
    width: int | None = Field(default=None, description="Width in pixels (for fixed)")
    height: int | None = Field(default=None, description="Height in pixels (for fixed)")


@mcp.tool(
    name="tableau_set_worksheet_size",
    description="Set the worksheet size/fit mode: standard, fit-width, fit-height, entire-view, or fixed dimensions.",
)
async def tableau_set_worksheet_size(params: SetWorksheetSizeInput) -> str:
    """Set a worksheet's size mode.

    Returns:
        Markdown result, or an error message.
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

        table = ws.find(".//table")
        if table is None:
            return "Error: No table element."

        view = table.find("view")
        if view is None:
            view = etree.SubElement(table, "view")

        fit_map = {
            "standard": "normal",
            "fit-width": "fit-width",
            "fit-height": "fit-height",
            "entire-view": "entire-view",
            "fixed": "fixed",
        }
        fit_val = fit_map.get(params.fit.lower())
        if not fit_val:
            return f"Error: Invalid fit. Use: {', '.join(fit_map.keys())}"

        view.set("fit", fit_val)
        if params.fit.lower() == "fixed":
            if params.width:
                view.set("width", str(params.width))
            if params.height:
                view.set("height", str(params.height))

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"✅ Set size mode on **{params.worksheet_name}** → **{params.fit}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
