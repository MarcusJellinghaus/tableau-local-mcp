"""Worksheet helpers shared by the worksheet tools.

Dependencies, window, cards on the window's edges, filter boxes, replacing same-field
filters, uuid,
marks and palettes.
"""

import copy
import uuid
from collections.abc import Iterable
from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.xml_helpers import _ds_label, _table_style_rule
from tableau_local_mcp.xml_order import (
    _WORKBOOK_ORDER,
    _insert_after_last,
    _insert_in_order,
    _zone_kind,
)

_NS_USER = "http://www.tableausoftware.com/xml/user"

# Mark-type input name (lower case) -> the schema's mark class
_MARK_TYPES: dict[str, str] = {
    "automatic": "Automatic",
    "bar": "Bar",
    "line": "Line",
    "area": "Area",
    "circle": "Circle",
    "square": "Square",
    "shape": "Shape",
    "pie": "Pie",
    "gantt bar": "GanttBar",
    "text": "Text",
    "map": "Multipolygon",
    "polygon": "Polygon",
    "density": "Heatmap",
}

# Child order of a worksheet's <table>, from Workbook-VisualSpecification-G in
# twb_2026.3.0.xsd
_TABLE_ORDER = [
    "view",
    "style",
    "panes",
    "mark-layout",
    "rows",
    "cols",
    "table-calc-densification",
    "pages",
    "join-lod-include-overrides",
    "join-lod-exclude-overrides",
    "subtotals",
    "table-calculations",
    "show-full-range",
    "extend-time-series",
    "consider-zeros-empty",
    "percentages",
    "mark-labels",
    "annotations",
    "page-trail-options",
    "trail-overrides",
    "tooltip-style",
]

# Child order of a <pane>, from Workbook-PaneSpecification-G in twb_2026.3.0.xsd
_PANE_ORDER = [
    "view",
    "mark",
    "mark-sizing",
    "add-in",
    "encodings",
    "label-data",
    "dropline",
    "trendline",
    "reference-line",
    "customized-tooltip",
    "customized-label",
    "style",
]

# Tags that come before a new <datasource-dependencies> in a worksheet's <view>
_DEPS_PRECEDING: tuple[str, ...] = (
    "datasources",
    "mapsources",
    "datasource-dependencies",
)


def _new_uuid() -> str:
    """Return a new simple-id uuid in Tableau's form, "{XXXXXXXX-...}" in upper case.

    Returns:
        The uuid text with braces.
    """
    return "{" + str(uuid.uuid4()).upper() + "}"


def _add_dependencies(
    view: etree._Element, ds: etree._Element, infos: Iterable[dict[str, Any]]
) -> None:
    """Add what the view needs to use the fields in ``infos`` (dicts of _resolve_field_full).

    Adds, only when missing: the datasource entry in <view><datasources>, the view's
    <datasource-dependencies datasource=…>, a copy of each field's <column> and its
    <column-instance>. Names are compared through ``get`` because they may hold
    apostrophes, which an XPath literal can't.
    """
    ds_name = ds.get("name", "")
    dss = view.find("datasources")
    if dss is None:
        dss = etree.Element("datasources")
        view.insert(0, dss)
    if not any(d.get("name") == ds_name for d in dss.findall("datasource")):
        ds_ref = etree.SubElement(dss, "datasource")
        ds_ref.set("caption", ds.get("caption", ds_name))
        ds_ref.set("name", ds_name)

    deps = next(
        (
            d
            for d in view.findall("datasource-dependencies")
            if d.get("datasource") == ds_name
        ),
        None,
    )
    if deps is None:
        deps = etree.Element("datasource-dependencies")
        deps.set("datasource", ds_name)
        _insert_after_last(view, deps, _DEPS_PRECEDING)

    columns = {c.get("name") for c in deps.findall("column")}
    instances = {c.get("name") for c in deps.findall("column-instance")}
    for info in infos:
        # The column's real name: internal_name may lack " (Custom SQL Query)"
        col_name = info["column_elem"].get("name", "")
        if col_name not in columns:
            deps.append(copy.deepcopy(info["column_elem"]))
            columns.add(col_name)
        qname = info["qualified_name"]
        if qname not in instances:
            ci = etree.SubElement(deps, "column-instance")
            ci.set("column", col_name)
            ci.set("derivation", info["derivation"])
            ci.set("name", qname)
            ci.set("pivot", "key")
            ci.set("type", info["ci_type"])
            instances.add(qname)


def _find_worksheet_window(root: etree._Element, name: str) -> etree._Element | None:
    """Return the sheet's <window class='worksheet'>, or None; never creates one.

    Matching by class as well as name keeps a dashboard of the same name out.

    Returns:
        The ``<window>`` element, or None when the sheet has none.
    """
    return next(
        (
            w
            for w in root.findall("./windows/window[@class='worksheet']")
            if w.get("name") == name
        ),
        None,
    )


