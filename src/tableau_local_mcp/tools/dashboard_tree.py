"""MCP tool that rebuilds a dashboard's zones from a nested layout tree."""

from typing import Any

from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_build import _build_layout
from tableau_local_mcp.dashboard_fits import _apply_fits
from tableau_local_mcp.dashboard_layout_xml import _format_zone_block, _read_dashboard
from tableau_local_mcp.dashboard_xml import (
    _dashboard_zones,
    _edge_notes,
    _find_dashboard,
    _has_title_zone,
)
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import _apply_hidden_titles

_LOST_TITLE = (
    "The old layout had a title; the new one has none, so the title isn't shown."
    " Add a {'type': 'title'} node to show it."
)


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
            "Root container (dict). Node types: 'vert' / 'horz' ('children'),"
            " 'worksheet' ('name'), 'filter' ('worksheet' and 'field'; the worksheet"
            " must filter on the field and be in the tree), 'color-legend' /"
            " 'size-legend' / 'shape-legend' ('worksheet', also in the tree),"
            " 'text' ('text'), 'title', 'parameter' ('name'), 'blank'. Only the root"
            " takes x/y (0-100000) and w/h (1-100000); without them it fills the"
            " dashboard. Children share a container evenly unless given a 'size':"
            " '200px' stays fixed, '20%' is converted to pixels, children without one"
            " take the rest. In a column, a text, filter or legend without a size"
            " keeps its own height, a container without a worksheet too, and a"
            " 'blank' without one takes only the room left; in a row give a legend"
            " pixels ('160px'). Give a row of filters between a headline and charts"
            " a 'size'. Example:"
            " {'type': 'vert', 'children': [{'type': 'worksheet', 'name': 'Sales'},"
            " {'type': 'filter', 'worksheet': 'Sales', 'field': 'Region', 'size':"
            " '20%'}]}"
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
    Writes the sizes Tableau respects inside containers: even containers, fixed
    pixels, and the fit that lets the child filling the rest stretch.

    Returns:
        A confirmation line, the zone lines of the new layout (as
        tableau_describe_workbook shows them), then a line of notes, if any:
        inner even containers added, converted percentages, the reference size,
        fits set and zones over an edge.

    Raises:
        ToolFailure: If the dashboard is not found or the tree is invalid; the
            message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    dash = _find_dashboard(root, params.dashboard_name)
    if dash is None:
        raise ToolFailure(f"Dashboard '{params.dashboard_name}' not found.")

    had_title = _has_title_zone(dash)
    old_zones = dash.find("zones")
    if old_zones is not None:
        dash.remove(old_zones)
    zones = _dashboard_zones(dash)
    name = dash.get("name", params.dashboard_name)
    built = _build_layout(root, dash, params.layout_tree, zones)
    titles = sum(z.get("type-v2") == "title" for z in zones.iter("zone"))
    if titles > 1:
        raise ToolFailure("A layout tree takes at most one title node.")
    fit_note = _apply_fits(root, name, built.fits)
    _apply_hidden_titles(root, zones.iter("zone"))
    lost_title = _LOST_TITLE if had_title and not titles else ""
    notes = " ".join(
        note
        for note in (
            *built.notes,
            fit_note,
            _edge_notes(zones.iter("zone")),
            lost_title,
        )
        if note
    )
    zone_block = _format_zone_block(_read_dashboard(root, dash))

    _store_workbook(params.filepath, tree)
    head = _reply(f"Built layout of '{name}'.")
    return "\n".join(part for part in (head, zone_block, notes) if part)
