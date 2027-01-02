"""Replace a worksheet's filter, and put one shared filter on several worksheets.

A shared filter is one ``<filter>``, copied unchanged to every sheet, with the same
``filter-group`` number. Both filter tools use this module.
"""

import copy
from typing import Any, NamedTuple

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.dashboard_xml import _board_zones_note, _remove_filter_zones
from tableau_local_mcp.field_lookup import (
    _add_dependencies,
    _legacy_ref,
    _remove_same_field_filters,
    _same_field,
)
from tableau_local_mcp.field_refs import _resolve_sheet_field
from tableau_local_mcp.filter_groups import (
    _shared_sheets,
    _sharing_note,
    _view_filters,
)
from tableau_local_mcp.formula_text import _short_ref
from tableau_local_mcp.replies import _also, _reply
from tableau_local_mcp.sheet_lookup import _worksheet_named
from tableau_local_mcp.worksheet_xml import (
    _TABLE_ORDER,
    _find_cards,
    _find_worksheet_window,
    _remove_filter_box,
)
from tableau_local_mcp.xml_helpers import _ds_label
from tableau_local_mcp.xml_order import (
    _VIEW_PRECEDING,
    _insert_after_last,
    _insert_in_order,
    _zone_kind,
)

# The groupfilter functions of a list of values; Top N and conditions use others
_LIST_FUNCTIONS = {"level-members", "member", "union", "except", "range"}


class _Replaced(NamedTuple):
    """What putting a filter on one sheet removed and what the reply says about it."""

    removed: list[etree._Element]
    zones: list[str]
    repairs: list[str]
    notes: list[str]


def _sheet_view(ws: etree._Element) -> etree._Element:
    """Get or create the ``<view>`` of a worksheet's table.

    Returns:
        The ``<view>`` element.

    Raises:
        ToolFailure: If the worksheet has no ``<table>``.
    """
    table = ws.find(".//table")
    if table is None:
        raise ToolFailure(f"Worksheet '{ws.get('name', '')}' has no <table> element.")
    view = table.find("view")
    if view is None:
        view = _insert_in_order(table, "view", _TABLE_ORDER)
    return view


def _replace_filter(
    root: etree._Element,
    ws: etree._Element,
    filt: etree._Element,
    info: dict[str, Any],
    ds: etree._Element,
    *,
    legacy_ref: str = "",
) -> _Replaced:
    """Put ``filt`` on a sheet in place of its filters on the same field and derivation.

    A replaced filter in another form of the field loses its filter box and its
    dashboard filter cards, which name that form. A sheet without a table or a hidden
    field is refused with a ``ToolFailure``.

    Returns:
        The removed filters, the boards and repairs of the removed cards and the
        notes about the field.
    """
    name = ws.get("name", "")
    view = _sheet_view(ws)
    column = str(info["qualified_ref"])
    removed = _remove_same_field_filters(view, column, legacy_ref=legacy_ref)
    zones: list[str] = []
    repairs: list[str] = []
    for old in removed:
        if (old_ref := old.get("column", "")) != column:
            _remove_filter_box(root, name, view, old_ref)
            labels, notes = _remove_filter_zones(root, name, old_ref)
            zones += labels
            repairs += notes
    _insert_after_last(view, filt, _VIEW_PRECEDING)
    return _Replaced(removed, zones, repairs, _add_dependencies(view, ds, [info]))


def _check_shared_type(filter_type: str) -> None:
    """Refuse a shared filter that isn't a list of values.

    Raises:
        ToolFailure: If ``filter_type`` is not categorical.
    """
    if filter_type != "categorical":
        raise ToolFailure(
            "Only categorical filters can be shared; omit shared_worksheet_names."
        )


def _check_sheet_datasource(ws: etree._Element, ds: etree._Element) -> None:
    """Refuse a sheet that uses data sources, but not the filter's.

    Parameters doesn't count; a sheet that lists no data source yet passes.

    Raises:
        ToolFailure: If the sheet's view lists other data sources only.
    """
    used = {
        d.get("name") for d in ws.findall("./table/view/datasources/datasource")
    } - {"Parameters"}
    if used and ds.get("name") not in used:
        raise ToolFailure(
            f"Worksheet '{ws.get('name', '')}' doesn't use the data source"
            f" '{_ds_label(ds)}', so it can't share the filter."
        )