def _worksheet_window(
    root: etree._Element, name: str, hidden: bool = False
) -> etree._Element:
    """Return the sheet's <window class='worksheet'>, creating the full one when missing.

    A new window holds <cards> (left: pages, filters, marks; top: columns, rows, title)
    and a <simple-id>, as tableau_create_worksheet always wrote it. A new window is
    visible, so the sheet has a tab, unless ``hidden``; an existing window keeps its
    state. A missing <windows> is created at its place in the workbook, before
    <thumbnails>.

    Returns:
        The existing or new ``<window>`` element.
    """
    existing = _find_worksheet_window(root, name)
    if existing is not None:
        return existing

    win = etree.Element("window", nsmap={"user": _NS_USER})
    win.set("class", "worksheet")
    if hidden:
        win.set("hidden", "true")
    win.set("name", name)

    cards = etree.SubElement(win, "cards")
    left = etree.SubElement(cards, "edge")
    left.set("name", "left")
    left_strip = etree.SubElement(left, "strip")
    left_strip.set("size", "234")
    for card_type in ("pages", "filters", "marks"):
        etree.SubElement(left_strip, "card").set("type", card_type)
    top = etree.SubElement(cards, "edge")
    top.set("name", "top")
    for card_type in ("columns", "rows"):
        strip = etree.SubElement(top, "strip")
        strip.set("size", "2147483647")
        etree.SubElement(strip, "card").set("type", card_type)
    title_strip = etree.SubElement(top, "strip")
    title_strip.set("size", "0")
    etree.SubElement(title_strip, "card").set("type", "title")

    etree.SubElement(win, "simple-id").set("uuid", _new_uuid())

    windows = root.find("windows")
    if windows is None:
        windows = _insert_in_order(root, "windows", _WORKBOOK_ORDER)
    windows.append(win)
    return win


def _is_hidden(win: etree._Element) -> bool:
    """Whether a <window> is hidden: the schema's boolean, so "true" or "1".

    Returns:
        True for ``hidden='true'`` or ``hidden='1'``; False otherwise or without it.
    """
    return win.get("hidden") in ("true", "1")


def _find_cards(
    cards: etree._Element, card_type: str, param: str
) -> list[etree._Element]:
    """Return the cards of that type showing ``param``, such as a legend or filter card.

    Returns:
        The matching ``<card>`` elements.
    """
    return [
        card
        for card in cards.iter("card")
        if card.get("type") == card_type and card.get("param") == param
    ]


def _add_right_card(
    cards: etree._Element,
    card_type: str,
    param: str,
    pane_spec_id: str | None = None,
) -> None:
    """Append a card in a new strip of the right edge, created when missing.

    The card gets ``pane-specification-id`` only when ``pane_spec_id`` is given, as a
    legend has it and a filter card does not; the attribute order is
    ``pane-specification-id``, ``param``, ``type``, as Tableau writes it.
    """
    edge = next((e for e in cards.findall("edge") if e.get("name") == "right"), None)
    if edge is None:
        edge = etree.SubElement(cards, "edge")
        edge.set("name", "right")
    strip = etree.SubElement(edge, "strip")
    strip.set("size", "160")
    card = etree.SubElement(strip, "card")
    if pane_spec_id is not None:
        card.set("pane-specification-id", pane_spec_id)
    card.set("param", param)
    card.set("type", card_type)


def _remove_cards(matches: list[etree._Element]) -> None:
    """Remove the cards, then each strip and edge they leave empty."""
    for card in matches:
        element = card
        parent = element.getparent()
        # card, then its strip, then its edge; <cards> itself stays
        while parent is not None:
            parent.remove(element)
            if len(parent) or parent.tag == "cards":
                break
            element, parent = parent, parent.getparent()


def _show_filter_box(
    root: etree._Element, ws_name: str, view: etree._Element, column: str
) -> None:
    """Show the filter card of ``column`` on the sheet and add it to the view's <slices>.

    The card goes into a new strip of the window's right edge, without
    ``pane-specification-id``; a missing window is created, a window without
    ``<cards>`` gets one as its first child. A new ``<slices>`` goes directly before
    ``<aggregation>``, else at the end of the view. Card and slice entry are added
    only when missing. ``is None`` checks are explicit: an lxml element without
    children is falsy.
    """
    win = _worksheet_window(root, ws_name)
    cards = win.find("cards")
    if cards is None:
        cards = etree.Element("cards")
        win.insert(0, cards)
    if not _find_cards(cards, "filter", column):
        _add_right_card(cards, "filter", column)

    slices = view.find("slices")
    if slices is None:
        slices = etree.Element("slices")
        aggregation = view.find("aggregation")
        if aggregation is not None:
            aggregation.addprevious(slices)
        else:
            view.append(slices)
    if column not in [c.text for c in slices.findall("column")]:
        etree.SubElement(slices, "column").text = column


