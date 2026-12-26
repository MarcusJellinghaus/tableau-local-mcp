"""The check the remove tools run before they remove a field, parameter or set.

A calculated field, parameter or set that a direct use with role ``use`` still names is not
removed: the error says by kind and caption what has to be removed or changed first, marks
every place no tool can change, and names the one tool or way that helps.
"""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.field_reading import (
    _ACTION_PLACES,
    _CALC_KINDS,
    _ENCODINGS,
    _FIELD_PLACES,
    _all_fields,
)
from tableau_local_mcp.field_uses import _find_uses, _Use
from tableau_local_mcp.formula_fields import _PARAMETERS, _is_calculated_field
from tableau_local_mcp.set_xml import _set_form, _sets
from tableau_local_mcp.xml_helpers import _ds_label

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

# (kind, place) pairs a tool can change; every other place: "no tool can change it". An
# action place counts only for a workbook-level action (see ``_workbook_actions``)
_CHANGEABLE: frozenset[tuple[str, str]] = frozenset(
    (
        *(("sheet", place) for place in _SHEET_PLACES),
        *(
            ("dashboard", place)
            for place in ("filter card", "parameter control", "text")
        ),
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
        The line for a calculated field, a set ``tableau_modify_set`` can change, or a
        group, bin or parameter only formulas use; None otherwise.
    """
    if ds.get("name") != _PARAMETERS and _is_calculated_field(ds, elem):
        return "To change only the formula, use tableau_modify_calculated_field."
    if elem in _sets(ds) and _set_form(elem) != "other":
        return "To change the set in place, use tableau_modify_set."
    if all(u.kind == "formula" for u in uses) and _is_group_bin_or_parameter(ds, elem):
        return (
            "Add a new one under another name, change the formulas with "
            "tableau_modify_calculated_field, then remove the old one."
        )
    return None


def _refusal(
    root: etree._Element, ds: etree._Element, elem: etree._Element, uses: list[_Use]
) -> str:
    """Return the error for a field the blocking ``uses`` still name.

    Returns:
        The head line with the places a tool can change, the places no tool can change,
        the pointers to removing the sheet and to ``tableau_get_field_dependencies``,
        and the hint, each part only when it applies.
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
    if any(u.kind == "sheet" for u in uses):
        notes.append("Removing the sheet also works.")
    if cut or fixed_cut:
        notes.append("See every use with tableau_get_field_dependencies.")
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
