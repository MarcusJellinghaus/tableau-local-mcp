# mypy: ignore-errors
# ruff: noqa: D102
"""MCP tools for workbook actions."""

import os

from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.workbook_io import _parse_workbook


class ListActionsInput(BaseModel):
    """Input for listing all workbook actions."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


@mcp.tool(
    name="tableau_list_actions",
    annotations={
        "title": "List All Dashboard Actions",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
async def tableau_list_actions(params: ListActionsInput) -> str:
    """List all actions in a Tableau workbook with full details.

    Shows filter actions, highlight actions, URL actions, go-to-sheet actions,
    and parameter actions. For each action displays: name, type, activation
    (hover/select/menu), source and target worksheets/dashboards, and field
    mappings or URL templates.

    Args:
        params: Contains filepath to the workbook.

    Returns:
        str: Markdown-formatted list of all actions with details.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()
        lines = [f"# Actions in `{os.path.basename(params.filepath)}`\n"]

        all_actions = root.findall(".//action")
        if not all_actions:
            return "No actions found in this workbook."

        for i, action in enumerate(all_actions, 1):
            name = action.get("caption", action.get("name", f"Action {i}"))
            action_type = action.get("type-v2", action.get("type", "unknown"))

            type_map = {
                "filter": "Filter",
                "highlight": "Highlight",
                "url": "URL",
                "viz": "Go to Sheet",
                "parameter": "Change Parameter",
            }
            readable_type = type_map.get(action_type.lower(), action_type)

            lines.append(f"## {i}. {name}")
            lines.append(f"**Type:** {readable_type}")

            activation = action.get("activation", "")
            act_map = {
                "on-select": "On Select",
                "on-hover": "On Hover",
                "on-menu": "On Menu",
            }
            if activation:
                lines.append(f"**Activation:** {act_map.get(activation, activation)}")

            sources = action.findall(".//source")
            if sources:
                src_list = []
                for s in sources:
                    ws = s.get("worksheet", "")
                    db = s.get("dashboard", "")
                    if ws:
                        src_list.append(ws)
                    elif db:
                        src_list.append(f"[Dashboard] {db}")
                if src_list:
                    lines.append(f"**Source:** {', '.join(src_list)}")

            targets = action.findall(".//target")
            if targets:
                tgt_list = []
                for t in targets:
                    ws = t.get("worksheet", "")
                    db = t.get("dashboard", "")
                    if ws:
                        tgt_list.append(ws)
                    elif db:
                        tgt_list.append(f"[Dashboard] {db}")
                if tgt_list:
                    lines.append(f"**Target:** {', '.join(tgt_list)}")

            field_maps = action.findall(".//link")
            if field_maps:
                lines.append("**Field Mappings:**")
                for fm in field_maps:
                    src_field = fm.get("srcfield", fm.get("source", "?"))
                    dst_field = fm.get("dstfield", fm.get("target", "?"))
                    lines.append(f"  - `{src_field}` → `{dst_field}`")

            command = action.find("command")
            if command is not None:
                url = command.get("command", "")
                if url:
                    lines.append(f"**URL:** `{url}`")

            clearing = action.get("clearing", "")
            if clearing:
                clear_map = {
                    "SA_CLEAR_ON_NEW": "Clear on new selection",
                    "SA_KEEP": "Keep selection",
                    "SA_CLEAR": "Clear all",
                }
                lines.append(f"**Clearing:** {clear_map.get(clearing, clearing)}")

            lines.append("")

        lines.append(f"**Total actions:** {len(all_actions)}")
        return "\n".join(lines)

    except Exception as e:
        return f"Error listing actions: {type(e).__name__}: {e}"
