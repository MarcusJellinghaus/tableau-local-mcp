"""The caption of a field where Tableau stores it outside the field itself.

URL actions name fields by caption in placeholders of their link, e.g. ``<Region>``,
``<[Region]>`` or ``<ATTR(Region)>``, as written or percent-encoded. Highlight and
filter actions list captions in their ``field-captions`` param. A rename writes the new
caption on the field, its copies and these actions; formulas, shelves and filters name
the field by its internal name and stay unchanged.
"""

import re
from dataclasses import dataclass, field
from urllib.parse import quote, unquote

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.action_xml import (
    _ACTION_TAGS,
    _action_sheets,
    _command_params,
    _workbook_actions,
)
from tableau_local_mcp.formula_fields import (
    _PARAMETERS,
    _check_new_field_name,
    _known_fields,
)
from tableau_local_mcp.formula_text import _unbracket
from tableau_local_mcp.xml_helpers import _dependency_copies, _ds_label

# Characters a field-captions list or a link placeholder can't hold in a name
_LIST_CHARS = ",<>[]"

# The delimiters of a placeholder, plain or percent-encoded (hex in any case)
_LT, _GT = "(?:<|%3[Cc])", "(?:>|%3[Ee])"
_LB, _RB = r"(?:\[|%5[Bb])", r"(?:\]|%5[Dd])"
_LP, _RP = r"(?:\(|%28)", r"(?:\)|%29)"

# Any field name a placeholder can hold
_ANY_NAME = r"[^<>\[\]]+?"


def _placeholder_re(name: str) -> re.Pattern[str]:
    """Return the pattern of a URL action placeholder whose field matches ``name``.

    ``name`` is a regex fragment: the escaped caption for a rename, "any name" for the
    scan. Matches ``<X>``, ``<[X]>``, ``<FUNC(X)>``, ``<FUNC([X])>``, each with its
    delimiters plain or percent-encoded. An optional ``)`` before ``>`` is accepted
    without its ``(``; such a match yields a name that names no field.

    Returns:
        The compiled pattern; groups ``name`` (the field) and ``inner`` (everything
        between ``<`` and ``>``).
    """
    inner = rf"(?P<inner>(?:\w+{_LP})?{_LB}?(?P<name>{name}){_RB}?{_RP}?)"
    return re.compile(_LT + inner + _GT)


_ANY_PLACEHOLDER_RE = _placeholder_re(_ANY_NAME)


def _link_captions(text: str) -> list[str]:
    """Return the field names the placeholders of a URL action link name.

    ``text`` is read as written and percent-decoded. Per placeholder its field name and
    its whole inner text count, each with one outer bracket pair removed, so a caption
    such as ``Sales (EUR)`` is found as a whole and ``ATTR(Region)`` as ``Region``.

    Returns:
        Each name once, in order.
    """
    found = [
        _unbracket(part)
        for form in dict.fromkeys((text, unquote(text)))
        for match in _ANY_PLACEHOLDER_RE.finditer(form)
        for part in (match["name"], match["inner"])
    ]
    return list(dict.fromkeys(found))


@dataclass
class _Renamed:
    """What a rename changed, and what still holds the old name."""

    old: str
    new: str
    copies: int = 0
    actions: list[str] = field(default_factory=list)  # captions of changed actions
    kept: list[str] = field(
        default_factory=list
    )  # actions whose link keeps the old name
    untouched: list[str] = field(default_factory=list)  # "dashboard 'X'", "story 'Y'"


def _action_label(action: etree._Element) -> str:
    """Return the name a reply shows for an action.

    Returns:
        Its caption, or its internal name when it has none.
    """
    return action.get("caption", "") or action.get("name", "")


def _affected_actions(
    root: etree._Element, ds: etree._Element, old: str
) -> list[tuple[etree._Element, bool]]:
    """List the actions that may name a field of ``ds`` by its caption ``old``.

    A workbook action counts when one of its source sheets lists ``ds`` in its view; an
    action whose source names no worksheet or dashboard has all top-level worksheets as
    source sheets, because it stores only captions. It is shared when another datasource
    on those sheets has a field shown with ``old`` (its caption, or its internal name
    without brackets when it has none): the action may mean that field. Parameters don't
    count, as an action names a parameter as ``Parameters.<name>``. The actions inside
    ``ds`` count too and are never shared.

    Returns:
        (action, shared) in document order, workbook actions first.
    """
    ds_name = ds.get("name", "")
    sheet_sources = {
        ws.get("name", ""): {
            d.get("name", "") for d in ws.findall("./table/view/datasources/datasource")
        }
        for ws in root.findall("./worksheets/worksheet")
    }
    shows_old = {
        other.get("name", "")
        for other in root.findall("./datasources/datasource")
        if other is not ds
        and other.get("name") != _PARAMETERS
        and any(f.caption == old for f in _known_fields(other))
    }
    found: list[tuple[etree._Element, bool]] = []
    for action in _workbook_actions(root):
        sources, _ = _action_sheets(root, action)
        sheets = sheet_sources if sources is None else sources
        used = [sheet_sources[s] for s in sheets if s in sheet_sources]
        if any(ds_name in names for names in used):
            shared = any(names & shows_old for names in used)
            found.append((action, shared))
    found += [(a, False) for a in ds.findall("actions/*") if a.tag in _ACTION_TAGS]
    return found


