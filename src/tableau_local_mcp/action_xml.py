"""Building and reading workbook actions in workbook XML."""

import contextlib
import uuid
from urllib.parse import quote, unquote

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.xml_helpers import _find_ws_datasource
from tableau_local_mcp.xml_order import (
    _ACTIONS_ORDER,
    _WORKBOOK_ORDER,
    _insert_in_order,
    _zone_kind,
)

# Tags of the actions a workbook's own <actions> holds
_ACTION_TAGS = ("action", "nav-action", "edit-group-action", "edit-parameter-action")

# Tool input -> <activation type>; the schema names the menu activation "explicit"
_ACTIVATION_TYPES = {
    "select": "on-select",
    "hover": "on-hover",
    "menu": "explicit",
}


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
    zone counts when it has a name, its kind (``_zone_kind``) is ``worksheet`` and
    its name is a worksheet of the workbook.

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
        if zone.get("name") and _zone_kind(zone) == "worksheet"
    ]
    return list(dict.fromkeys(name for name in names if name in worksheets))


def _command_params(action: etree._Element) -> list[etree._Element]:
    """List the params of an action's command.

    An ``<action>`` holds them in ``command/param``; ``nav-action``,
    ``edit-group-action`` and ``edit-parameter-action`` in ``params/param``.

    Returns:
        The param elements in document order.
    """
    if action.tag == "action":
        return list(action.findall("command/param"))
    return list(action.findall("params/param"))


def _target_params(action: etree._Element) -> list[etree._Element]:
    """List the params of an action that name its target sheet.

    These are the params named ``target``, and the ``sheet`` param of a
    ``nav-action``. The ``target`` param of a ``tsc:tsl-navigate`` command names
    the browser window, not a sheet, so it is left out.

    Returns:
        The target params in document order.
    """
    command = action.find("command")
    if (
        action.tag == "action"
        and command is not None
        and command.get("command") == "tsc:tsl-navigate"
    ):
        return []
    names = ("target", "sheet") if action.tag == "nav-action" else ("target",)
    return [p for p in _command_params(action) if p.get("name") in names]


def _name_refs(action: etree._Element, kind: str) -> list[tuple[etree._Element, str]]:
    """List the places in an action that hold one name of ``kind``.

    ``kind`` is ``"worksheet"`` or ``"dashboard"``. A worksheet is named in
    ``source@worksheet`` and ``exclude-sheet@name``, a dashboard in
    ``source@dashboard``; ``<target>`` names either kind in the attribute of that
    name, and the value of a target param (``_target_params``) can be either.
    The ``exclude`` param and the ``tsl:`` link hold names inside a longer text
    and are not listed.

    Returns:
        (element, attribute) pairs whose attribute is set, in document order.
    """
    refs: list[tuple[etree._Element, str]] = []
    for source in action.findall("source"):
        if kind == "worksheet":
            refs.append((source, "worksheet"))
            refs.extend((elem, "name") for elem in source.findall("exclude-sheet"))
        else:
            refs.append((source, "dashboard"))
    refs.extend((elem, kind) for elem in action.findall("target"))
    refs.extend((param, "value") for param in _target_params(action))
    return [(elem, attr) for elem, attr in refs if elem.get(attr) is not None]


def _link_dashboard(action: etree._Element) -> str | None:
    """Read the dashboard a filter's ``tsl:`` link expression names.

    Returns:
        The decoded name between ``tsl:`` and ``?``, or None when the action has
        no such link.
    """
    link = action.find("link")
    expression = link.get("expression", "") if link is not None else ""
    if not expression.startswith("tsl:") or "?" not in expression:
        return None
    return unquote(expression[len("tsl:") : expression.index("?")])


def _rename_dashboard_refs(root: etree._Element, old: str, new: str) -> int:
    """Rename dashboard ``old`` to ``new`` in every action of the workbook.

    Only the workbook's own actions change (``_workbook_actions``).

    Returns:
        The number of actions in which a reference or the ``tsl:`` link changed.
    """
    count = 0
    for action in _workbook_actions(root):
        changed = False
        for elem, attr in _name_refs(action, "dashboard"):
            if elem.get(attr) == old:
                elem.set(attr, new)
                changed = True
        link = action.find("link")
        if link is not None and _link_dashboard(action) == old:
            expression = link.get("expression", "")
            link.set(
                "expression",
                "tsl:" + quote(new, safe="") + expression[expression.index("?") :],
            )
            changed = True
        if changed:
            count += 1
    return count


