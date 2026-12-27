"""MCP tools for workbook actions."""

from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.action_describe import _describe_action
from tableau_local_mcp.action_xml import (
    _add_command,
    _add_link,
    _add_source,
    _dashboard_sheets,
    _join_exclude,
    _mapping_expression,
    _new_action,
    _side_datasource,
    _workbook_actions,
)
from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.field_refs import _resolve_sheet_field
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.reply_stop import _fit, _quoted
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)


class AddActionInput(BaseModel):
    """Input for adding a dashboard action."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    dashboard_name: str = Field(
        ..., description="Dashboard to add the action to", min_length=1
    )
    action_name: str = Field(
        ..., description="Display name for the action", min_length=1, max_length=200
    )
    action_type: str = Field(
        ...,
        description="Type of action: 'filter', 'highlight', or 'url'",
    )
    source_worksheets: list[str] = Field(
        ...,
        description="List of source worksheet names that trigger the action",
        min_length=1,
    )
    target_worksheets: list[str] | None = Field(
        default=None,
        description="List of target worksheet names affected by the action (required for filter/highlight)",
    )
    activation: str = Field(
        default="on-select",
        description="When the action triggers: 'on-select', 'on-hover', or 'on-menu'",
    )
    url: str | None = Field(
        default=None,
        description="URL template for URL actions (e.g., 'https://example.com/<Category>')",
    )
    field_mappings: dict[Any, Any] | None = Field(
        default=None,
        description="Field mappings for filter actions: {'source_field': 'target_field'}. Omit for 'All Fields'.",
    )
    highlight_fields: list[str] | None = Field(
        default=None,
        description="Highlight only: the fields that light up, e.g. ['Region'] or ['mn:Order Date:ok'] for a month. Omit for all shared fields.",
    )

    @field_validator("action_type")
    @classmethod
    def validate_action_type(cls, v: str) -> str:
        """Check that the action type is one of the allowed values.

        Returns:
            The unchanged action type.

        Raises:
            ValueError: If it is not.
        """
        allowed = {"filter", "highlight", "url"}
        if v not in allowed:
            raise ValueError(
                f"action_type must be one of: {', '.join(sorted(allowed))}"
            )
        return v

    @field_validator("activation")
    @classmethod
    def validate_activation(cls, v: str) -> str:
        """Check that the activation mode is one of the allowed values.

        Returns:
            The unchanged activation mode.

        Raises:
            ValueError: If it is not.
        """
        allowed = {"on-select", "on-hover", "on-menu"}
        if v not in allowed:
            raise ValueError(f"activation must be one of: {', '.join(sorted(allowed))}")
        return v


def _check_unused_inputs(params: AddActionInput) -> None:
    """Reject inputs the action type does not use, and require the ones it needs.

    An empty list or mapping counts as not given.

    Raises:
        ToolFailure: If the inputs do not fit the action type; the message says why.
    """
    kind = params.action_type
    if params.highlight_fields and kind != "highlight":
        name = "URL" if kind == "url" else kind
        raise ToolFailure(f"highlight_fields is not used by {name} actions; omit it.")
    if kind == "url":
        if params.target_worksheets:
            raise ToolFailure("target_worksheets is not used by URL actions; omit it.")
        if params.field_mappings:
            raise ToolFailure("field_mappings is not used by URL actions; omit it.")
        if not params.url:
            raise ToolFailure("'url' is required for URL actions.")
        return
    if params.url:
        raise ToolFailure(f"url is not used by {kind} actions; omit it.")
    if kind == "highlight" and params.field_mappings:
        raise ToolFailure("field_mappings is not used by highlight actions; omit it.")
    if not params.target_worksheets:
        raise ToolFailure(f"target_worksheets is required for {kind} actions.")


def _resolve_sheets(
    root: etree._Element,
    role: str,
    names: list[str],
    dashboard: str,
    dashboard_sheets: list[str],
) -> list[str]:
    """Map worksheet names case-insensitively to the workbook's, without duplicates.

    ``role`` ("Source" or "Target") names the input in failure messages.

    Returns:
        The worksheet names as the workbook spells them, in input order.

    Raises:
        ToolFailure: If a name is no worksheet or not on the dashboard; the message
            says why.
    """
    existing = {
        ws.get("name", "").lower(): ws.get("name", "")
        for ws in root.findall("./worksheets/worksheet")
    }
    actual: list[str] = []
    for name in names:
        found = existing.get(name.lower())
        if found is None:
            available = ", ".join(existing.values()) or "(none)"
            raise ToolFailure(
                f"{role} worksheet '{name}' not found. Available: {available}"
            )
        if found not in dashboard_sheets:
            raise ToolFailure(
                f"{role} worksheet '{found}' is not on dashboard '{dashboard}'."
            )
        actual.append(found)
    return list(dict.fromkeys(actual))


def _mapping_pairs(
    root: etree._Element,
    field_mappings: dict[Any, Any],
    sources: list[str],
    targets: list[str],
) -> tuple[list[tuple[str, str]], list[str]]:
    """Resolve field mappings to (source, target) qualified refs.

    Source fields are looked up in the datasource of the source sheets, target
    fields in that of the target sheets. A field may name its datasource, as in
    ``[federated.a].[none:Region:nk]``; it must be the one of its side.

    Returns:
        (the pairs, the source fields' captions — their name when they have none),
        both in input order.

    Raises:
        ToolFailure: If a key or value is no string, a field is unknown or a set,
            names an unknown or the other datasource, or has an unknown prefix; the
            message says why. `_side_datasource` raises it for sheets of one side on
            different datasources.
    """
    for key, value in field_mappings.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise ToolFailure(
                f"field_mappings must map field names to field names;"
                f" got {key!r}: {value!r}."
            )
    src_ds, src_name = _side_datasource(root, sources)
    tgt_ds, tgt_name = _side_datasource(root, targets)
    pairs: list[tuple[str, str]] = []
    captions: list[str] = []
    for source_field, target_field in field_mappings.items():
        source = _resolve_sheet_field(root, source_field, src_ds, ds_param=False)
        if source is None:
            raise ToolFailure(
                f"Field '{source_field}' not found in datasource '{src_name}'."
            )
        target = _resolve_sheet_field(root, target_field, tgt_ds, ds_param=False)
        if target is None:
            raise ToolFailure(
                f"Field '{target_field}' not found in datasource '{tgt_name}'."
            )
        for info in (source, target):
            if info["column_elem"].tag == "group":
                label = info["column_elem"].get("caption") or info["internal_name"]
                raise ToolFailure(
                    f"'{label}' is a set; an action maps fields. "
                    "Map the field the set is built on."
                )
        pairs.append((source["qualified_ref"], target["qualified_ref"]))
        captions.append(source["column_elem"].get("caption") or source["internal_name"])
    return pairs, captions


# Date part derivations a highlight can name; Tableau writes them as MONTH(Order Date)
_DATE_PARTS = ("Year", "Quarter", "Month", "Week", "Day")


def _highlight_captions(
    root: etree._Element, fields: list[str], sources: list[str], targets: list[str]
) -> tuple[list[str], list[str]]:
    """Resolve the fields of a highlight to the captions Tableau writes; return (captions, notes).

    Fields are looked up in the datasource of the source sheets. A field's caption, or
    its name without one, is written; a date only as a date part, e.g. ``MONTH(Order
    Date)`` for ``mn:Order Date:ok``. Tableau splits ``field-captions`` at commas, so a
    caption with one cannot be written. A note names each field that no source or
    target sheet has in its view, by caption, in whatever datasource the sheet uses.

    Returns:
        The captions without duplicates, in input order, and the notes.

    Raises:
        ToolFailure: If a field is unknown, a set, a measure, a date that is no date
            part, or its caption has a comma; `_side_datasource` raises it for source
            sheets on different datasources.
    """
    ds, ds_name = _side_datasource(root, sources)
    worksheets = {
        ws.get("name", ""): ws for ws in root.findall("./worksheets/worksheet")
    }
    # A highlight matches fields by caption, so sheets on other datasources count too
    used = {
        col.get("caption") or str(col.get("name", ""))[1:-1]
        for name in sources + targets
        if name in worksheets
        for col in worksheets[name].findall("table/view/datasource-dependencies/column")
    }
    captions: list[str] = []
    notes: list[str] = []
    for field in fields:
        info = _resolve_sheet_field(root, field, ds, ds_param=False)
        if info is None:
            raise ToolFailure(f"Field '{field}' not found in datasource '{ds_name}'.")
        col = info["column_elem"]
        label = col.get("caption") or info["internal_name"]
        if col.tag == "group":
            raise ToolFailure(
                f"'{label}' is a set; a highlight uses fields. "
                "Use the field the set is built on."
            )
        if col.get("role") == "measure":
            raise ToolFailure(f"'{label}' is a measure; a highlight uses dimensions.")
        if "," in label:
            raise ToolFailure(
                f"'{label}' has a comma in its caption, so a highlight cannot name it."
                " Rename the field."
            )
        caption = label
        if col.get("datatype") in ("date", "datetime"):
            if info["derivation"] not in _DATE_PARTS:
                raise ToolFailure(
                    f"'{field}' is a date; give a date part such as mn:{label}:ok."
                )
            caption = f"{info['derivation'].upper()}({label})"
        if caption in captions:
            continue
        captions.append(caption)
        if label not in used:
            notes.append(
                f"No source or target sheet uses '{label}', so the highlight has"
                " no effect there yet."
            )
    return captions, list(dict.fromkeys(notes))


@mcp.tool(
    name="tableau_add_action",
    annotations=tool_labels(
        read_only=False,
        destructive=False,
        idempotent=True,
        title="Add a Dashboard Action",
    ),
)
async def tableau_add_action(params: AddActionInput) -> str:
    """Add a filter, highlight, or URL action to a dashboard.

    A URL is written unchanged, placeholders such as ``<Category>`` included.
    Field mappings go into one ``<link>`` before ``<command>``: source fields are
    looked up in the source sheets' datasource, target fields in the target
    sheets' one; the sheets of one side must share a datasource. highlight_fields
    writes the fields' captions; date parts as MONTH(Order Date).

    Every source and target must be a worksheet on the dashboard. All inputs
    are checked before the workbook changes.

    Args:
        params: Contains filepath, dashboard_name, action_name, action_type,
            source/target worksheets, activation mode, and optional field
            mappings or URL template.

    Returns:
        str: One line naming the action; tableau_remove_action takes that name.

    Raises:
        ToolFailure: If an input is unknown, unused or missing, or the name is
            used; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    _check_unused_inputs(params)

    dashboards = root.findall("./dashboards/dashboard")
    target_db = next(
        (
            db
            for db in dashboards
            if db.get("name", "").lower() == params.dashboard_name.lower()
        ),
        None,
    )
    if target_db is None:
        available = ", ".join(db.get("name", "?") for db in dashboards)
        raise ToolFailure(
            f"Dashboard '{params.dashboard_name}' not found."
            f" Available: {available or '(none)'}"
        )
    db_name_actual = target_db.get("name", "")
    dashboard_sheets = _dashboard_sheets(root, target_db)

    source_ws_actual = _resolve_sheets(
        root, "Source", params.source_worksheets, db_name_actual, dashboard_sheets
    )
    target_ws_actual = _resolve_sheets(
        root,
        "Target",
        params.target_worksheets or [],
        db_name_actual,
        dashboard_sheets,
    )

    if any(
        a.get("caption", "").lower() == params.action_name.lower()
        for a in _workbook_actions(root)
    ):
        raise ToolFailure(f"An action named '{params.action_name}' already exists.")

    pairs: list[tuple[str, str]] = []
    captions: list[str] = []
    if params.field_mappings:
        pairs, captions = _mapping_pairs(
            root, params.field_mappings, source_ws_actual, target_ws_actual
        )
    notes: list[str] = []
    if params.highlight_fields:
        captions, notes = _highlight_captions(
            root, params.highlight_fields, source_ws_actual, target_ws_actual
        )

    if params.action_type == "url":
        action = _new_action(root, params.action_name, params.activation)
        _add_source(action, db_name_actual, dashboard_sheets, source_ws_actual)
        _add_link(action, params.action_name, params.url or "")
    else:
        exclude = _join_exclude(sorted(set(dashboard_sheets) - set(target_ws_actual)))
        action = _new_action(root, params.action_name, params.activation)
        _add_source(action, db_name_actual, dashboard_sheets, source_ws_actual)
        if pairs:
            _add_link(
                action,
                params.action_name,
                _mapping_expression(db_name_actual, pairs),
            )
        _add_command(
            action,
            "tsc:tsl-filter" if params.action_type == "filter" else "tsc:brush",
            db_name_actual,
            exclude,
            captions or None,
        )
    _store_workbook(params.filepath, tree)
    return _reply(
        f"Added action '{action.get('caption', params.action_name)}'.", *notes
    )


class RemoveActionInput(BaseModel):
    """Input for removing an action."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    action_name: str = Field(
        ..., description="Name (caption) of the action to remove", min_length=1
    )


@mcp.tool(
    name="tableau_remove_action",
    annotations=ToolAnnotations(
        title="Remove a Dashboard Action",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_remove_action(params: RemoveActionInput) -> str:
    """Remove one of the workbook's actions by its name, ignoring case.

    Covers filter, highlight, URL, go-to-sheet, change-parameter and change-set-values
    actions. When several share the name, the first one is removed. Actions of a
    datasource are not touched.

    Args:
        params: Contains filepath and action_name.

    Returns:
        str: One line naming the removed action as the workbook spells it.

    Raises:
        ToolFailure: If no action has the name; the message lists the names.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    actions = _workbook_actions(root)
    for action in actions:
        caption = action.get("caption", action.get("name", ""))
        if caption.lower() == params.action_name.lower():
            if (parent := action.getparent()) is not None:
                parent.remove(action)
            _store_workbook(params.filepath, tree)
            return _reply(f"Removed action '{caption}'.")

    available = [a.get("caption", a.get("name", "?")) for a in actions]
    raise ToolFailure(
        f"Action '{params.action_name}' not found."
        f" Available: {', '.join(available) if available else '(none)'}"
    )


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


class ListActionsInput(BaseModel):
    """Input for listing all workbook actions."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath


@mcp.tool(
    name="tableau_list_actions",
    annotations=ToolAnnotations(
        title="List All Dashboard Actions",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
    description=(
        "List the workbook's actions, one line each: name (as tableau_remove_action"
        " takes it), type, activation, sources → targets, what it sets, field"
        " mappings or a highlight's fields, URL and clearing."
    ),
)
async def tableau_list_actions(params: ListActionsInput) -> str:
    """List the workbook's actions, one line each.

    Lists the filter, highlight, URL, go-to-sheet, change-parameter and
    change-set-values actions of the workbook, not those of a datasource. Each
    line reads ``<name>: <type>, <activation>; <sources> → <targets>`` followed
    by what the action sets (``Parameter Rate``, ``Set Top``, any other param as
    ``<name> <value>``), ``fields <source> → <target>`` (a highlight's fields
    as ``fields <a>, <b>``), ``url <url>`` and
    ``clearing <text>``, each part left out when empty. The name is the one
    ``tableau_remove_action`` takes; an action without one reads ``Action <i>``.

    Args:
        params: Contains filepath to the workbook.

    Returns:
        str: A count line, then one line per action, ending in ``N of M shown``
        when the stopping point is reached.
    """
    root = _parse_workbook(params.filepath).getroot()

    all_actions = _workbook_actions(root)
    if not all_actions:
        return "No actions found in this workbook."

    lines: list[str] = []
    for i, action in enumerate(all_actions, 1):
        desc = _describe_action(root, action)
        parts = _action_line(desc, action.get("clearing", ""))
        lines.append(f"{desc['name'] or f'Action {i}'}: {parts}")
    return _fit(lines, head=f"{len(all_actions)} actions")