def _shared_worksheets(
    root: etree._Element,
    first: etree._Element,
    names: list[str],
    ds: etree._Element,
) -> list[etree._Element]:
    """Find the sheets that share a filter: ``first`` and those in ``names``.

    A sheet named twice, in any case, counts once.

    Returns:
        The ``<worksheet>`` elements, ``first`` first.

    Raises:
        ToolFailure: If a name is unknown, there are fewer than two sheets, or a
            sheet doesn't use the data source.
    """
    sheets = list(dict.fromkeys([first, *(_worksheet_named(root, n) for n in names)]))
    if len(sheets) < 2:
        raise ToolFailure(
            "A shared filter needs two different worksheets; name another one in"
            " shared_worksheet_names, or omit it."
        )
    for ws in sheets:
        _check_sheet_datasource(ws, ds)
    return sheets


def _is_value_list(filt: etree._Element) -> bool:
    """Tell whether a filter is a list of values, not a range, Top N or condition.

    Returns:
        True for a categorical filter whose groupfilters only list members.
    """
    return filt.get("class") == "categorical" and all(
        g.get("function") in _LIST_FUNCTIONS for g in filt.iter("groupfilter")
    )


def _content(filt: etree._Element) -> str:
    """Write a filter so that two filters with the same content compare equal.

    Returns:
        The canonical XML without ``filter-group`` and whitespace.
    """
    plain = copy.deepcopy(filt)
    plain.attrib.pop("filter-group", "")
    plain.tail = None
    xml = etree.tostring(plain, encoding="unicode")
    return str(etree.canonicalize(xml, strip_text=True))


def _existing_filter(
    sheets: list[etree._Element], info: dict[str, Any]
) -> tuple[etree._Element, etree._Element]:
    """Find the one filter on the field that the sheets can join.

    Returns:
        The worksheet and ``<filter>`` to copy: the first with a ``filter-group``
        number, else the first.

    Raises:
        ToolFailure: If no sheet has a filter on the field, one is no list of
            values, or they differ in content or number.
    """
    same = _same_field(str(info["qualified_ref"]), legacy_ref=_legacy_ref(info))
    found = [
        (ws, filt)
        for ws in sheets
        for filt in _view_filters(ws)
        if same(filt.get("column", ""))
    ]
    remedy = "give values or mode='all'"
    if not found:
        names = _quoted_list([ws.get("name", "") for ws in sheets])
        raise ToolFailure(f"None of {names} has a filter on the field; {remedy}.")
    for ws, filt in found:
        if not _is_value_list(filt):
            raise ToolFailure(
                f"The filter on '{ws.get('name', '')}' isn't a list of values, so it"
                f" can't be shared; {remedy}."
            )
    numbers = {filt.get("filter-group") for _, filt in found} - {None}
    if len({_content(filt) for _, filt in found}) > 1 or len(numbers) > 1:
        names = _quoted_list(list(dict.fromkeys(ws.get("name", "") for ws, _ in found)))
        raise ToolFailure(f"The filters on {names} differ; {remedy} to replace them.")
    return next((pair for pair in found if pair[1].get("filter-group")), found[0])


def _template_info(
    root: etree._Element,
    ws: etree._Element,
    template: etree._Element,
    ds: etree._Element,
) -> dict[str, Any]:
    """Resolve the field of the filter to copy, which may differ from the input's.

    Returns:
        The info of the template's ``column``.

    Raises:
        ToolFailure: If the column is not the form the field has today.
    """
    column = template.get("column", "")
    info = _resolve_sheet_field(root, column, ds, data_source_parameter=True)
    if info is None or info["qualified_ref"] != column:
        raise ToolFailure(
            f"The filter on '{ws.get('name', '')}' uses an old form of the field"
            f" ({_short_ref(column)}); give values or mode='all' to replace it."
        )
    return info