def _remove_filter_box(
    root: etree._Element, ws_name: str, view: etree._Element, column: str
) -> None:
    """Remove the filter card and the <slices> entry of exactly ``column``; nothing else.

    The window is only looked up, never created: without one the card cleanup is
    skipped and ``<slices>`` is still cleaned. A ``<slices>`` left empty goes too.
    """
    win = _find_worksheet_window(root, ws_name)
    cards = win.find("cards") if win is not None else None
    if cards is not None:
        _remove_cards(_find_cards(cards, "filter", column))

    slices = view.find("slices")
    if slices is not None:
        for entry in slices.findall("column"):
            if entry.text == column:
                slices.remove(entry)
        if len(slices) == 0:
            view.remove(slices)


def _remove_same_field_filters(
    view: etree._Element, column_ref: str
) -> list[etree._Element]:
    """Remove filters on the same datasource and prefix:name as column_ref, any suffix.

    A new filter replaces an old one on the same field and derivation, so a
    ``none:`` filter goes whatever its suffix, while date-part filters on the
    same field (``yr:``, ``mn:`` ...) stay.

    Returns:
        The removed ``<filter>`` elements, so callers can remove their filter
        boxes and name the sheets that share them.
    """

    def key(ref: str) -> str:
        return ref.rsplit(":", 1)[0] if ref.count(":") >= 2 else ref

    wanted = key(column_ref)
    removed: list[etree._Element] = []
    for filt in view.findall("filter"):
        if key(filt.get("column", "")) == wanted:
            view.remove(filt)
            removed.append(filt)
    return removed


def _datasource_note(
    root: etree._Element, given: str | None, ds: etree._Element
) -> str:
    """Name the datasource a tool picked itself among several.

    Parameters doesn't count as a datasource. An empty name counts as none given, as
    the tools pick a datasource themselves for it.

    Returns:
        ``"Datasource: '<label>'."`` when no datasource was given and the workbook has
        several; ``""`` otherwise.
    """
    if given:
        return ""
    others = [
        d
        for d in root.findall("./datasources/datasource")
        if d.get("name") != "Parameters"
    ]
    return f"Datasource: '{_ds_label(ds)}'." if len(others) > 1 else ""


def _mark_class(name: str) -> str:
    """Return the schema's mark class for a mark-type name, ignoring case.

    Returns:
        The mark class, e.g. "GanttBar" for "Gantt Bar".

    Raises:
        ToolFailure: For a name that is not a mark type.
    """
    mark_class = _MARK_TYPES.get(name.strip().lower())
    if mark_class is None:
        names = ", ".join(n.title() for n in _MARK_TYPES)
        raise ToolFailure(f"Invalid mark type '{name}'. Use: {names}")
    return mark_class


def _first_pane(table: etree._Element) -> etree._Element:
    """Return the table's first <pane>; create one inside the existing <panes> when it has none.

    A new pane holds <view><breakdown value='auto'/></view> and an Automatic <mark>, in
    the schema's pane order. A missing <panes> is created at its place in the table.

    Returns:
        The existing or new ``<pane>`` element.
    """
    pane = table.find("panes/pane")
    if pane is not None:
        return pane
    panes = table.find("panes")
    if panes is None:
        panes = _insert_in_order(table, "panes", _TABLE_ORDER)
    pane = etree.SubElement(panes, "pane")
    view = etree.SubElement(pane, "view")
    etree.SubElement(view, "breakdown", value="auto")
    etree.SubElement(pane, "mark", {"class": "Automatic"})
    return pane


def _set_mark_labels(pane: etree._Element, show: bool) -> None:
    """Show or clear the mark labels of a pane: <format attr='mark-labels-show'>.

    Show: exactly one <format attr='mark-labels-show' value='true'> in the pane's
    <style>/<style-rule element='mark'>, created when missing; the pane's <style> is
    its last child, as Tableau writes it. Clear: that format goes, then a style-rule
    and a pane <style> left empty. Other formats stay.
    """
    style = pane.find("style")
    if style is None:
        if not show:
            return
        style = _insert_in_order(pane, "style", _PANE_ORDER)
    # Explicit None check: an lxml element without children is falsy
    rule = next(
        (r for r in style.findall("style-rule") if r.get("element") == "mark"), None
    )
    if rule is None:
        if not show:
            return
        rule = etree.SubElement(style, "style-rule", element="mark")
    for fmt in rule.findall("format"):
        if fmt.get("attr") == "mark-labels-show":
            rule.remove(fmt)
    if show:
        etree.SubElement(rule, "format", attr="mark-labels-show", value="true")
        return
    if len(rule) == 0:
        style.remove(rule)
    if len(style) == 0:
        pane.remove(style)


