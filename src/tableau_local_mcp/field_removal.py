"""Removing a calculated field, parameter or set: the check first, then the clean-up.

A calculated field, parameter or set that a direct use with role ``use`` still names is not
removed: the error says by kind and caption what has to be removed or changed first, marks
every place no tool can change, and names the one tool or way that helps. Something unused
is removed together with its copies and the entries that only describe or organise it.
"""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.field_lookup import _sets
from tableau_local_mcp.field_reading import (
    _ACTION_PLACES,
    _CALC_KINDS,
    _ENCODINGS,
    _FIELD_PLACES,
    _all_fields,
    _field_names,
    _instance_columns,
    _resolve_chain,
)
from tableau_local_mcp.field_uses import (
    _accepted_owners,
    _field_of,
    _find_uses,
    _sheet_datasource,
    _Use,
)
from tableau_local_mcp.formula_fields import _PARAMETERS, _is_calculated_field
from tableau_local_mcp.hierarchy_xml import _is_hierarchy_item, _remove_hierarchy
from tableau_local_mcp.set_xml import _set_form
from tableau_local_mcp.xml_helpers import _dependency_copies, _ds_label

# The place of the values a story point stores; the tools leave them, so they never refuse
_STORY_POINT_VALUE = "story point value"

# The places of a pane's encodings: the child tags of <encodings> and their place names
_ENCODING_PLACES = (
    *_ENCODINGS.values(),
    *("color", "size", "shape", "tooltip", "path"),
)

_SHEET_PLACES = (
    *("rows", "columns", "filter", "condition", "Top N", "sort", "reference line"),
    *("title", "tooltip text", "annotation", "table calculation"),
    *_ENCODING_PLACES,
)

# The places of a dashboard's own zones; in a device layout or a story no tool changes them
_DASHBOARD_PLACES = (
    *("filter card", "parameter control", "text"),
    *("color legend", "size legend", "shape legend"),
)

# (kind, place) pairs a tool can change; every other place: "no tool can change it". An
# action place counts only for a workbook-level action (see ``_workbook_actions``)
_CHANGEABLE: frozenset[tuple[str, str]] = frozenset(
    (
        *(("sheet", place) for place in _SHEET_PLACES),
        *(("dashboard", place) for place in _DASHBOARD_PLACES),
        *(("datasource", place) for place in ("filter", "condition", "Top N")),
        *(("action", place) for place in _ACTION_PLACES.values()),
        *_FIELD_PLACES.items(),
    )
)

# Names per kind the error lists before "N more"
_MAX_NAMES = 10

_PLURALS = {"story": "stories"}


def _blocking(uses: list[_Use]) -> list[_Use]:
    """Return the uses that keep a field from being removed.

    Returns:
        The direct uses with role ``use``, but the values stored per story point.
    """
    return [
        u
        for u in uses
        if u.direct and u.role == "use" and u.place != _STORY_POINT_VALUE
    ]


def _action_captions(actions: list[etree._Element]) -> set[str]:
    """Return the captions, else the names, of actions.

    Returns:
        The names the use search gives these actions.
    """
    return {
        a.get("caption", "") or a.get("name", "")
        for a in actions
        if isinstance(a.tag, str)
    }


def _workbook_actions(root: etree._Element) -> set[str]:
    """Return the names of the workbook-level actions no datasource action shares.

    ``_Use`` holds no element, so an action use is told apart by its name only; a name
    that a datasource action also has counts as datasource level, so the check refuses
    too often rather than too rarely.

    Returns:
        The captions (else names) of the actions under the workbook's ``<actions>``
        that no action under a datasource's ``<actions>`` has.
    """
    workbook = _action_captions(root.findall("./actions/*"))
    datasource = _action_captions(root.findall("./datasources/datasource/actions/*"))
    return workbook - datasource


def _changeable(use: _Use, workbook_actions: set[str]) -> bool:
    """Tell whether a tool can change a use.

    Returns:
        True for a pair of ``_CHANGEABLE``, for an action only a workbook-level one.
    """
    if (use.kind, use.place) not in _CHANGEABLE:
        return False
    return use.kind != "action" or use.name in workbook_actions