def _captions_re(old: str) -> re.Pattern[str]:
    """Return the pattern of a ``field-captions`` entry naming ``old``.

    Entries are joined by a comma without a space after it, as ``_add_command`` writes
    them and Tableau keeps them; a comma followed by a space belongs to a caption such
    as ``Area, sales``. An entry is the caption, optionally inside ``FUNC(...)``, from
    the start of the list or a separator to the next separator or the end, so a
    caption that holds a comma matches as a whole and a part of such a caption
    (``Area`` or ``sales``) does not match.

    Returns:
        The compiled pattern; group 1 is the text before the caption, group 2 after it.
    """
    start = r"(?:\A|(?<=,)(?!\s))"
    end = r"(?=\Z|,(?!\s))"
    return re.compile(rf"{start}(\s*(?:\w+\()?){re.escape(old)}(\)?\s*){end}")


def _rename_captions(value: str, old: str, new: str, keep: bool) -> str:
    """Return a ``field-captions`` list with ``old`` renamed to ``new``.

    With ``keep`` (another field shown with ``old`` may be meant) the entries stay and a
    copy of each entry with ``new`` is appended.

    Returns:
        The new list; ``value`` unchanged when no entry names ``old``.
    """
    pattern = _captions_re(old)
    if not keep:
        return pattern.sub(lambda m: m[1] + new + m[2], value)
    added = [m[1] + new + m[2] for m in pattern.finditer(value)]
    return value + "".join("," + entry for entry in added)


def _link_re(old: str) -> re.Pattern[str]:
    """Return the pattern of a link placeholder naming ``old``, plain or percent-encoded.

    Returns:
        The compiled ``_placeholder_re`` pattern.
    """
    return _placeholder_re(re.escape(old) + "|" + re.escape(quote(old, safe="")))


def _rename_link(text: str, old: str, new: str) -> str:
    """Return a link with each placeholder naming ``old`` naming ``new``.

    The new name is percent-encoded when the placeholder's ``<`` is: for a name without
    special characters both forms of the old name are the same text, so the delimiters
    decide, not which form matched.

    Returns:
        The new link text.
    """

    def replace(match: re.Match[str]) -> str:
        encoded = match[0][:3].lower() == "%3c"
        name = quote(new, safe="") if encoded else new
        start, end = (
            match.start("name") - match.start(),
            match.end("name") - match.start(),
        )
        return match[0][:start] + name + match[0][end:]

    return _link_re(old).sub(replace, text)


def _untouched(root: etree._Element, old: str) -> list[str]:
    """Name the places that hold ``old`` and that a rename doesn't change.

    Web page objects of dashboards whose URL has a placeholder naming ``old``, and
    stories whose saved story point values hold ``caption=old``.

    Returns:
        ``dashboard '<name>'`` and ``story '<name>'`` entries, in document order, each once.
    """
    link = _link_re(old)
    places: list[str] = []
    for db in root.findall("./dashboards/dashboard"):
        name = db.get("name", "")
        if any(
            link.search(z.get("url", ""))
            for z in db.iterfind(".//zone[@type-v2='web']")
        ):
            places.append(f"dashboard '{name}'")
        if db.get("type") == "storyboard" and any(
            e.get("caption") == old
            for deltas in db.iter("currentDeltas", "capturedDeltas")
            for e in deltas.iter()
        ):
            places.append(f"story '{name}'")
    return list(dict.fromkeys(places))


def _holds_old(action: etree._Element, old: str, shared: bool) -> bool:
    """Tell whether a rename writes the new name into an action.

    Its ``field-captions`` hold ``old``, or, when not shared, its link does; a shared
    action's link stays unchanged.

    Returns:
        True when the new name goes into the action.
    """
    captions = _captions_re(old)
    if any(
        p.get("name") == "field-captions" and captions.search(p.get("value", ""))
        for p in _command_params(action)
    ):
        return True
    link = action.find("link")
    return (
        not shared
        and link is not None
        and _link_re(old).search(link.get("expression", "")) is not None
    )


def _rename_field(
    root: etree._Element, ds: etree._Element, col: etree._Element, new_name: str
) -> _Renamed:
    """Write a new caption on a field, its copies and the actions that name it.

    ``col`` is the field's ``<column>`` in ``ds``. The internal name stays, so formulas,
    shelves and filters keep working. Web page objects and story point values that hold
    the old name are only reported.

    Returns:
        What changed; only ``old`` and ``new`` when the name stays the same.

    Raises:
        ToolFailure: If the name is blank or used by another field, or holds a character
            of ``, < > [ ]`` while an action that changes names the field.
    """
    new = _check_new_field_name(ds, new_name, _ds_label(ds), own=col)
    old = col.get("caption", "") or _unbracket(col.get("name", ""))
    if new == old:
        return _Renamed(old, new)
    affected = _affected_actions(root, ds, old)
    if any(c in new for c in _LIST_CHARS):
        holder = next((a for a, shared in affected if _holds_old(a, old, shared)), None)
        if holder is not None:
            raise ToolFailure(
                f"'{new}' has a character a caption list or a link can't hold "
                f"(, < > [ ]), and action '{_action_label(holder)}' names '{old}'. "
                "Choose a name without these characters."
            )
    copies = _dependency_copies(root, ds.get("name", ""), col.get("name", ""))
    for elem in (col, *copies):
        elem.set("caption", new)
    result = _Renamed(old, new, copies=len(copies))
    link_re = _link_re(old)
    for action, shared in affected:
        label, changed = _action_label(action), False
        for param in _command_params(action):
            value = param.get("value", "")
            if param.get("name") != "field-captions":
                continue
            renamed = _rename_captions(value, old, new, shared)
            if renamed != value:
                param.set("value", renamed)
                changed = True
        link = action.find("link")
        expression = "" if link is None else link.get("expression", "")
        if link is not None and link_re.search(expression):
            if shared:
                result.kept.append(label)
            else:
                link.set("expression", _rename_link(expression, old, new))
                changed = True
        if changed:
            result.actions.append(label)
    result.actions = list(dict.fromkeys(result.actions))
    result.kept = list(dict.fromkeys(result.kept))
    result.untouched = _untouched(root, old)
    return result
