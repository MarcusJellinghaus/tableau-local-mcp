"""MCP tool that rebuilds a dashboard's zones from a nested layout tree."""

from typing import Any

from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_build import _build_layout
from tableau_local_mcp.dashboard_layout_xml import _format_zone_block, _read_dashboard
from tableau_local_mcp.dashboard_xml import (
    _dashboard_zones,
    _edge_notes,
    _find_dashboard,
)
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import _apply_hidden_titles


class BuildLayoutTreeInput(BaseModel):
    """Input for building a hierarchical dashboard layout tree."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    dashboard_name: str = Field(
        ..., description="Name of the dashboard to rebuild", min_length=1
    )
    layout_tree: dict[Any, Any] = Field(
        ...,
        description=(
            "Root container as a dict. Node types: 'vert' / 'horz' (with 'children'),"
            " 'worksheet' ('name'), 'filter' ('worksheet' and 'field'; the worksheet"
            " must filter on the field), 'text' ('text'), 'blank'. Optional x/y"
            " (0–100000) and w/h (1–100000): without them the root fills the"
            " dashboard and children split their parent evenly. Example: {'type':"
            " 'vert', 'children': [{'type': 'worksheet', 'name': 'Sales'},"
            " {'type': 'filter', 'worksheet': 'Sales', 'field': 'Region'}]}"
        ),
    )


@mcp.tool(
    name="tableau_build_layout_tree",
    annotations=tool_labels(
        read_only=False,
        destructive=True,
        idempotent=True,
        title="Build Hierarchical Layout Tree",
    ),
)
async def tableau_build_layout_tree(params: BuildLayoutTreeInput) -> str:
    """Rebuild a dashboard's layout using a hierarchical tree structure.

    Replaces the entire <zones> structure of an existing dashboard with
    a nested tree of 'vert' and 'horz' containers, worksheets, and filters.

    Returns:
        A confirmation line, the zone lines of the new layout (as
        tableau_describe_workbook shows them), then a line of notes, if any.

    Raises:
        ToolFailure: If the dashboard is not found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    dash = _find_dashboard(root, params.dashboard_name)
    if dash is None:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")

    old_zones = dash.find("zones")
    if old_zones is not None:
        dash.remove(old_zones)
    zones = _dashboard_zones(dash)
    _build_layout(root, dash, params.layout_tree, zones)
    _apply_hidden_titles(root, zones.iter("zone"))
    notes = _edge_notes(zones.iter("zone"))
    zone_block = _format_zone_block(_read_dashboard(root, dash))

    _store_workbook(params.filepath, tree)
    head = _reply(f"Built layout of '{dash.get('name', params.dashboard_name)}'.")
    return "\n".join(part for part in (head, zone_block, notes) if part)
