"""Worksheet helpers shared by the worksheet tools: dependencies, window and uuid."""

import copy
import uuid
from collections.abc import Iterable
from typing import Any

from lxml import etree

from tableau_local_mcp.xml_helpers import _insert_after_last

_NS_USER = "http://www.tableausoftware.com/xml/user"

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
        col_name = f"[{info['internal_name']}]"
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


def _worksheet_window(
    root: etree._Element, name: str, hidden: bool = True
) -> etree._Element:
    """Return the sheet's <window class='worksheet'>, creating the full one when missing.

    A new window holds <cards> (left: pages, filters, marks; top: columns, rows, title)
    and a <simple-id>, as tableau_create_worksheet always wrote it. ``hidden`` applies
    only to a new window.

    Returns:
        The existing or new ``<window>`` element.
    """
    for win in root.findall("./windows/window[@class='worksheet']"):
        if win.get("name") == name:
            return win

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

    windows = root.find(".//windows")
    if windows is None:
        windows = etree.SubElement(root, "windows")
    windows.append(win)
    return win
