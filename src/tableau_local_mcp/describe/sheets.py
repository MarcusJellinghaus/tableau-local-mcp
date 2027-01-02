"""Readers of a worksheet's filters, tooltip, annotations, axes, legends and table calculations, as data for both users.

The tools and the command ``describe`` format what these readers return.
"""

from collections.abc import Callable
from dataclasses import dataclass

from lxml import etree

from tableau_local_mcp.bin_values import _bin_order
from tableau_local_mcp.dashboard_layout_xml import _runs_text
from tableau_local_mcp.worksheet_xml import _find_cards, _find_worksheet_window


@dataclass(frozen=True)
class _FilterValues:
    """What a ``<filter>`` keeps, every value included."""

    kind: str
    included: list[str]
    excluded: list[str]
    # Settings beside the value lists: range, relative date, nulls, …
    other: list[str]
    # Bins that ranges hold beyond the one each entry counts for
    included_extra: int = 0
    excluded_extra: int = 0
    # The lists are already sorted by bin number
    in_order: bool = False


def _members(groupfilter: etree._Element) -> list[str]:
    """Return the members a groupfilter names, itself or through its union.

    Returns:
        The stored member values, in document order.
    """
    if groupfilter.get("function") == "union":
        return [
            m for sub in groupfilter.findall("groupfilter") if (m := sub.get("member"))
        ]
    member = groupfilter.get("member")
    return [member] if member else []


def _bin_entries(
    groupfilters: list[etree._Element], start: Callable[[str], str]
) -> tuple[list[str], int]:
    """Return the members and ranges of the groupfilters of a bin filter.

    Each groupfilter counts itself or, as a union, its children.

    Returns:
        The entries by bin number, a range as ``<start> to <start>``, and the number
        of bins the ranges hold beyond one per entry.
    """
    entries: list[tuple[str, str]] = []
    for gf in groupfilters:
        for sub in gf.findall("groupfilter") if gf.get("function") == "union" else [gf]:
            if member := sub.get("member"):
                entries.append((member, member))
            elif (low := sub.get("from")) and (high := sub.get("to")):
                entries.append((low, high))
    entries.sort(key=lambda entry: _bin_order(entry[0]))
    shown: list[str] = []
    extra = 0
    for low, high in entries:
        shown.append(start(low) if low == high else f"{start(low)} to {start(high)}")
        first, last = _bin_order(low), _bin_order(high)
        # Only whole numbers, whose key starts with 0, span countable bins
        if first[0] == last[0] == 0:
            extra += last[1] - first[1]
    return shown, extra


def _read_filter(
    filt: etree._Element, start: Callable[[str], str] | None = None
) -> _FilterValues:
    """Read a ``<filter>`` element into its values, nothing cut.

    ``start``, given for a filter on a bin, turns a stored member into the value to
    show; the lists are then sorted by bin number and ranges are read too.

    Returns:
        The filter's class, included and excluded values and its other settings.
    """
    included: list[str] = []
    excluded: list[str] = []
    other: list[str] = []
    included_extra = excluded_extra = 0

    gf = filt.find("groupfilter")
    if gf is not None:
        func = gf.get("function", "")
        if func in ("member", "union") or (func == "range" and start):
            if start:
                included, included_extra = _bin_entries([gf], start)
            else:
                included = _members(gf)
        elif func == "level-members":
            other.append(f"all members of {gf.get('level', '?')}")
        elif func == "except":
            inners = gf.findall("groupfilter")
            if start:
                excluded, excluded_extra = _bin_entries(inners, start)
            else:
                excluded = [m for inner in inners for m in _members(inner)]
        elif func:
            other.append(f"function {func}")

    low = filt.findtext("min")
    high = filt.findtext("max")
    if low and high:
        other.append(f"range {low} to {high}")
    elif low:
        other.append(f"min {low}")
    elif high:
        other.append(f"max {high}")

    if filt.get("class") == "relative-date":
        period = filt.get("period-type-v2") or filt.get("period-type") or "?"
        other.append(
            f"relative date {period}, periods "
            f"{filt.get('first-period', '?')} to {filt.get('last-period', '?')}, "
            f"include future {filt.get('include-future', '?')}"
        )

    include_null = filt.get("include-null", "")
    if include_null:
        other.append(f"include nulls {include_null}")

    return _FilterValues(
        filt.get("class", "?"),
        included,
        excluded,
        other,
        included_extra,
        excluded_extra,
        in_order=start is not None,
    )


