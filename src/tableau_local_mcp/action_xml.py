"""Building and reading workbook actions (filter, highlight, URL) in workbook XML."""

import contextlib
import uuid
from urllib.parse import quote

from lxml import etree

from tableau_local_mcp.xml_helpers import (
    _ACTIONS_ORDER,
    _WORKBOOK_ORDER,
    _find_ws_datasource,
    _insert_in_order,
)

# Tags of the actions a workbook's own <actions> holds
_ACTION_TAGS = ("action", "nav-action", "edit-group-action", "edit-parameter-action")

# Tool input -> <activation type>; the schema names the menu activation "explicit"
_ACTIVATION_TYPES = {
    "on-select": "on-select",
    "on-hover": "on-hover",
    "on-menu": "explicit",
}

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


def _workbook_actions(root: etree._Element) -> list[etree._Element]:
    """List the actions in the workbook's own ``<actions>``, never a datasource's.

    Returns:
        The children of ``./actions`` whose tag is in ``_ACTION_TAGS``, in document order.
    """
    actions = root.find("actions")
    if actions is None:
        return []
    return [child for child in actions if child.tag in _ACTION_TAGS]


def _dashboard_sheets(root: etree._Element, db: etree._Element) -> list[str]:
    """List the worksheets placed on a dashboard.

    Only the dashboard's own ``<zones>`` count, never those of ``devicelayouts``. A
    zone counts when it has a name, no ``type-v2`` (filter cards and containers have
    one) and its name is a worksheet of the workbook.

    Returns:
        The worksheet names in dashboard order, without duplicates.
    """
    zones = db.find("zones")
    if zones is None:
        return []
    worksheets = {ws.get("name") for ws in root.findall("./worksheets/worksheet")}
    names = [
        zone.get("name", "")
        for zone in zones.iter("zone")
        if zone.get("name") and zone.get("type-v2") is None
    ]
    return list(dict.fromkeys(name for name in names if name in worksheets))


def _join_exclude(names: list[str]) -> str:
    """Comma-join worksheet names for a command's ``exclude`` param.

    Tableau splits the param at commas, so a name containing one cannot be written.

    Returns:
        The names joined with ``,``.

    Raises:
        ValueError: If a name contains a comma.
    """
    for name in names:
        if "," in name:
            raise ValueError(
                f"Worksheet '{name}' has a comma in its name, so the action cannot"
                " leave it out. Rename the worksheet or make it a target."
            )
    return ",".join(names)


def _side_datasource(
    root: etree._Element, sheets: list[str]
) -> tuple[etree._Element, str]:
    """Find the one datasource the worksheets of one side of an action use.

    Field mappings name each field once per side, so all sheets of a side must
    use the same datasource (``_find_ws_datasource`` per sheet).

    Returns:
        (datasource_element, ds_internal_name).

    Raises:
        ValueError: If the sheets use different datasources, or the workbook has
            no datasources.
    """
    worksheets = {
        ws.get("name", ""): ws for ws in root.findall("./worksheets/worksheet")
    }
    found: dict[str, etree._Element] = {}
    for name in sheets:
        if name in worksheets:
            ds, ds_name = _find_ws_datasource(root, worksheets[name])
            found.setdefault(ds_name, ds)
    if len(found) > 1:
        raise ValueError(
            f"Worksheets {', '.join(sheets)} use different datasources"
            f" ({', '.join(found)}), so their fields cannot be mapped."
        )
    if not found:
        raise ValueError("No worksheets given to map fields on.")
    ds_name, ds = next(iter(found.items()))
    return ds, ds_name


def _mapping_expression(dashboard: str, pairs: list[tuple[str, str]]) -> str:
    """Build the ``tsl:`` expression of a filter's field mappings.

    ``pairs`` are (source qualified ref, target qualified ref). The dashboard and
    each target ref are percent-encoded; the source ref is written as is.

    Returns:
        ``tsl:<dashboard>?<target>~s0=<<source>~na>``, pairs joined with ``&``.
    """
    mappings = "&".join(
        f"{quote(target, safe='')}~s0=<{source}~na>" for source, target in pairs
    )
    return f"tsl:{quote(dashboard, safe='')}?{mappings}"


def _new_action(root: etree._Element, caption: str, activation: str) -> etree._Element:
    """Create a new ``<action>`` in the workbook's ``<actions>``.

    ``<actions>`` is created in ``_WORKBOOK_ORDER`` when missing, and the action goes
    before any ``nav-action`` and other later children (``_ACTIONS_ORDER``). The
    internal name is ``[ActionN_GUID]`` with N one above the highest in use.
    ``activation`` is the tool input, written through ``_ACTIVATION_TYPES``.

    Returns:
        The new ``<action>`` with its ``<activation>`` child.
    """
    actions = root.find("actions")
    if actions is None:
        actions = _insert_in_order(root, "actions", _WORKBOOK_ORDER)

    guid = uuid.uuid4().hex.upper()
    existing_nums = []
    for a in root.findall(".//action"):
        n = a.get("name", "")
        if n.startswith("[Action"):
            with contextlib.suppress(ValueError, IndexError):
                existing_nums.append(int(n.split("_")[0].replace("[Action", "")))
    next_num = max(existing_nums, default=0) + 1

    action = _insert_in_order(actions, "action", _ACTIONS_ORDER)
    action.set("caption", caption)
    action.set("name", f"[Action{next_num}_{guid}]")
    etree.SubElement(
        action,
        "activation",
        {"auto-clear": "true", "type": _ACTIVATION_TYPES[activation]},
    )
    return action


def _add_source(
    action: etree._Element,
    dashboard: str,
    dashboard_sheets: list[str],
    chosen: list[str],
) -> None:
    """Append the action's one ``<source dashboard type="sheet">``.

    One chosen sheet is named in ``worksheet``; for several, the source is the
    dashboard with one ``<exclude-sheet>`` per dashboard sheet not chosen.
    """
    source = etree.SubElement(action, "source", dashboard=dashboard, type="sheet")
    if len(chosen) == 1:
        source.set("worksheet", chosen[0])
        return
    for name in dashboard_sheets:
        if name not in chosen:
            etree.SubElement(source, "exclude-sheet", name=name)


def _add_link(action: etree._Element, caption: str, expression: str) -> etree._Element:
    """Append ``<link caption expression …/>`` with the attributes Tableau writes.

    A URL action's link holds the URL unchanged, placeholders such as
    ``<Category>`` included; a filter's field mappings use a ``tsl:`` expression.

    Returns:
        The new ``<link>``.
    """
    return etree.SubElement(
        action,
        "link",
        {
            "caption": caption,
            "delimiter": ",",
            "escape": "\\",
            "expression": expression,
            "include-null": "true",
            "multi-select": "true",
            "url-escape": "true",
        },
    )


def _add_command(
    action: etree._Element,
    command: str,
    dashboard: str,
    exclude: str,
    field_captions: list[str] | None = None,
) -> None:
    """Append ``<command command=…>`` with its params.

    The params are ``exclude`` (when not empty), ``field-captions`` (when given) or
    else ``special-fields=all``, then ``target`` = the dashboard.
    """
    elem = etree.SubElement(action, "command", command=command)
    if exclude:
        etree.SubElement(elem, "param", name="exclude", value=exclude)
    if field_captions:
        etree.SubElement(
            elem, "param", name="field-captions", value=",".join(field_captions)
        )
    else:
        etree.SubElement(elem, "param", name="special-fields", value="all")
    etree.SubElement(elem, "param", name="target", value=dashboard)
