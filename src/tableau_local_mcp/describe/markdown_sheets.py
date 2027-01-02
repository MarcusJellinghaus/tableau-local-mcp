"""The worksheet, dashboard and action sections of the command ``describe``.

Fields are named by caption (``SUM(Amount)``), never by their stored reference; zones
have no ids but their position and size, since moving a zone is a visible change.
"""

from collections.abc import Callable, Iterable
from typing import Any, TypeVar

from lxml import etree

from tableau_local_mcp.action_describe import _describe_action
from tableau_local_mcp.action_xml import _workbook_actions
from tableau_local_mcp.bin_values import _bin_reader
from tableau_local_mcp.dashboard_layout_xml import (
    _LINE_BREAK,
    Zone,
    _read_dashboard,
    _runs_text,
)
from tableau_local_mcp.dashboard_xml import _has_title_zone
from tableau_local_mcp.data_source_info import _shown_link
from tableau_local_mcp.describe.sheets import (
    _annotations,
    _FilterValues,
    _read_filter,
    _read_tooltip,
    _sheet_settings,
)
from tableau_local_mcp.field_reading import _chains
from tableau_local_mcp.field_uses import _sheet_datasource
from tableau_local_mcp.filter_groups import _shared_sheets, _view_filters
from tableau_local_mcp.formula_text import _split_chain
from tableau_local_mcp.reply_stop import _wrap
from tableau_local_mcp.worksheet_view import (
    _DIRECTIONS,
    _GRIDLINES,
    _analyze_worksheet,
    _encodings,
    _listed,
    _marks,
    _readable_ref,
    _ref_line_label,
    _shelf,
)
from tableau_local_mcp.worksheet_xml import _is_hidden
from tableau_local_mcp.xml_helpers import _ds_label

Instances = dict[tuple[str, str], tuple[str, str]]

T = TypeVar("T")

# _describe_action's activation -> the words of an action line
_ACTIVATIONS = {"on-select": "on select", "on-hover": "on hover", "menu": "on menu"}

_HIDDEN_LINK = "link hidden"


def _by_name(name: str) -> tuple[str, str]:
    """Sort key of a name: ignoring case, then as written.

    Returns:
        The key.
    """
    return name.casefold(), name


def _sorted_by_name(
    items: Iterable[T], name: Callable[[T], str], internal: Callable[[T], str]
) -> list[T]:
    """Sort items by name ignoring case, equal names by internal name.

    Returns:
        The items in that order; names that differ only in case keep a fixed order.
    """
    return sorted(items, key=lambda item: (*_by_name(name(item)), internal(item)))


def _unquoted(value: str) -> str:
    """Return a stored value without the double quotes of a string value.

    Returns:
        The value without one outer pair of ``"``; other values unchanged.
    """
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1]
    return value


def _readable_text(root: etree._Element, text: str, instances: Instances) -> str:
    """Write a formatted text on one line, its field references by caption.

    Tableau's line break (``Æ`` and a newline) becomes a space. A chain with a
    datasource part, also inside ``<…>``, becomes its readable name; a plain
    ``[draft]`` is no reference and stays.

    Returns:
        The text, outer spaces stripped.
    """
    text = _LINE_BREAK.sub(" ", text)
    for chain in _chains(text, formula=False):
        if _split_chain(chain) is None:
            continue
        shown = _readable_ref(root, chain, instances, [])
        text = text.replace(f"<{chain}>", shown).replace(chain, shown)
    return text.strip()


def _filter_lines(
    head: str, filt: etree._Element, values: _FilterValues, shared: list[str]
) -> list[str]:
    """Write one filter, then each included and excluded value sorted.

    Values that are already in order, as those of a bin, keep it.

    ``all members of <level>`` names the filter's own field by its stored instance
    name, so it is written ``all members``.

    Returns:
        ``- <head> (<class>[, settings])[, shared with <sheets>]``, then one indented
        ``include``/``exclude`` line per value.
    """
    group = filt.find("groupfilter")
    stored = f"all members of {group.get('level', '?')}" if group is not None else ""
    settings = ["all members" if s == stored else s for s in values.other]
    line = f"- {head} ({', '.join([values.kind, *settings])})"
    if shared:
        line += f", shared with {', '.join(sorted(shared, key=_by_name))}"

    def listed(stored: list[str]) -> list[str]:
        shown = [_unquoted(v) for v in stored]
        return shown if values.in_order else sorted(shown)

    return [
        line,
        *(f"  - include {v}" for v in listed(values.included)),
        *(f"  - exclude {v}" for v in listed(values.excluded)),
    ]


