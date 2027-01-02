"""Build a dashboard's zones from a nested layout tree.

Children of a container share it evenly (``distribute-evenly``) unless a child
has a ``size``; then the sized children are fixed in pixels and one free child
fills the rest, its sheets given the fit of the container's direction. Adjacent
free children go into an inner even container of the same direction, except in a
column beside a text, filter or legend without a free sheet.
"""

from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.dashboard_boxes import _child_boxes
from tableau_local_mcp.dashboard_fits import _add_viewpoint
from tableau_local_mcp.dashboard_reference import RefSize, _reference_size
from tableau_local_mcp.dashboard_sizing import (
    _CONTENT_PX,
    _DIMENSION,
    _WHOLE,
    Child,
    _free_runs,
    _is_content,
    _parse_size,
    _plan,
    _sheets_in,
    _write_sizes,
)
from tableau_local_mcp.dashboard_xml import (
    _SHEET_CONTROLS,
    _add_formatted_text,
    _add_zone,
    _check_zone,
    _dashboard_zones,
    _has_text,
    _quick_filter_param,
    _refuse_off_board,
)
from tableau_local_mcp.legend_xml import _legend_attrs, _legend_type
from tableau_local_mcp.sheet_lookup import _worksheet_named
from tableau_local_mcp.xml_helpers import _parameter_column
from tableau_local_mcp.xml_order import _zone_kind

# Node type -> its own keys; the root also takes x, y, w, h, a child takes size
_NODE_KEYS: dict[str, tuple[str, ...]] = {
    "vertical_container": ("children",),
    "horizontal_container": ("children",),
    "worksheet": ("worksheet_name",),
    "filter": ("worksheet_name", "field_name"),
    "text": ("text",),
    "blank": (),
    "title": (),
    "parameter": ("parameter_name",),
    "legend": ("worksheet_name", "mark_property"),
}
_NODE_TYPES = ", ".join(_NODE_KEYS)
# Container node type -> the direction of its zone
_DIRECTIONS = {"vertical_container": "vert", "horizontal_container": "horz"}
# Node type -> the planner's word where they differ; it sizes all legends alike
_PLANNER_KINDS = {**_DIRECTIONS, "legend": "color-legend"}
_BOX_KEYS = ("x", "y", "w", "h")
_ROOT_BOX = (0, 0, _WHOLE, _WHOLE)
_ARRANGED = {"horz": "side by side", "vert": "one above the other"}


@dataclass
class Built:
    """What building a layout tree leaves to the caller: reply notes and sheet fits."""

    notes: list[str] = field(default_factory=list)
    fits: dict[str, set[str]] = field(default_factory=dict)  # sheet -> width/height


@dataclass(frozen=True)
class _Inner:
    """An inner even container the builder adds around adjacent free children."""

    direction: str
    children: list[Any]
    paths: list[str]  # the children's paths in the layout tree, for messages


@dataclass
class _Context:
    """The state shared by all zones of one build."""

    root: etree._Element
    zones: etree._Element
    dashboard_name: str
    ref: RefSize
    built: Built
    # a computed pixel size, or a note on a container's pixels, uses the reference
    uses_ref: bool = False


def _tree_worksheet(root: etree._Element, name: Any) -> etree._Element:
    """Find the worksheet a layout node names, as ``_worksheet_named`` does.

    Returns:
        The ``<worksheet>`` element.

    Raises:
        ToolFailure: If name is not a non-empty string or no worksheet has that
            name; the message lists the worksheets.
    """
    # A missing, empty or non-text name is never looked up
    if not isinstance(name, str) or not name:
        sheets = root.findall("./worksheets/worksheet")
        available = ", ".join(w.get("name", "?") for w in sheets) or "(none)"
        raise ToolFailure(f"Worksheet '{name}' not found. Available: {available}")
    return _worksheet_named(root, name)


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


def _has_sheet(node: Any) -> bool:
    if isinstance(node, _Inner):
        return any(_has_sheet(kid) for kid in node.children)
    if not isinstance(node, dict):
        return False
    if node.get("type") == "worksheet":
        return True
    kids = node.get("children")
    return isinstance(kids, list) and any(_has_sheet(kid) for kid in kids)


def _node_child(node: Any, path: str) -> Child:
    """Describe a layout node for the planner: its type, size and whether it shows a sheet.

    A node that isn't a dict is described as a blank; building it reports the error.
    An invalid ``size`` fails with the ``ToolFailure`` of ``_parse_size``.

    Returns:
        The planner's view of the node.
    """
    if isinstance(node, _Inner):
        return Child(node.direction, None, _has_sheet(node))
    if not isinstance(node, dict):
        return Child("blank", None, False)
    kind = node.get("type", "vertical_container")
    size = _parse_size(node["size"], path) if "size" in node else None
    word = _PLANNER_KINDS.get(kind, kind) if isinstance(kind, str) else ""
    return Child(word, size, _has_sheet(node))


