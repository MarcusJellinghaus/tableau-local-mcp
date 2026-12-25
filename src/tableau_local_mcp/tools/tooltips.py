# mypy: ignore-errors
# ruff: noqa: D102, DOC201, UP045
"""MCP tools for worksheet tooltips."""

import os
from typing import Optional

from lxml import etree
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.workbook_io import _parse_workbook


class ListTooltipsInput(BaseModel):
    """Input for listing all tooltips in a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: Optional[str] = Field(
        default=None,
        description="Optional: show tooltip for a specific worksheet only.",
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


def _extract_tooltip_text(elem: etree._Element) -> str:
    """Recursively extract text from a formatted-text or run element."""
    parts = []
    if elem.text:
        parts.append(elem.text)
    for child in elem:
        parts.append(_extract_tooltip_text(child))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts)


@mcp.tool(
    name="tableau_list_tooltips",
    annotations={
        "title": "List All Worksheet Tooltips",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def tableau_list_tooltips(params: ListTooltipsInput) -> str:
    """Extract and display tooltip configurations for all worksheets.

    Shows the tooltip text content for each worksheet, including field
    references (e.g., <[Sales]>), HTML formatting, and whether the tooltip
    is customized or uses Tableau's default (automatic) tooltip.

    Also detects Viz in Tooltip configurations where a worksheet is
    embedded inside another worksheet's tooltip.

    Args:
        params: Contains filepath and optional worksheet_name.

    Returns:
        str: Markdown-formatted list of all tooltips.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()
        lines = [f"# Tooltips in `{os.path.basename(params.filepath)}`\n"]

        worksheets = root.findall(".//worksheet")
        if params.worksheet_name:
            worksheets = [
                ws
                for ws in worksheets
                if ws.get("name", "").lower() == params.worksheet_name.lower()
            ]
            if not worksheets:
                available = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
                return f"Worksheet '{params.worksheet_name}' not found. Available: {', '.join(available)}"

        for ws in worksheets:
            ws_name = ws.get("name", "unnamed")
            lines.append(f"## {ws_name}\n")

            # Look for customized-tooltip in multiple locations
            tooltip_found = False

            # Path 1: <table><pane><customized-tooltip>
            for ct in ws.findall(".//customized-tooltip"):
                tooltip_found = True
                formatted = ct.find("formatted-text")
                if formatted is not None:
                    text = _extract_tooltip_text(formatted)
                    if text.strip():
                        lines.append(
                            f"**Customized tooltip:**\n```\n{text.strip()}\n```\n"
                        )
                    else:
                        lines.append("**Customized tooltip:** _(empty)_\n")

                    # Check for Viz in Tooltip references
                    for run in formatted.findall(".//run"):
                        viz_ref = run.get("vizref", "")
                        if viz_ref:
                            lines.append(
                                f"**Viz in Tooltip:** Embeds worksheet `{viz_ref}`\n"
                            )
                else:
                    lines.append("**Customized tooltip:** _(no formatted text)_\n")
                break  # Only first customized-tooltip per worksheet

            # Path 2: Check tooltip encoding attributes
            if not tooltip_found:
                for enc in ws.findall(".//tooltip"):
                    formatted = enc.find("formatted-text")
                    if formatted is not None:
                        text = _extract_tooltip_text(formatted)
                        if text.strip():
                            tooltip_found = True
                            lines.append(
                                f"**Tooltip encoding:**\n```\n{text.strip()}\n```\n"
                            )
                        break

            # Path 3: Check for tooltip style attributes
            if not tooltip_found:
                table = ws.find(".//table")
                if table is not None:
                    # Check if tooltip is responsive/auto
                    tooltip_style = None
                    for style in ws.findall(".//style-rule"):
                        element = style.get("element", "")
                        if "tooltip" in element.lower():
                            tooltip_style = element
                            break

                    if tooltip_style:
                        lines.append(
                            f"**Tooltip style:** `{tooltip_style}` (default/automatic)\n"
                        )
                    else:
                        lines.append(
                            "**Default tooltip** _(automatic — Tableau generates from visible fields)_\n"
                        )
                else:
                    lines.append("**No table/view** _(tooltip not applicable)_\n")

        return "\n".join(lines)

    except Exception as e:
        return f"Error listing tooltips: {type(e).__name__}: {e}"
