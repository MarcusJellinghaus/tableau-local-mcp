"""What a workbook action does, for the listing tools."""

import re
from typing import Any
from urllib.parse import unquote

from lxml import etree

from tableau_local_mcp.action_xml import (
    _action_sheets,
    _command_params,
    _target_params,
)
from tableau_local_mcp.reply_stop import _quoted

_COMMAND_TYPES = {
    "tsc:tsl-filter": "filter",
    "tsc:brush": "highlight",
    "tsc:tsl-navigate": "url",
}

# Action tags other than <action>, whose tag alone gives the type
_TAG_TYPES = {
    "nav-action": "go-to-sheet",
    "edit-parameter-action": "parameter",
    "edit-group-action": "set",
}

# Param name -> label; parameter and set are shown by caption (see _ref_caption)
_PARAM_LABELS = {
    "target-parameter": "Parameter",
    "target-group": "Set",
    "source-field": "Field",
}

# agg-type values that the tools name differently
_AGG_WORDS = {"attr": "none", "average": "avg", "count-d": "countd"}


def _action_info(action: etree._Element) -> tuple[str, str]:
    """Return (type, url) of an action.

    A ``nav-action``, ``edit-parameter-action`` or ``edit-group-action`` has its
    type in the tag (``_TAG_TYPES``) and no URL. For an ``<action>``, Tableau
    names the type only in the command (``tsc:tsl-filter`` etc.), so the command
    name must not be shown as type or URL. A URL action has no command but a
    ``<link>`` whose expression is the URL; a ``<link>`` whose expression starts
    with ``tsl:`` holds a filter's field mappings. Workbooks written earlier hold
    the URL in the ``url`` param of a ``tsc:tsl-navigate`` command, which is
    still read.

    Returns:
        The action type ("" if unknown) and the URL ("" if the action has none).
    """
    if action.tag in _TAG_TYPES:
        return _TAG_TYPES[action.tag], ""
    command = action.find("command")
    link = action.find("link")
    name = command.get("command", "") if command is not None else ""
    expression = link.get("expression", "") if link is not None else ""
    is_mapping = expression.startswith("tsl:")
    link_type = ""
    if link is not None:
        link_type = "filter" if is_mapping else "url"
    action_type = (
        _COMMAND_TYPES.get(name)
        or link_type
        or action.get("type-v2", action.get("type", ""))
    )
    if link is not None and not is_mapping:
        return action_type, expression
    url = ""
    if command is not None:
        for param in command.findall("param"):
            if param.get("name") == "url":
                url = param.get("value", "")
                break
    return action_type, url


def _link_mappings(action: etree._Element) -> list[tuple[str, str]]:
    """Read the field mappings of a filter's ``tsl:`` link expression.

    Each mapping is ``<target ref %-encoded>~s0=<<source ref>~na>``, joined
    with ``&`` after the ``?`` (see ``_mapping_expression``). An ``&`` separates
    two mappings only between the ``>`` that ends one and the next
    ``<target>~s0=<``, because the source is written raw and may itself contain
    ``&``; the source is therefore not percent-decoded either.

    Returns:
        (source ref, target ref) pairs, or [] when the action has no such link.
    """
    link = action.find("link")
    expression = link.get("expression", "") if link is not None else ""
    if not expression.startswith("tsl:") or "?" not in expression:
        return []
    pairs: list[tuple[str, str]] = []
    for part in re.split(r"(?<=>)&(?=[^<>]*~s0=<)", expression.split("?", 1)[1]):
        target, _, rest = part.partition("~s0=")
        pairs.append((rest.removeprefix("<").removesuffix("~na>"), unquote(target)))
    return pairs


def _ref_caption(root: etree._Element, ref: str) -> str:
    """Look up the caption of a ``[datasource].[name]`` reference.

    The datasource is found by ``name`` among ``./datasources/datasource``, then
    its first child with that ``name`` (a parameter's ``<column>``, a set's
    ``<group>``).

    Returns:
        The child's caption, or ``ref`` as written when the datasource, the child
        or its caption is missing.
    """
    ds_part, sep, rest = ref.partition("].[")
    if sep:
        ds_name = ds_part[1:]
        ds = next(
            (
                d
                for d in root.findall("./datasources/datasource")
                if d.get("name") == ds_name
            ),
            None,
        )
        if ds is not None:
            child = next(
                (c for c in ds.findall("*") if c.get("name") == "[" + rest), None
            )
            caption = child.get("caption") if child is not None else None
            if caption:
                return caption
    return ref