def _check_keys(node: dict[str, Any], kind: str, path: str, is_root: bool) -> None:
    """Refuse keys the node's type doesn't take, x/y/w/h on a child, size on the root.

    Raises:
        ToolFailure: For the first such key, in the node's order.
    """
    own = _NODE_KEYS.get(kind, ())
    valid = ("type", *own, *(_BOX_KEYS if is_root else ("size",)))
    for key in node:
        if key in _BOX_KEYS and not is_root:
            raise ToolFailure(
                f"{path}.{key}: x/y/w/h are only for the root; give a child 'size',"
                " such as '200px' or '20%'."
            )
        if key == "size" and is_root:
            raise ToolFailure(f"{path}.size: size is only for children of a container.")
        if key not in valid:
            raise ToolFailure(
                f"Unknown key '{key}' in a {kind} node. Use: {', '.join(valid)}."
            )


def _id_list(zones: list[etree._Element]) -> str:
    ids = [int(z.get("id", "0")) for z in zones]
    if ids == list(range(ids[0], ids[0] + len(ids))):
        return f"{ids[0]}–{ids[-1]}"
    return ", ".join(str(i) for i in ids[:-1]) + f" and {ids[-1]}"


def _build_children(
    zone: etree._Element,
    direction: str,
    kids: list[Any],
    paths: list[str],
    ctx: _Context,
    box: tuple[int, int, int, int],
    length: tuple[float, float],
) -> None:
    """Build a container's children and write the sizes Tableau respects.

    Adjacent free children go into an inner even container first. Sizing attributes
    are written once all children exist. An invalid child, or sizes overflowing a
    fixed-size dashboard, fail with a ``ToolFailure``.
    """
    specs = [_node_child(kid, p) for kid, p in zip(kids, paths, strict=True)]
    for run in reversed(_free_runs(direction, specs)):
        inner = _Inner(
            direction, kids[run.start : run.stop], paths[run.start : run.stop]
        )
        kids[run.start : run.stop] = [inner]
        paths[run.start : run.stop] = [paths[run.start]]
        specs[run.start : run.stop] = [_node_child(inner, paths[run.start])]
    if not kids:
        return
    along = 0 if direction == "horz" else 1
    plan = _plan(direction, specs, length[along], ctx.ref.exact)
    boxes = _child_boxes(box, direction, plan.extents, length[along])
    content = sum(_is_content(direction, spec) for spec in specs)
    kid_zones = []
    for i, kid in enumerate(kids):
        fixed = plan.fixed[i]
        if i == plan.kept_free:
            kid_along = plan.extents[i] + _CONTENT_PX * content
        else:
            kid_along = fixed if fixed is not None else plan.extents[i]
        kid_length = (kid_along, length[1]) if along == 0 else (length[0], kid_along)
        kid_zones.append(_build_zone(kid, zone, ctx, boxes[i], kid_length, paths[i]))
    _write_sizes(zone, plan, kid_zones)
    # Given pixels are taken as they are; the plan's notes speak of the
    # container's pixels, which come from the reference size
    if plan.notes or any(
        value is not None and (spec.size is None or spec.size.unit == "%")
        for value, spec in zip(plan.fixed, specs, strict=True)
    ):
        ctx.uses_ref = True
    if plan.fit and plan.kept_free is not None:
        for sheet in _sheets_in(kid_zones[plan.kept_free]):
            ctx.built.fits.setdefault(sheet, set()).add(_DIMENSION[direction])
    ctx.built.notes.extend(plan.notes)


def _build_leaf(
    node: dict[str, Any],
    kind: str,
    parent: etree._Element,
    ctx: _Context,
    box: tuple[int, int, int, int],
) -> etree._Element:
    """Add the zone of a worksheet, filter, legend, text, title, parameter or blank node.

    Returns:
        The new zone.

    Raises:
        ToolFailure: For an unknown worksheet, a filter without
            worksheet_name/field_name or without a matching worksheet filter, a
            legend without worksheet_name/mark_property, with an unknown one, or
            whose worksheet lacks that encoding, a text node whose text is not a
            string or number or shows nothing, or a parameter node without a
            parameter_name or naming no parameter of the workbook.
    """
    root, zones = ctx.root, ctx.zones
    if kind == "worksheet":
        name = _tree_worksheet(root, node.get("worksheet_name")).get("name", "")
        zone = _add_zone(parent, zones, *box, {"name": name})
        _add_viewpoint(root, ctx.dashboard_name, name)
        return zone
    if kind == "filter":
        ws_name, field_name = node.get("worksheet_name"), node.get("field_name")
        if not ws_name or not field_name or not isinstance(field_name, str):
            raise ToolFailure("A filter node needs 'worksheet_name' and 'field_name'.")
        ws = _tree_worksheet(root, ws_name)
        attrs = {
            "name": ws.get("name", ""),
            "type-v2": "filter",
            "param": _quick_filter_param(root, ws, field_name),
        }
        return _add_zone(parent, zones, *box, attrs)
    if kind == "legend":
        ws_name, mark = node.get("worksheet_name"), node.get("mark_property")
        if not ws_name or not mark or not isinstance(mark, str):
            raise ToolFailure(
                "A legend node needs 'worksheet_name' and 'mark_property'."
            )
        ws = _tree_worksheet(root, ws_name)
        return _add_zone(parent, zones, *box, _legend_attrs(ws, _legend_type(mark)))
    if kind == "text":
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
        zone = _add_zone(parent, zones, *box, {"type-v2": "text"})
        _add_formatted_text(zone, str(text))
        return zone
    if kind == "title":
        return _add_zone(parent, zones, *box, {"type-v2": "title"})
    if kind == "parameter":
        parameter_name = node.get("parameter_name")
        if not isinstance(parameter_name, str) or not parameter_name:
            raise ToolFailure("A parameter node needs 'parameter_name'.")
        _, col = _parameter_column(root, parameter_name)
        return _add_zone(
            parent,
            zones,
            *box,
            {"type-v2": "paramctrl", "param": f"[Parameters].{col.get('name')}"},
        )
    return _add_zone(parent, zones, *box, {"type-v2": "empty"})