def _sorted_filters(
    filters: list[tuple[str, etree._Element]],
) -> list[tuple[str, etree._Element]]:
    """Sort (field name, filter) pairs by field name, equal names by stored column.

    Returns:
        The pairs in that order.
    """
    return _sorted_by_name(filters, lambda p: p[0], lambda p: p[1].get("column", ""))


def _datasource_filter_lines(
    root: etree._Element, ds: etree._Element, instances: Instances
) -> list[str]:
    """Write the filters of a datasource, as list_filters reads them.

    Returns:
        The lines of each filter, by field name.
    """
    ds_name = ds.get("name", "")
    named = []
    for filt in ds.findall("./filter"):
        column = filt.get("column", "?")
        # A datasource filter names its column without the datasource part.
        if column.startswith("[") and _split_chain(column) is None:
            column = f"[{ds_name}].{column}"
        named.append((_readable_ref(root, column, instances, []), filt))
    return [
        line
        for field, filt in _sorted_filters(named)
        for line in _filter_lines(field, filt, _read_filter(filt), [])
    ]


def _sheet_hidden(root: etree._Element, name: str) -> bool:
    """Tell whether a worksheet's window is hidden.

    Returns:
        True when a worksheet window of that name is hidden.
    """
    return any(
        _is_hidden(win)
        for win in root.findall("./windows/window[@class='worksheet']")
        if win.get("name") == name
    )


def _encoding_lines(info: dict[str, Any], label: Callable[[str], str]) -> list[str]:
    """Write the encodings of a worksheet, the palettes with the colour.

    Returns:
        One ``- <kind>: <fields>`` line per kind, then the explicit colours.
    """
    encodings = info.get("encodings", {})
    kinds = _encodings(info)
    palettes = encodings.get("color_palettes", [])
    if palettes and "color" not in dict(kinds):
        kinds.insert(0, ("color", []))
    lines = []
    for kind, chains in kinds:
        values = [label(chain) for chain in chains]
        if kind == "color":
            for column, palette in (p for item in palettes for p in item.items()):
                on = "" if column in chains or column == "?" else f" on {label(column)}"
                values.append(f"palette {palette}{on}")
        lines.append(f"- {kind}: {', '.join(dict.fromkeys(values))}")
    if encodings.get("explicit_colors"):
        lines.append(f"- explicit colors: {', '.join(encodings['explicit_colors'])}")
    return lines


def _analysis_lines(info: dict[str, Any], ref: Callable[[str], str]) -> list[str]:
    """Write the sorts and reference lines of a worksheet; reference lines without id.

    A manual sort lists its values in their order, wrapped through ``_wrap``; a
    reference line with its own label text shows that text in double quotes.

    Returns:
        One line per sort (more for a long manual order), then one per reference
        line, in file order.
    """
    lines = []
    for sort in info.get("sorts", []):
        # A manual order shows its values, no direction
        if sort.get("order"):
            lines += _wrap(f"- sort {ref(sort['column'])}", sort["order"])
            continue
        text = f"- sort {ref(sort['column'])}"
        direction = _DIRECTIONS.get(sort["direction"], sort["direction"])
        if direction and direction != "?":
            text += f" {direction}"
        if sort.get("using"):
            text += f" by {ref(sort['using'])}"
        lines.append(text)
    for rl in info.get("ref_lines", []):
        text = "- reference line"
        if rl["axis-column"]:
            text += f" on {ref(rl['axis-column'])}"
        if label := _ref_line_label(rl):
            text += f", label {label}"
        if rl["value"]:
            text += f", value {rl['value']}"
        lines.append(text)
    return lines