def _item(kind: str, name: str, places: list[str]) -> str:
    """Return one named owner with its places, e.g. ``sheet 'P' (rows, color)``.

    The place that only says what the owner is (``formula`` of a formula) is left out.

    Returns:
        The text for the error.
    """
    shown = [p for p in places if p != _FIELD_PLACES.get(kind)]
    suffix = f" ({', '.join(shown)})" if shown else ""
    if kind == "workbook":
        return f"the workbook{suffix}"
    return f"{kind} '{name}'{suffix}"


def _items(uses: list[_Use]) -> tuple[list[str], bool]:
    """Return the owners of uses, grouped by kind, at most ``_MAX_NAMES`` per kind.

    Returns:
        The texts in first-seen order, each kind cut with ``N more <kinds>``, and whether
        a kind had more than ``_MAX_NAMES`` names.
    """
    by_kind: dict[str, dict[str, list[str]]] = {}
    for use in uses:
        places = by_kind.setdefault(use.kind, {}).setdefault(use.name, [])
        if use.place not in places:
            places.append(use.place)
    items: list[str] = []
    cut = False
    for kind, names in by_kind.items():
        listed = list(names.items())
        items.extend(_item(kind, name, places) for name, places in listed[:_MAX_NAMES])
        more = len(listed) - _MAX_NAMES
        if more > 0:
            cut = True
            items.append(f"{more} more {_PLURALS.get(kind, kind + 's')}")
    return items, cut


def _join(items: list[str]) -> str:
    """Return items joined with commas and a final ``and``.

    Returns:
        ``a``, ``a and b``, ``a, b and c``.
    """
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


def _is_group_bin_or_parameter(ds: etree._Element, elem: etree._Element) -> bool:
    """Tell whether an element is a group, a bin or a parameter.

    Returns:
        True for a parameter, a bin or group column, or a ``<group>`` that is no set.
    """
    if ds.get("name") == _PARAMETERS:
        return True
    if elem.tag == "group":
        return elem not in _sets(ds)
    calc = elem.find("calculation")
    calc_class = calc.get("class", "") if calc is not None else ""
    return _CALC_KINDS.get(calc_class) in ("bin", "group")


def _hint(ds: etree._Element, elem: etree._Element, uses: list[_Use]) -> str | None:
    """Return the one line that says how else the change can be made.

    A parameter's value is stored as a ``class='tableau'`` calculation too, but it is no
    calculated field.

    Returns:
        The line for a calculated field, a set ``modify_set`` can change, or a
        group, bin or parameter only formulas use; None otherwise. A removed parameter
        is meant to be gone, not renamed, so its line points to a fixed value instead.
    """
    if ds.get("name") != _PARAMETERS and _is_calculated_field(ds, elem):
        return "To change only the formula, use modify_calculated_field."
    if elem in _sets(ds) and _set_form(elem) != "other":
        return "To change the set in place, use modify_set."
    if all(u.kind == "formula" for u in uses) and _is_group_bin_or_parameter(ds, elem):
        if ds.get("name") == _PARAMETERS:
            return (
                "Replace it in the formulas with a fixed value through "
                "modify_calculated_field, or remove the fields that use it."
            )
        return (
            "Add a new one under another name, change the formulas with "
            "modify_calculated_field, then remove the old one."
        )
    return None


def _refusal(
    root: etree._Element, ds: etree._Element, elem: etree._Element, uses: list[_Use]
) -> str:
    """Return the error for a field the blocking ``uses`` still name.

    Returns:
        The head line with the places a tool can change, the places no tool can change,
        the pointers to removing the sheet (only when another worksheet stays), to
        removing a legend zone and to ``list_field_dependencies``, and the hint,
        each part only when it applies.
    """
    caption = next(f.caption for f in _all_fields(ds) if f.elem is elem)
    workbook_actions = _workbook_actions(root)
    changeable = [u for u in uses if _changeable(u, workbook_actions)]
    fixed = [u for u in uses if not _changeable(u, workbook_actions)]
    items, cut = _items(changeable)
    fixed_items, fixed_cut = _items(fixed)
    if items:
        head = f"Can't remove '{caption}': first remove it from {_join(items)}."
    else:
        head = f"Can't remove '{caption}': it is still used."
    notes: list[str] = []
    if fixed_items:
        text = _join(fixed_items)
        notes.append(f"{text[0].upper()}{text[1:]}: no tool can change it.")
    # Removing every sheet is no way out; a story's nested worksheet copies don't count
    sheets = {u.name for u in uses if u.kind == "sheet"}
    every_sheet = {w.get("name", "") for w in root.findall("./worksheets/worksheet")}
    if sheets and not sheets >= every_sheet:
        notes.append("Removing the sheet also works.")
    if any(u.place.endswith("legend") for u in changeable):
        notes.append("Remove a legend with remove_dashboard_item.")
    if cut or fixed_cut:
        notes.append("See every use with list_field_dependencies.")
    lines = [head, " ".join(notes), _hint(ds, elem, uses) or ""]
    return "\n".join(line for line in lines if line)