def _action_details(
    root: etree._Element, action: etree._Element
) -> list[tuple[str, str]]:
    """List what a go-to-sheet, parameter or set action sets, as (label, value).

    Each param except ``target`` and a ``nav-action``'s ``sheet``, which are shown
    as targets, gives one pair: ``target-parameter`` and ``target-group`` are shown
    by caption (``_ref_caption``) as "Parameter" and "Set", ``source-field`` as
    written as "Field", and any other param by its name and value. ``sheet``,
    ``source-field`` and ``target-parameter`` are verified against a workbook made
    in Tableau; the other names are not, which is why an unknown param is shown
    rather than dropped. A parameter action's ``agg-type`` follows as
    "Aggregation", in the words the tools take.

    Returns:
        The pairs in param order, then the aggregation; [] for an ``<action>``.
    """
    if action.tag == "action":
        return []
    details: list[tuple[str, str]] = []
    for param in _command_params(action):
        name = param.get("name", "")
        if name == "target" or (name == "sheet" and action.tag == "nav-action"):
            continue
        value = param.get("value", "")
        if name in ("target-parameter", "target-group"):
            value = _ref_caption(root, value)
        details.append((_PARAM_LABELS.get(name, name), value))
    agg = action.find("agg-type")
    if agg is not None:
        agg_type = agg.get("type", "")
        details.append(("Aggregation", _AGG_WORDS.get(agg_type, agg_type)))
    return details


def _describe_action(root: etree._Element, action: etree._Element) -> dict[str, Any]:
    """Collect what an action does, for the listing tools to format.

    The menu activation reads as ``menu`` whether written ``explicit`` (the
    schema's name) or ``on-menu``; Tableau writes no ``<activation>`` for it on
    the other action tags, so such an element with neither ``<activation>`` nor an
    ``activation`` attribute reads ``menu`` too. When a ``nav-action``, ``edit-group-action``
    or ``edit-parameter-action`` has target params but none names a sheet or
    dashboard, the targets are their values as written.

    Returns:
        ``{"name", "type", "activation", "sources", "targets", "url",
        "mappings", "details", "captions"}``; sources and targets are [] when the
        action names none, details is ``_action_details``, captions the items of
        an ``<action>``'s ``field-captions`` param ([] without one).
    """
    action_type, url = _action_info(action)
    activation_elem = action.find("activation")
    activation = (
        activation_elem.get("type", "")
        if activation_elem is not None
        else action.get("activation", "" if action.tag == "action" else "menu")
    )
    if activation in ("explicit", "on-menu"):
        activation = "menu"
    sources, targets = _action_sheets(root, action)
    if action.tag != "action" and not targets:
        targets = [p.get("value", "") for p in _target_params(action)]
    param = (
        action.find("command/param[@name='field-captions']")
        if action.tag == "action"
        else None
    )
    caption_text = "" if param is None else param.get("value", "")
    return {
        "name": action.get("caption", action.get("name", "")),
        "type": action_type,
        "activation": activation,
        "sources": sources or [],
        "targets": targets or [],
        "url": url,
        "mappings": _link_mappings(action),
        "details": _action_details(root, action),
        "captions": [i.strip() for i in caption_text.split(",") if i.strip()],
    }


_TYPE_NAMES = {
    "filter": "Filter",
    "highlight": "Highlight",
    "url": "URL",
    "go-to-sheet": "Go to Sheet",
    "parameter": "Change Parameter",
    "set": "Change Set Values",
}
_ACTIVATION_NAMES = {
    "on-select": "On Select",
    "on-hover": "On Hover",
    "menu": "On Menu",
}
_CLEARING_NAMES = {
    "SA_CLEAR_ON_NEW": "Clear on new selection",
    "SA_KEEP": "Keep selection",
    "SA_CLEAR": "Clear all",
}


def _action_line(desc: dict[str, Any], clearing: str) -> str:
    """Write what an action does, as the part of its line after the name.

    Sheet and field names go through ``_quoted``, so a name holding a comma
    stays apart from the list it is in.

    Args:
        desc: The action as ``_describe_action`` reads it.
        clearing: The action's ``clearing`` attribute, "" when it has none.

    Returns:
        The parts joined with ``; ``, empty ones left out.
    """
    action_type = desc["type"]
    kind = _TYPE_NAMES.get(action_type.lower(), action_type) or "unknown"
    activation = desc["activation"]
    head = [kind, _ACTIVATION_NAMES.get(activation, activation)]
    sheets = ", ".join(_quoted(name) for name in desc["sources"])
    if desc["targets"]:
        targets = ", ".join(_quoted(name) for name in desc["targets"])
        sheets = f"{sheets} → {targets}".strip()
    parts = [", ".join(part for part in head if part), sheets]
    parts += [f"{label} {value}" for label, value in desc["details"]]
    if desc["mappings"]:
        pairs = (f"{_quoted(src)} → {_quoted(dst)}" for src, dst in desc["mappings"])
        parts.append(f"fields {', '.join(pairs)}")
    elif desc["captions"]:
        parts.append(f"fields {', '.join(_quoted(c) for c in desc['captions'])}")
    if desc["url"]:
        parts.append(f"url {desc['url']}")
    if clearing:
        parts.append(f"clearing {_CLEARING_NAMES.get(clearing, clearing)}")
    return "; ".join(part for part in parts if part)