def _tooltip_lines(
    root: etree._Element, ws: etree._Element, instances: Instances
) -> list[str]:
    """Write a worksheet's tooltip on one line, and its Viz in Tooltip sheets.

    Only the text of the runs is read, never a ``hyperlink`` attribute nor the
    indentation between the runs.

    Returns:
        ``- tooltip: custom: "<text>"`` or ``- tooltip: default``, then
        ``- Viz in Tooltip: <sheets>``; [] for a sheet without a view.
    """
    tip = _read_tooltip(ws)
    lines = []
    if tip.kind == "custom":
        lines.append(
            f'- tooltip: custom: "{_readable_text(root, tip.runs, instances)}"'
        )
    elif tip.kind == "default":
        lines.append("- tooltip: default")
    if tip.viz:
        lines.append(f"- Viz in Tooltip: {', '.join(tip.viz)}")
    return lines


def _worksheet_section(
    root: etree._Element,
    ws: etree._Element,
    instances: Instances,
    labels: dict[str, str],
) -> list[str]:
    """Write one worksheet: its view, filters, sorts, axes, annotations and tooltip.

    Args:
        root: The workbook.
        ws: The worksheet.
        instances: The workbook's column instances, from ``_instance_columns``.
        labels: Datasource name -> label when the workbook has several datasources
            besides Parameters, else empty: then no ``datasource`` line.

    Returns:
        The blank line, the heading and the sheet's lines.
    """
    info = _analyze_worksheet(ws, instances)
    measures = info.get("measure_values", [])

    def ref(chain: str) -> str:
        return _readable_ref(root, chain, instances, measures)

    def label(chain: str) -> str:
        return _listed(ref(chain), chain)

    name = ws.get("name", "")
    lines = ["", f"## Worksheet {name}"]
    if _sheet_hidden(root, name):
        lines.append("- hidden")
    own = _sheet_datasource(root, ws)
    ds = own if labels else None
    if ds is not None:
        lines.append(f"- datasource {labels.get(ds.get('name', ''), _ds_label(ds))}")
    title = _readable_text(
        root, _runs_text(ws.find(".//layout-options/title")), instances
    )
    if title:
        lines.append(f'- title: "{title}"')
    if "note" in info:
        return [*lines, "- view: none"]
    for word, key in (
        ("rows", "rows_shelf"),
        ("columns", "columns_shelf"),
        ("pages", "pages_shelf"),
    ):
        if info.get(key):
            lines.append(f"- {word}: {_shelf(info[key], label)}")
    lines.append(f"- marks: {_marks(info, panes=True)}")
    if info.get("totals"):
        lines.append(f"- totals: {', '.join(info['totals'])}")
    lines += _encoding_lines(info, label)
    filters = [(ref(f.get("column", "?")), f) for f in _view_filters(ws)]
    for field, filt in _sorted_filters(filters):
        shared = _shared_sheets(root, ws, filt)
        start = _bin_reader(root, own, ws, filt.get("column", "?"))
        values = _read_filter(filt, start)
        lines += _filter_lines(f"filter {field}", filt, values, shared)
    lines += _analysis_lines(info, ref)
    lines += [f"- {label}: {value}" for label, value in _sheet_settings(root, ws, ref)]
    lines += [
        f'- annotation {kind}: "{_readable_text(root, text, instances)}"'
        for kind, text in _annotations(ws)
    ]
    if info.get("worksheet_formatting"):
        lines.append(f"- formatting: {', '.join(info['worksheet_formatting'])}")
    if info.get("gridlines"):
        lines.append(f"- grid lines: {_GRIDLINES[info['gridlines']]}")
    return lines + _tooltip_lines(root, ws, instances)


def _zone_text(root: etree._Element, zone: Zone, instances: Instances) -> str:
    """Write one zone as a nested list item: kind, name, position and size.

    Title and text zones show their text in double quotes, a title without text
    ``(dashboard name)``; an image or web zone shows its link through
    ``_shown_link``, or ``link hidden``. After ``w×h`` come ``even`` for a
    container that sizes its children evenly and ``fixed <n>px`` for a zone of a
    fixed pixel size.

    Returns:
        ``<indent>- <kind> <name> x,y w×h[ even][ fixed <n>px][ hidden]``, indented
        below the zones line.
    """
    shown = zone.name
    if zone.kind in ("title", "text"):
        text = _readable_text(root, zone.name, instances)
        shown = f'"{text}"' if text else ""
        if zone.kind == "title" and not text:
            shown = "(dashboard name)"
    elif zone.kind in ("image", "web") and zone.name:
        shown = _shown_link(zone.name) or _HIDDEN_LINK
    parts = (
        zone.kind,
        shown,
        f"{zone.x},{zone.y}",
        f"{zone.w}×{zone.h}",
        "even" if zone.even else "",
        f"fixed {zone.fixed}px" if zone.fixed else "",
        "hidden" if zone.hidden else "",
    )
    return "  " * (zone.depth + 1) + "- " + " ".join(p for p in parts if p)


