"""What a workbook action does, for the listing tools."""

from typing import Any
from urllib.parse import unquote

from lxml import etree

from tableau_local_mcp.action_xml import _action_sheets

_COMMAND_TYPES = {
    "tsc:tsl-filter": "filter",
    "tsc:brush": "highlight",
    "tsc:tsl-navigate": "url",
}


def _action_info(action: etree._Element) -> tuple[str, str]:
    """Return (type, url) of an action.

    Tableau names the action type only in the command (``tsc:tsl-filter`` etc.),
    so the command name must not be shown as type or URL. A URL action has no
    command but a ``<link>`` whose expression is the URL; a ``<link>`` whose
    expression starts with ``tsl:`` holds a filter's field mappings. Workbooks
    written earlier hold the URL in the ``url`` param of a ``tsc:tsl-navigate``
    command, which is still read.

    Returns:
        The action type ("" if unknown) and the URL ("" if the action has none).
    """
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
    with ``&`` after the ``?`` (see ``_mapping_expression``).

    Returns:
        (source ref, target ref) pairs, or [] when the action has no such link.
    """
    link = action.find("link")
    expression = link.get("expression", "") if link is not None else ""
    if not expression.startswith("tsl:") or "?" not in expression:
        return []
    pairs: list[tuple[str, str]] = []
    for part in expression.split("?", 1)[1].split("&"):
        target, _, rest = part.partition("~s0=")
        pairs.append((rest.removeprefix("<").removesuffix("~na>"), unquote(target)))
    return pairs


def _describe_action(root: etree._Element, action: etree._Element) -> dict[str, Any]:
    """Collect what an action does, for the listing tools to format.

    The menu activation reads as ``menu`` whether written ``explicit`` (the
    schema's name) or ``on-menu``.

    Returns:
        ``{"name", "type", "activation", "sources", "targets", "url",
        "mappings"}``; sources and targets are [] when the action names none.
    """
    action_type, url = _action_info(action)
    activation_elem = action.find("activation")
    activation = (
        activation_elem.get("type", "")
        if activation_elem is not None
        else action.get("activation", "")
    )
    if activation in ("explicit", "on-menu"):
        activation = "menu"
    sources, targets = _action_sheets(root, action)
    return {
        "name": action.get("caption", action.get("name", "")),
        "type": action_type,
        "activation": activation,
        "sources": sources or [],
        "targets": targets or [],
        "url": url,
        "mappings": _link_mappings(action),
    }