def _refuse_if_used(
    root: etree._Element, ds: etree._Element, elem: etree._Element
) -> list[_Use]:
    """Raise ToolFailure when a direct use with role "use" exists; else return all uses.

    Values stored per story point are no such use: the tools leave them, so a field used
    only there counts as unused.

    Returns:
        Every use ``_find_uses`` finds, for the clean-up after the check.

    Raises:
        ToolFailure: If a blocking use exists, or the datasource holds a second field of
            the element's internal name.
    """
    try:
        uses = _find_uses(root, ds, elem)
    except ValueError as error:
        name = elem.get("name", "")
        raise ToolFailure(
            f"Datasource '{_ds_label(ds)}' holds two fields named {name}; "
            "remove or rename one in Tableau first."
        ) from error
    blocking = _blocking(uses)
    if blocking:
        raise ToolFailure(_refusal(root, ds, elem, blocking))
    return uses


# The entries that only describe or organise a field, found from the root: the path and
# the attribute holding the reference ("" = element text)
_CLEANUP: tuple[tuple[str, str], ...] = (
    (".//folder-item", "name"),
    (".//drill-path/field", ""),
    (".//default-sorts/*", "column"),
    (
        ".//style-rule/format",
        "field",
    ),  # number format, width, height, display, format: …
    (
        ".//style-rule/encoding",
        "field",
    ),  # default colours, colours on a sheet, axis range
    (".//windows//card", "param"),
    (".//windows//highlight/color-one-way/field", ""),
)

# The subtrees holding what a story point saved; the clean-up leaves them
_DELTAS = frozenset({"currentDeltas", "capturedDeltas"})

# The kinds of the "organised in" uses the reply names, in this order
_ORGANISERS = ("folder", "hierarchy")


def _own_datasource(
    root: etree._Element, elem: etree._Element
) -> etree._Element | None:
    """Return the datasource the bare chains of an element belong to.

    Returns:
        The nearest top-level datasource around the element, else the datasource of the
        worksheet around it, else None.
    """
    datasources = root.find("datasources")
    for ancestor in elem.iterancestors("datasource"):
        if datasources is not None and ancestor.getparent() is datasources:
            return ancestor
    sheet = next(elem.iterancestors("worksheet"), None)
    return _sheet_datasource(root, sheet) if sheet is not None else None


def _kept(entry: etree._Element, removed: etree._Element) -> bool:
    """Tell whether the clean-up leaves ``entry`` alone while ``removed`` goes.

    Returns:
        True inside a story point's values and inside the removed element itself.
    """
    return entry is removed or any(
        a is removed or a.tag in _DELTAS for a in entry.iterancestors()
    )


def _set_beside_field(ds: etree._Element, elem: etree._Element) -> bool:
    """Tell whether an element is a set that shares its stored name with a field.

    Returns:
        True for a ``<group>`` whose references must name the set itself.
    """
    accepted = _accepted_owners(ds, _field_of(ds, elem))
    return elem.tag == "group" and accepted == {"set", "both"}


def _remove_emptied_hierarchies(paths: list[etree._Element]) -> list[str]:
    """Remove the hierarchies among ``paths`` that have no field left.

    Returns:
        The names of the removed hierarchies.
    """
    removed: list[str] = []
    for path in dict.fromkeys(paths):
        holder = path.getparent()
        ds = holder.getparent() if holder is not None else None
        if ds is not None and path.find("field") is None:
            removed.append(path.get("name", ""))
            _remove_hierarchy(ds, path)
    return removed