def _dashboard_section(
    root: etree._Element, db: etree._Element, instances: Instances
) -> list[str]:
    """Write one dashboard or story: size, title, nested zones and device layouts.

    The title is shown only when the dashboard has a title zone, as Tableau shows it
    only then.

    Returns:
        The blank line, the heading and the dashboard's lines.
    """
    layout = _read_dashboard(root, db)
    kind = "Story" if layout.is_story else "Dashboard"
    lines = ["", f"## {kind} {layout.name}", f"- size {layout.size}"]
    if _has_title_zone(db):
        title = _readable_text(
            root, _runs_text(db.find("layout-options/title")), instances
        )
        if title:
            lines.append(f'- title: "{title}"')
    if layout.zones:
        unit = " in pixels" if layout.is_pixels else ", 100000 = full width/height"
        lines.append(f"- items (x,y w×h{unit}):")
        lines += [_zone_text(root, zone, instances) for zone in layout.zones]
    lines += [
        f"- device layout {name}: {count} items"
        for name, count in layout.device_layouts
    ]
    return lines


def _action_text(
    root: etree._Element,
    action: etree._Element,
    desc: dict[str, Any],
    instances: Instances,
) -> str:
    """Write what an action does, after its name.

    Returns:
        ``<type>, <activation>; <sources> → <targets>; <details>; fields <source> →
        <target>; url <link>; clearing <value>``, empty parts left out. Without
        mappings, the fields are the captions a highlight names.
    """
    activation = desc["activation"]
    head = [desc["type"] or "unknown", _ACTIVATIONS.get(activation, activation)]
    sheets = ", ".join(sorted(desc["sources"], key=_by_name))
    if desc["targets"]:
        targets = ", ".join(sorted(desc["targets"], key=_by_name))
        sheets = f"{sheets} → {targets}".strip()
    parts = [", ".join(p for p in head if p), sheets]
    parts += [
        f"{label} {_readable_text(root, value, instances)}"
        for label, value in desc["details"]
    ]
    if desc["mappings"]:
        pairs = (
            f"{_readable_ref(root, src, instances, [])}"
            f" → {_readable_ref(root, dst, instances, [])}"
            for src, dst in desc["mappings"]
        )
        parts.append(f"fields {', '.join(pairs)}")
    elif desc["captions"]:
        parts.append(f"fields {', '.join(desc['captions'])}")
    if desc["url"]:
        parts.append(f"url {_shown_link(desc['url']) or _HIDDEN_LINK}")
    if clearing := action.get("clearing", ""):
        parts.append(f"clearing {clearing}")
    return "; ".join(p for p in parts if p)


def _actions_section(root: etree._Element, instances: Instances) -> list[str]:
    """Write the workbook's actions, by caption, equal captions by internal name.

    Returns:
        The blank line, the heading and one line per action; [] without actions.
    """
    pairs = [(a, _describe_action(root, a)) for a in _workbook_actions(root)]
    pairs = _sorted_by_name(
        pairs, lambda p: p[1]["name"], lambda p: p[0].get("name", "")
    )
    repeated = {
        name
        for name in (d["name"] for _, d in pairs)
        if sum(1 for _, d in pairs if d["name"] == name) > 1
    }
    lines = []
    for action, desc in pairs:
        name = desc["name"] or action.get("name", "")
        if desc["name"] in repeated:
            name += f" ({action.get('name', '')})"
        lines.append(f"- {name}: {_action_text(root, action, desc, instances)}")
    return ["", "## Actions", *lines] if lines else []