def _build_zone(
    node: Any,
    parent: etree._Element,
    ctx: _Context,
    box: tuple[int, int, int, int],
    length: tuple[float, float] | None,
    path: str,
) -> etree._Element:
    """Add the zone for node and its children inside box (x, y, w, h).

    ``length`` is the box's width and height in pixels; None marks the root, whose
    given x/y/w/h win over box and whose pixels come from the reference size.
    ``path`` names the node in error messages (``layout.children[1]``). Given
    values are checked after ``int()``; values taken from box are reported as
    ``computed``.

    Returns:
        The new zone.

    Raises:
        ToolFailure: For a node that isn't a dict, an unknown type, a key its type
            doesn't take (checked before x/y/w/h), x/y/w/h on a child, size on the
            root, an x/y/w/h that isn't a number or is outside its range, an invalid
            size, sizes overflowing a fixed-size dashboard, or an invalid leaf.
    """
    is_root = length is None
    if isinstance(node, _Inner):
        kind, direction, given = "", node.direction, {}
    else:
        if not isinstance(node, dict):
            raise ToolFailure(f"Each layout node must be a dict, got {node!r}.")
        kind = node.get("type", "vertical_container")
        if not isinstance(kind, str) or kind not in _NODE_KEYS:
            raise ToolFailure(f"Unknown node type '{kind}'. Use: {_NODE_TYPES}")
        _check_keys(node, kind, path, is_root)
        direction = _DIRECTIONS.get(kind, "")
        given = {k: _zone_value(node, k, path) for k in _BOX_KEYS if k in node}
    x, y, w, h = (given.get(k, d) for k, d in zip(_BOX_KEYS, box, strict=True))
    computed = {k: v for k, v in zip(_BOX_KEYS, box, strict=True) if k not in given}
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
    if length is None:
        length = (ctx.ref.width * w / _WHOLE, ctx.ref.height * h / _WHOLE)
    if not direction:
        return _build_leaf(node, kind, parent, ctx, (x, y, w, h))
    zone = _add_zone(
        parent, ctx.zones, x, y, w, h, {"type-v2": "layout-flow", "param": direction}
    )
    if isinstance(node, _Inner):
        kids, paths = list(node.children), list(node.paths)
    else:
        kids = node.get("children", [])
        if not isinstance(kids, list):
            raise ToolFailure("'children' must be a list of layout nodes.")
        kids = list(kids)
        paths = [f"{path}.children[{i}]" for i in range(len(kids))]
    _build_children(zone, direction, kids, paths, ctx, (x, y, w, h), length)
    if isinstance(node, _Inner):
        ctx.built.notes.append(
            f"Item {zone.get('id')} holds items {_id_list(list(zone.findall('zone')))}"
            f" {_ARRANGED[direction]}, shared evenly."
        )
    return zone


def _build_layout(
    root: etree._Element,
    db: etree._Element,
    node: Any,
    parent: etree._Element,
) -> Built:
    """Add the zones of the layout tree node under parent, filling the whole dashboard.

    Pixel sizes refer to the dashboard's fixed size, else its reference size; on a
    dashboard whose size isn't fixed, the notes say which size that was. A
    ``{"type": "title"}`` node adds the dashboard title's zone, which shows the
    stored title, else the dashboard's name, and keeps its own height in a column.
    An invalid node fails with the ``ToolFailure`` that ``_build_zone`` raises; a
    legend or filter card whose sheet has no zone in the new layout fails with the
    one of ``_refuse_off_board``.

    Returns:
        The notes for the reply and the fits the dashboard's sheets need.
    """
    ref = _reference_size(db.find("size"))
    ctx = _Context(root, _dashboard_zones(db), db.get("name", ""), ref, Built())
    _build_zone(node, parent, ctx, _ROOT_BOX, None, "layout")
    # Judged on the whole new layout: a sheet may come later or sit in another container
    for zone in ctx.zones.iter("zone"):
        if _zone_kind(zone) in _SHEET_CONTROLS:
            _refuse_off_board(db, zone.get("name", ""))
    if ctx.uses_ref and ref.note:
        ctx.built.notes.append(ref.note)
    return ctx.built