def _color_field(table: etree._Element) -> str | None:
    """Return the column of the first <encodings>/<color> in the table's panes, or None.

    Returns:
        The colour encoding's ``column`` reference, or None without a colour encoding.
    """
    for color in table.findall("panes/pane/encodings/color"):
        column = color.get("column")
        if column:
            return column
    return None


def _palette_encoding(table: etree._Element, field: str) -> etree._Element:
    """Return a fresh <encoding attr='color' field=…> in the table's mark style rule.

    An existing one for the field is removed first, so the rule holds one per field;
    ``type`` is 'interpolated' for a measure (ref ends in ':qk]') and 'palette'
    otherwise; callers add palette details.

    Returns:
        The new ``<encoding>`` element.
    """
    rule = _table_style_rule(table, "mark")
    for enc in rule.findall("encoding"):
        if enc.get("attr") == "color" and enc.get("field") == field:
            rule.remove(enc)
    enc = etree.SubElement(rule, "encoding")
    enc.set("attr", "color")
    enc.set("field", field)
    enc.set("type", "interpolated" if field.endswith(":qk]") else "palette")
    return enc


def _hide_title(root: etree._Element, ws_name: str) -> bool:
    """Drop the title card from the sheet's window and hide the title on dashboards.

    A strip left without cards goes too. Every dashboard zone showing the sheet itself
    (its name is the sheet and its kind is ``worksheet`` per ``_zone_kind``) gets
    ``show-title='false'``; filter cards and legends of the sheet keep their own setting.

    Limit: a window without ``<cards>`` can't record the hidden state, so
    ``_apply_hidden_titles`` doesn't see it and a later placement of the sheet shows its
    title again. Only the zones that exist now are hidden then.

    Returns:
        True when the hidden state is recorded on the window, False for a window
        without ``<cards>``.
    """
    win = _worksheet_window(root, ws_name)
    recorded = win.find("cards") is not None
    for card in [c for c in win.iter("card") if c.get("type") == "title"]:
        strip = card.getparent()
        if strip is None:
            continue
        strip.remove(card)
        edge = strip.getparent()
        if len(strip) == 0 and edge is not None:
            edge.remove(strip)
    for zone in root.iter("zone"):
        if zone.get("name") == ws_name and _zone_kind(zone) == "worksheet":
            zone.set("show-title", "false")
    return recorded


def _apply_hidden_titles(root: etree._Element, zones: Iterable[etree._Element]) -> None:
    """Set show-title='false' on the zones that show a sheet whose title is hidden.

    A title counts as hidden when the sheet's worksheet window exists, has a
    ``<cards>`` element and no title card in it: that is how ``_hide_title`` stores it
    and the only state ``_show_title`` can undo. A window without ``<cards>`` does not
    count as hidden. Only zones of the sheet itself (``_zone_kind`` is ``worksheet``)
    change; filter cards and legends keep their setting. Windows are matched through
    ``get`` because sheet names may hold apostrophes, which an XPath literal can't.
    """
    windows = root.find("windows")
    for zone in zones:
        name = zone.get("name")
        if not name or _zone_kind(zone) != "worksheet" or windows is None:
            continue
        win = next(
            (
                w
                for w in windows.findall("window")
                if w.get("class") == "worksheet" and w.get("name") == name
            ),
            None,
        )
        cards = win.find("cards") if win is not None else None
        if cards is not None and not any(
            c.get("type") == "title" for c in cards.iter("card")
        ):
            zone.set("show-title", "false")


def _show_title(root: etree._Element, ws_name: str) -> None:
    """Undo ``_hide_title``: the title card back on the window's top edge, zones shown.

    The card goes into a new ``<strip size='0'>`` at the end of the top edge, as a new
    window holds it, only when the window has no title card. ``show-title='false'`` is
    removed only from the zones showing the sheet itself (``show-title='0'`` counts as
    hidden too); a filter card or legend whose title is hidden stays hidden.
    """
    win = _worksheet_window(root, ws_name)
    if not any(c.get("type") == "title" for c in win.iter("card")):
        cards = win.find("cards")
        if cards is not None:
            top = next(
                (e for e in cards.findall("edge") if e.get("name") == "top"), None
            )
            if top is None:
                top = etree.SubElement(cards, "edge")
                top.set("name", "top")
            strip = etree.SubElement(top, "strip")
            strip.set("size", "0")
            etree.SubElement(strip, "card").set("type", "title")
    for zone in root.iter("zone"):
        if (
            zone.get("name") == ws_name
            and _zone_kind(zone) == "worksheet"
            and zone.get("show-title") in ("false", "0")
        ):
            del zone.attrib["show-title"]