def _extract_tooltip_text(elem: etree._Element) -> str:
    """Recursively extract text from a formatted-text or run element.

    Returns:
        The text of `elem` and all its descendants, tails included.
    """
    parts = []
    if elem.text:
        parts.append(elem.text)
    for child in elem:
        parts.append(_extract_tooltip_text(child))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts)


@dataclass(frozen=True)
class _Tooltip:
    """What a worksheet's tooltip is, read from its XML."""

    kind: str  # "custom", "default" or "no view"
    text: str  # the tooltip text, "" unless custom
    viz: list[str]  # the sheets embedded through Viz in Tooltip
    # The run texts only, without the whitespace between the runs, "" unless custom
    runs: str = ""


def _formatted_tooltip(formatted: etree._Element | None) -> _Tooltip:
    """Read a custom tooltip from its formatted text, which may be missing.

    Tableau saves one run per indented line; ``runs`` leaves that indentation out.

    Returns:
        A custom tooltip with its stripped text, its Viz in Tooltip sheets and its
        joined run texts.
    """
    if formatted is None:
        return _Tooltip("custom", "", [])
    viz = [
        run.get("vizref", "") for run in formatted.iter("run") if run.get("vizref", "")
    ]
    runs = "".join(run.text or "" for run in formatted.iter("run"))
    return _Tooltip("custom", _extract_tooltip_text(formatted).strip(), viz, runs)


def _read_tooltip(ws: etree._Element) -> _Tooltip:
    """Read a worksheet's tooltip.

    A ``<customized-tooltip>`` is custom, even when empty. Without one, the first
    ``<tooltip>`` encoding with formatted text is custom when that text is not
    empty. A sheet with a table and neither has the default tooltip; a sheet
    without a table has no view.

    Returns:
        The tooltip of the sheet.
    """
    custom = ws.find(".//customized-tooltip")
    if custom is not None:
        return _formatted_tooltip(custom.find("formatted-text"))
    for enc in ws.iter("tooltip"):
        formatted = enc.find("formatted-text")
        if formatted is not None:
            if _extract_tooltip_text(formatted).strip():
                return _formatted_tooltip(formatted)
            break
    if ws.find(".//table") is None:
        return _Tooltip("no view", "", [])
    return _Tooltip("default", "", [])


def _compute_using(table_calc: etree._Element | None) -> list[str]:
    """The fields a table calculation computes along, as stored chains.

    Tableau stores one field as ``ordering-field``, several as ``<order field=…>``
    children; without a field, ``ordering-type`` names the direction (e.g. ``Rows``).

    Returns:
        ``ordering-field`` as one chain, else the ``field`` of each ``<order>`` child,
        else ``[ordering-type]`` when it is set and not ``Field``; [] without one.
    """
    if table_calc is None:
        return []
    if field := table_calc.get("ordering-field"):
        return [field]
    fields = [f for order in table_calc.iterfind("order") if (f := order.get("field"))]
    if fields:
        return fields
    kind = table_calc.get("ordering-type", "")
    return [kind] if kind and kind != "Field" else []


def _axis_range(enc: etree._Element) -> str:
    """Say what fixed range an axis ``<encoding attr='space'>`` stores.

    Returns:
        ``range <min> to <max>``, ``from <min>`` or ``up to <max>``; "" for any other
        range type, e.g. the synchronised axis of a dual axis.
    """
    kind = enc.get("range-type", "")
    low, high = enc.get("min", "?"), enc.get("max", "?")
    if kind == "fixed":
        return f"range {low} to {high}"
    if kind == "fixedmin":
        return f"from {low}"
    if kind == "fixedmax":
        return f"up to {high}"
    return ""