def _remove_with_copies(
    root: etree._Element, ds: etree._Element, elem: etree._Element
) -> list[str]:
    """Remove the copies of a field and the entries that only describe or organise it.

    A reference counts when it names the field's datasource and stored name with an owner
    the field accepts. Folder items, hierarchy fields and default sorts store the bare
    name, which a field and a set of the same name share; for such a set these entries
    are the field's and stay. The field's ``<map>`` in a Measure Names colour goes.
    Story-point values stay, and so do an emptied ``<datasource-dependencies>``,
    ``<style-rule>`` or ``<encoding>``; an emptied ``<default-sorts>``
    goes, as the schema wants at least one sort, and so does a hierarchy left without
    a field. ``elem`` itself is not removed.

    Returns:
        The names of the removed hierarchies.
    """
    field = _field_of(ds, elem)
    ds_name = ds.get("name", "")
    accepted = _accepted_owners(ds, field)
    shared = _set_beside_field(ds, elem)
    names = _field_names(root)
    instances = _instance_columns(root)

    def names_field(chain: str, own: etree._Element | None) -> bool:
        found = _resolve_chain(root, chain.strip(), own, names, instances)
        if found is None:
            return False
        found_ds, name, owner = found
        if (found_ds, name) != (ds_name, field.name) or owner not in accepted:
            return False
        return not (shared and owner == "both")

    deps = [
        d
        for d in root.iter("datasource-dependencies")
        if d.get("datasource") == ds_name
    ]
    candidates = [i for d in deps for i in d.findall("column-instance")]
    candidates += ds.findall("column-instance")
    targets = [i for i in candidates if names_field(i.get("name", ""), ds)]
    for path, attr in _CLEANUP:
        for entry in root.iterfind(path):
            value = entry.get(attr, "") if attr else entry.text or ""
            if _is_hierarchy_item(entry):
                continue
            if value and names_field(value, _own_datasource(root, entry)):
                targets.append(entry)
    # A Measure Names colour names each measure in quotes in a bucket; the bucket's
    # <map> goes. Dimension colours hold values ("East"), never read as field names
    for bucket in root.iterfind(".//style-rule/encoding[@attr='color']/map/bucket"):
        map_elem = bucket.getparent()
        encoding = map_elem.getparent() if map_elem is not None else None
        if map_elem is None or encoding is None:
            continue
        if not encoding.get("field", "").endswith("[:Measure Names]"):
            continue
        chain = (bucket.text or "").strip('"')
        if chain and names_field(chain, _own_datasource(root, encoding)):
            targets.append(map_elem)
    if elem.tag != "group":
        targets += _dependency_copies(root, ds_name, field.name)
    emptied: list[etree._Element] = []
    paths: list[etree._Element] = []
    for target in dict.fromkeys(targets):
        parent = target.getparent()
        if parent is None or _kept(target, elem):
            continue
        parent.remove(target)
        if parent.tag == "default-sorts" and len(parent) == 0:
            emptied.append(parent)
        elif parent.tag == "drill-path":
            paths.append(parent)
    for sorts in emptied:
        holder = sorts.getparent()
        if holder is not None:
            holder.remove(sorts)
    return _remove_emptied_hierarchies(paths)


def _organiser_note(uses: list[_Use], emptied: list[str]) -> str:
    """Return the line that names the folders and hierarchies a field was removed from.

    Returns:
        ``Also removed from folder 'Money' and hierarchy 'Geo'.``: folders first, then
        hierarchies, each in use order and once; then a sentence per hierarchy of
        ``emptied``; "" when there is nothing to say.
    """
    items = [
        f"{kind} '{use.name}'"
        for kind in _ORGANISERS
        for use in uses
        if use.role == "organised in" and use.kind == kind
    ]
    items = list(dict.fromkeys(items))
    notes = [f"Also removed from {_join(items)}."] if items else []
    notes += [
        f"Hierarchy '{name}' had no other field and was removed." for name in emptied
    ]
    return " ".join(notes)


def _remove_unused(
    root: etree._Element, ds: etree._Element, elem: etree._Element
) -> str:
    """Remove a field, parameter or set nothing uses, with its copies and entries.

    The check runs first: the ToolFailure of ``_refuse_if_used`` leaves the workbook
    unchanged.

    Returns:
        The folder and hierarchy line of ``_organiser_note``, or "". A set that shares
        its name with a field leaves the field's folders and hierarchies, so it gets "".
    """
    uses = _refuse_if_used(root, ds, elem)
    shared = _set_beside_field(ds, elem)
    emptied = _remove_with_copies(root, ds, elem)
    ds.remove(elem)
    return "" if shared else _organiser_note(uses, emptied)