def _remove_dashboard_actions(root: etree._Element, name: str) -> int:
    """Remove every workbook action that names dashboard ``name``.

    An empty ``<actions>`` left behind is valid and stays.

    Returns:
        The number of removed actions.
    """
    count = 0
    for action in _workbook_actions(root):
        names = {elem.get(attr) for elem, attr in _name_refs(action, "dashboard")}
        if name in names or _link_dashboard(action) == name:
            parent = action.getparent()
            if parent is not None:
                parent.remove(action)
            count += 1
    return count


def _exclude_param(action: etree._Element) -> etree._Element | None:
    """Find an action's ``exclude`` param among its ``_command_params``.

    Returns:
        The param, or None when the action has none.
    """
    params = _command_params(action)
    return next((p for p in params if p.get("name") == "exclude"), None)


def _exclude_items(action: etree._Element) -> list[str]:
    """List the names in an action's ``exclude`` param.

    Returns:
        The comma-separated names, or [] when the action has no ``exclude`` param.
    """
    param = _exclude_param(action)
    if param is None:
        return []
    return [name for name in param.get("value", "").split(",") if name]


def _check_sheet_rename(root: etree._Element, old: str, new: str) -> None:
    """Refuse a worksheet name that an ``exclude`` param cannot hold.

    Raises:
        ToolFailure: If ``new`` has a comma and an ``exclude`` param holds ``old``.
    """
    if "," in new and any(old in _exclude_items(a) for a in _workbook_actions(root)):
        raise ToolFailure(
            f"Worksheet name '{new}' has a comma, but an action leaves '{old}' out"
            " in a comma-separated list. Choose a name without a comma."
        )


def _rename_sheet_refs(root: etree._Element, old: str, new: str) -> int:
    """Rename worksheet ``old`` to ``new`` in every action of the workbook.

    Covers the places of ``_name_refs`` and the items of the ``exclude`` param. A
    target param can name either kind, so it stays when a dashboard is called ``old``:
    the dashboard is the sheet it means.

    Returns:
        The number of actions in which at least one reference changed.
    """
    dashboards = {db.get("name") for db in root.findall("./dashboards/dashboard")}
    count = 0
    for action in _workbook_actions(root):
        changed = False
        for elem, attr in _name_refs(action, "worksheet"):
            if elem.tag == "param" and old in dashboards:
                continue
            if elem.get(attr) == old:
                elem.set(attr, new)
                changed = True
        param = _exclude_param(action)
        items = _exclude_items(action)
        if param is not None and old in items:
            param.set("value", _join_exclude([new if i == old else i for i in items]))
            changed = True
        if changed:
            count += 1
    return count


def _remove_sheet_refs(
    root: etree._Element,
    name: str,
    before: dict[etree._Element, tuple[list[str] | None, list[str] | None]],
) -> int:
    """Drop removed worksheet ``name`` from the actions, and actions left without sheets.

    ``before`` holds ``_action_sheets`` of each action from before the worksheet
    and its zones were removed. An action is removed when a side that named
    sheets then names none now; a side that was empty or None stays as it is.
    The ``exclude`` param goes when its last item does.

    Returns:
        The number of removed actions.
    """
    count = 0
    for action in _workbook_actions(root):
        for source in action.findall("source"):
            for elem in source.findall("exclude-sheet"):
                if elem.get("name") == name:
                    source.remove(elem)
        param = _exclude_param(action)
        items = _exclude_items(action)
        if param is not None and name in items:
            rest = [i for i in items if i != name]
            if rest:
                param.set("value", _join_exclude(rest))
            elif (parent := param.getparent()) is not None:
                parent.remove(param)
        old_sources, old_targets = before.get(action, (None, None))
        sources, targets = _action_sheets(root, action)
        if (old_sources and sources == []) or (old_targets and targets == []):
            if (actions := action.getparent()) is not None:
                actions.remove(action)
            count += 1
    return count