def _join_filter(
    root: etree._Element,
    sheets: list[etree._Element],
    info: dict[str, Any],
    ds: etree._Element,
) -> tuple[etree._Element, dict[str, Any], str]:
    """Pick the filter the sheets join, without changing the workbook.

    Returns:
        The ``<filter>`` to copy, the info of its field and the name of its sheet.
    """
    ws, template = _existing_filter(sheets, info)
    return template, _template_info(root, ws, template, ds), ws.get("name", "")


def _share_filter(
    root: etree._Element,
    sheets: list[etree._Element],
    template: etree._Element,
    info: dict[str, Any],
    ds: etree._Element,
    group: str,
) -> list[_Replaced]:
    """Put a copy of ``template`` with filter-group ``group`` on every sheet.

    Returns:
        The result of ``_replace_filter`` per sheet, in the order of ``sheets``.
    """
    results = []
    for ws in sheets:
        filt = copy.deepcopy(template)
        filt.set("filter-group", group)
        results.append(
            _replace_filter(root, ws, filt, info, ds, legacy_ref=_legacy_ref(info))
        )
    return results


def _sheets_with_card(root: etree._Element, names: list[str], column: str) -> list[str]:
    """Pick the sheets that have a filter box or a dashboard filter card on ``column``.

    Returns:
        Those of ``names``, in their order.
    """
    on_boards = {
        zone.get("name")
        for zone in root.iter("zone")
        if zone.get("param") == column and _zone_kind(zone) == "filter"
    }
    found = []
    for name in names:
        win = _find_worksheet_window(root, name)
        cards = win.find("cards") if win is not None else None
        box = cards is not None and bool(_find_cards(cards, "filter", column))
        if box or name in on_boards:
            found.append(name)
    return found


def _quoted_list(names: list[str]) -> str:
    return ", ".join(f"'{name}'" for name in names)


def _shared_reply(
    root: etree._Element,
    sheets: list[etree._Element],
    results: list[_Replaced],
    column: str,
    group: str,
    *,
    copied_from: str = "",
) -> str:
    """Say what happened on each sheet of a shared filter.

    Returns:
        The reply line: the sheets the filter was added on and replaced on, the
        sheet it was copied from, all sheets that share it when some weren't
        named, the field notes, the sheets that keep an old shared filter, the
        other sheets whose filter cards stay and the removed dashboard cards.
    """
    names = [ws.get("name", "") for ws in sheets]
    per_sheet = list(zip(names, results, strict=True))
    added = [name for name, result in per_sheet if not result.removed]
    replaced = [name for name, result in per_sheet if result.removed]
    parts = [
        f"{verb} on {_quoted_list(listed)}"
        for verb, listed in (("added", added), ("replaced", replaced))
        if listed
    ]
    # A removed filter with the number used is still shared with its sheets
    removed = [
        filt
        for result in results
        for filt in result.removed
        if filt.get("filter-group") != group
    ]
    zones = [label for result in results for label in result.zones]
    cards = _sheets_with_card(root, names[1:], column)
    shared_by = {
        names[0],
        *_shared_sheets(
            root, sheets[0], etree.Element("filter", {"filter-group": group})
        ),
    }
    everyone = [
        ws.get("name", "")
        for ws in root.findall("./worksheets/worksheet")
        if ws.get("name", "") in shared_by
    ]
    return _reply(
        f"Shared filter {_short_ref(column)}: {'; '.join(parts)}.",
        f"Copied from '{copied_from}'." if copied_from else "",
        f"Shared by {_quoted_list(everyone)}." if shared_by - set(names) else "",
        *dict.fromkeys(note for result in results for note in result.notes),
        _sharing_note(root, names[0], removed, replaced=True),
        f"Filter cards on {_quoted_list(cards)} stay." if cards else "",
        _also("removed", [_board_zones_note(zones, "filter card")]),
        *(repair for result in results for repair in result.repairs),
    )