def _legends(
    root: etree._Element, ws: etree._Element, ref: Callable[[str], str]
) -> str:
    """Say which legends of a sheet's colour, size and shape encodings are shown.

    A legend is shown when the sheet's window has its card, as ``modify_legend``
    writes it; a sheet without a window or without cards shows none.

    Returns:
        ``<kind> <field> shown|hidden`` per encoded field, joined by ``, ``; "" for a
        sheet without such an encoding.
    """
    win = _find_worksheet_window(root, ws.get("name", ""))
    cards = win.find("cards") if win is not None else None
    items = []
    for kind in ("color", "size", "shape"):
        columns = [
            column
            for enc in ws.iterfind(f".//pane/encodings/{kind}")
            if (column := enc.get("column"))
        ]
        for column in dict.fromkeys(columns):
            shown = cards is not None and bool(_find_cards(cards, kind, column))
            items.append(f"{kind} {ref(column)} {'shown' if shown else 'hidden'}")
    return ", ".join(items)


def _sheet_settings(
    root: etree._Element, ws: etree._Element, ref: Callable[[str], str]
) -> list[tuple[str, str]]:
    """The settings of a sheet that can only be written elsewhere, as (label, value).

    Args:
        root: The workbook, whose windows hold the legend cards.
        ws: The worksheet.
        ref: Writes a stored field chain as the caller names fields.

    Returns:
        One pair per axis with a title or fixed range, in file order: ``axes`` for
        all axes, ``axis <field>`` for one; then ``legends`` when the sheet has a
        colour, size or shape encoding; then ``compute using <field>`` per
        calculation placed on the sheet with a direction, from
        ``_sheet_compute_using``; [] for a sheet without a table or without such
        settings.
    """
    table = ws.find("table")
    if table is None:
        return []
    parts: dict[str, list[str]] = {}
    for rule in table.iterfind("style/style-rule[@element='axis']"):
        for item in rule:
            text = ""
            if item.tag == "format" and item.get("attr") == "title":
                value = item.get("value", "")
                text = f'title "{value}"' if value else "title hidden"
            elif item.tag == "encoding" and item.get("attr") == "space":
                text = _axis_range(item)
            if text:
                parts.setdefault(item.get("field", ""), []).append(text)
    settings = [
        ("axes" if not field else f"axis {ref(field)}", ", ".join(texts))
        for field, texts in parts.items()
    ]
    if legends := _legends(root, ws, ref):
        settings.append(("legends", legends))
    return settings + _sheet_compute_using(ws, ref)


def _sheet_compute_using(
    ws: etree._Element, ref: Callable[[str], str]
) -> list[tuple[str, str]]:
    """Say along which fields each calculation placed on a sheet computes.

    Tableau writes the sheet's own Compute Using as the ``<table-calc>`` of the
    field's ``<column-instance>``; it wins over the field's default in the copy of
    its calculation. Only calculated fields count: quick table calculations on a
    plain field (e.g. ``pcto:sum:Amount:qk``) are not read.

    Returns:
        ``(compute using <field>, <field>, …)`` per calculation with a direction, in
        file order; [] without one.
    """
    settings: list[tuple[str, str]] = []
    for deps in ws.iterfind(".//datasource-dependencies"):
        ds_name = deps.get("datasource", "")
        own: dict[str, list[str]] = {}
        for inst in deps.iterfind("column-instance"):
            if using := _compute_using(inst.find("table-calc")):
                own.setdefault(inst.get("column", ""), using)
        for col in deps.iterfind("column"):
            calc = col.find("calculation")
            if calc is None:
                continue
            name = col.get("name", "")
            if using := own.get(name) or _compute_using(calc.find("table-calc")):
                settings.append(
                    (
                        f"compute using {ref(f'[{ds_name}].{name}')}",
                        ", ".join(ref(f) for f in using),
                    )
                )
    return settings


def _annotations(ws: etree._Element) -> list[tuple[str, str]]:
    """Read the annotations of a worksheet's view, in file order.

    Only the text of the runs is read, never a ``hyperlink`` attribute; no id, and
    no coordinates of a point or mark annotation, since those are data values. The
    annotations of story points sit outside the worksheet's table and are not read.

    Returns:
        ``(class, text)`` per annotation, the text on one line.
    """
    return [
        (a.get("class", "?"), _runs_text(a))
        for a in ws.iterfind("table/annotations/annotation")
    ]
