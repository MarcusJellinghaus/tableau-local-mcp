"""MCP tool that rebuilds a dashboard's zones from a nested layout tree."""

from contextlib import suppress
from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_layout_xml import _format_zone_block, _read_dashboard
from tableau_local_mcp.dashboard_sizing import _add_viewpoint
from tableau_local_mcp.dashboard_xml import (
    _add_formatted_text,
    _add_zone,
    _check_zone,
    _dashboard_zones,
    _edge_notes,
    _find_dashboard,
    _has_text,
    _quick_filter_param,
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


# Node type -> its own keys; every node also takes type, x, y, w, h
_NODE_KEYS: dict[str, tuple[str, ...]] = {
    "vert": ("children",),
    "horz": ("children",),
    "worksheet": ("name",),
    "filter": ("worksheet", "field"),
    "text": ("text",),
    "blank": (),
}
_NODE_TYPES = ", ".join(_NODE_KEYS)
_ROOT_BOX = (0, 0, 100000, 100000)


def _tree_worksheet(root: etree._Element, name: Any) -> etree._Element:
    """Find the worksheet a layout node names.

    Returns:
        The ``<worksheet>`` element.

    Raises:
        ToolFailure: If name is not a non-empty string or no worksheet has that name.
    """
    if isinstance(name, str) and name:
        for ws in root.findall("./worksheets/worksheet"):
            if ws.get("name") == name:
                return ws
    raise ToolFailure(f"Worksheet '{name}' not found.")


def _zone_value(node: dict[str, Any], key: str, path: str) -> int:
    """Return node[key] as an int; numbers, floats and digit strings are accepted.

    Returns:
        The value after ``int()``.

    Raises:
        ToolFailure: If the value is None, a bool, or not convertible by ``int()``;
            the message names ``f"{path}.{key}"``.
    """
    value = node[key]
    number: int | None = None
    if value is not None and not isinstance(value, bool):
        with suppress(TypeError, ValueError, OverflowError):
            number = int(value)
    if number is None:
        raise ToolFailure(f"{path}.{key} is {value!r}; it must be a number.")
    return number


def _build_zone(
    node: Any,
    parent: etree._Element,
    zones: etree._Element,
    root: etree._Element,
    dashboard_name: str,
    box: tuple[int, int, int, int],
    path: str,
) -> None:
    """Add the zone for node and its children inside box (x, y, w, h); given x/y/w/h win.

    ``path`` names the node in error messages (``layout_tree.children[1]``). Given
    values are checked after ``int()``; values taken from box are reported as
    ``computed``.

    Raises:
        ToolFailure: For a node that isn't a dict, an unknown type, a key its type
            doesn't take (checked before x/y/w/h), an x/y/w/h that isn't a number or
            is outside its range, an unknown worksheet, a filter without
            worksheet/field or without a matching worksheet filter, or a text node
            whose text is not a string or number or shows nothing.
    """
    if not isinstance(node, dict):
        raise ToolFailure(f"Each layout node must be a dict, got {node!r}.")
    kind = node.get("type", "vert")
    if not isinstance(kind, str) or kind not in _NODE_KEYS:
        raise ToolFailure(f"Unknown node type '{kind}'. Use: {_NODE_TYPES}")
    valid = ("type", *_NODE_KEYS[kind], "x", "y", "w", "h")
    for key in node:
        if key not in valid:
            raise ToolFailure(
                f"Unknown key '{key}' in a {kind} node. Use: {', '.join(valid)}."
            )
    given = {k: _zone_value(node, k, path) for k in "xywh" if k in node}
    x, y, w, h = (given.get(k, d) for k, d in zip("xywh", box, strict=True))
    computed = {k: v for k, v in zip("xywh", box, strict=True) if k not in given}
    _check_zone(
        given.get("x"), given.get("y"), given.get("w"), given.get("h"), f"{path}."
    )
    _check_zone(
        computed.get("x"),
        computed.get("y"),
        computed.get("w"),
        computed.get("h"),
        f"{path}: computed ",
    )
    if kind in ("vert", "horz"):
        zone = _add_zone(
            parent, zones, x, y, w, h, {"type-v2": "layout-flow", "param": kind}
        )
        kids = node.get("children", [])
        if not isinstance(kids, list):
            raise ToolFailure("'children' must be a list of layout nodes.")
        n = len(kids)
        for i, kid in enumerate(kids):
            kid_box = (
                (x, y + i * h // n, w, h // n)
                if kind == "vert"
                else (x + i * w // n, y, w // n, h)
            )
            _build_zone(
                kid, zone, zones, root, dashboard_name, kid_box, f"{path}.children[{i}]"
            )
    elif kind == "worksheet":
        name = _tree_worksheet(root, node.get("name")).get("name", "")
        _add_zone(parent, zones, x, y, w, h, {"name": name})
        _add_viewpoint(root, dashboard_name, name)
    elif kind == "filter":
        ws_name, field = node.get("worksheet"), node.get("field")
        if not ws_name or not field or not isinstance(field, str):
            raise ToolFailure("A filter node needs 'worksheet' and 'field'.")
        ws = _tree_worksheet(root, ws_name)
        attrs = {
            "name": ws.get("name", ""),
            "type-v2": "filter",
            "param": _quick_filter_param(root, ws, field),
        }
        _add_zone(parent, zones, x, y, w, h, attrs)
    elif kind == "text":
        text = node.get("text")
        if (
            isinstance(text, bool)
            or not isinstance(text, (str, int, float))
            or not _has_text(str(text))
        ):
            raise ToolFailure(
                "A text node needs 'text', a string or number;"
                " for an empty area use type 'blank'."
            )
        zone = _add_zone(parent, zones, x, y, w, h, {"type-v2": "text"})
        _add_formatted_text(zone, str(text))
    else:
        _add_zone(parent, zones, x, y, w, h, {"type-v2": "empty"})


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
    _build_zone(
        params.layout_tree,
        zones,
        zones,
        root,
        params.dashboard_name,
        _ROOT_BOX,
        "layout_tree",
    )
    _apply_hidden_titles(root, zones.iter("zone"))
    notes = _edge_notes(zones.iter("zone"))
    zone_block = _format_zone_block(_read_dashboard(root, dash))

    _store_workbook(params.filepath, tree)
    head = _reply(f"Built layout of '{dash.get('name', params.dashboard_name)}'.")
    return "\n".join(part for part in (head, zone_block, notes) if part)