def _action_sheets(
    root: etree._Element, action: etree._Element
) -> tuple[list[str] | None, list[str] | None]:
    """Find the sheets an action uses as source and as target.

    A dashboard source without ``worksheet`` means all its sheets except those in
    ``<exclude-sheet>``. A target param naming a dashboard means its sheets except
    those in the ``exclude`` param, but a ``nav-action`` navigates to the
    dashboard itself, so there it yields the dashboard's name.

    Returns:
        (sources, targets) as names that exist in the workbook; None for a side
        the action does not express in sheets (a source that names no worksheet
        or dashboard, no target param and no ``<target>``).
    """
    worksheets = {ws.get("name", "") for ws in root.findall("./worksheets/worksheet")}
    dashboards = {
        db.get("name", ""): db for db in root.findall("./dashboards/dashboard")
    }

    def dashboard_targets(name: str) -> list[str]:
        if action.tag == "nav-action":
            return [name]
        excluded = set(_exclude_items(action))
        return [
            s for s in _dashboard_sheets(root, dashboards[name]) if s not in excluded
        ]

    sources: list[str] | None = None
    source = action.find("source")
    if source is not None and source.get("worksheet") is not None:
        sheet = source.get("worksheet", "")
        sources = [sheet] if sheet in worksheets else []
    elif source is not None and source.get("dashboard") is not None:
        db = dashboards.get(source.get("dashboard", ""))
        excluded = {e.get("name") for e in source.findall("exclude-sheet")}
        sources = (
            []
            if db is None
            else [s for s in _dashboard_sheets(root, db) if s not in excluded]
        )

    params = _target_params(action)
    target_elems = action.findall("target")
    if not params and not target_elems:
        return sources, None
    targets: list[str] = []
    for param in params:
        value = param.get("value", "")
        if value in dashboards:
            targets.extend(dashboard_targets(value))
        elif value in worksheets:
            targets.append(value)
    for elem in target_elems:
        target_sheet = elem.get("worksheet")
        board = elem.get("dashboard")
        if target_sheet is not None:
            if target_sheet in worksheets:
                targets.append(target_sheet)
        elif board is not None and board in dashboards:
            targets.extend(dashboard_targets(board))
    return sources, list(dict.fromkeys(targets))


def _join_exclude(names: list[str]) -> str:
    """Comma-join worksheet names for a command's ``exclude`` param.

    Tableau splits the param at commas, so a name containing one cannot be written.

    Returns:
        The names joined with ``,``.

    Raises:
        ToolFailure: If a name contains a comma.
    """
    for name in names:
        if "," in name:
            raise ToolFailure(
                f"Worksheet '{name}' has a comma in its name, so the action cannot"
                " leave it out. Make it a target; rename it only if the user asks."
            )
    return ",".join(names)


def _side_datasource(
    root: etree._Element, sheets: list[str]
) -> tuple[etree._Element, str]:
    """Find the one datasource the worksheets of one side of an action use.

    Field mappings and highlight fields name each field once per side, so all
    sheets of a side must use the same datasource (``_find_ws_datasource`` per sheet).

    Returns:
        (datasource_element, ds_internal_name).

    Raises:
        ToolFailure: If the sheets use different datasources, or the workbook has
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
        raise ToolFailure(
            f"Worksheets {', '.join(sheets)} use different datasources"
            f" ({', '.join(found)}); an action's fields must come from one."
        )
    if not found:
        raise ToolFailure("No worksheets given to map fields on.")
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


def _new_action(
    root: etree._Element, caption: str, activation: str, tag: str = "action"
) -> etree._Element:
    """Create a new action of kind ``tag`` in the workbook's ``<actions>``.

    ``<actions>`` is created in ``_WORKBOOK_ORDER`` when missing, and the action goes
    to its tag's place (``_ACTIONS_ORDER``). The internal name is ``[ActionN_GUID]``
    with N one above the highest in use by an action of any tag. ``activation`` is
    the tool input, written through ``_ACTIVATION_TYPES``. An ``<action>``'s
    ``<activation>`` has ``auto-clear``; the other tags have none, and no
    ``<activation>`` at all for ``menu``, as Tableau writes them.

    Returns:
        The new element with its ``<activation>`` child, if it has one.
    """
    actions = root.find("actions")
    if actions is None:
        actions = _insert_in_order(root, "actions", _WORKBOOK_ORDER)

    guid = uuid.uuid4().hex.upper()
    existing_nums = []
    for a in root.iter(*_ACTION_TAGS):
        n = a.get("name", "")
        if n.startswith("[Action"):
            with contextlib.suppress(ValueError, IndexError):
                existing_nums.append(int(n.split("_")[0].replace("[Action", "")))
    next_num = max(existing_nums, default=0) + 1

    action = _insert_in_order(actions, tag, _ACTIONS_ORDER)
    action.set("caption", caption)
    action.set("name", f"[Action{next_num}_{guid}]")
    kind = _ACTIVATION_TYPES[activation]
    if tag == "action":
        etree.SubElement(action, "activation", {"auto-clear": "true", "type": kind})
    elif activation != "menu":
        etree.SubElement(action, "activation", type=kind)
    return action


def _add_params(action: etree._Element, params: list[tuple[str, str]]) -> None:
    """Append ``<params>`` with one ``<param name value>`` per pair, in order."""
    elem = etree.SubElement(action, "params")
    for name, value in params:
        etree.SubElement(elem, "param", name=name, value=value)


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
