"""MCP tools for workbook actions."""

from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field, field_validator

from tableau_local_mcp.action_describe import _action_line, _describe_action
from tableau_local_mcp.action_fields import _highlight_captions, _mapping_pairs
from tableau_local_mcp.action_xml import (
    _add_command,
    _add_link,
    _add_params,
    _add_source,
    _dashboard_sheets,
    _join_exclude,
    _mapping_expression,
    _new_action,
    _workbook_actions,
)
from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.parameter_action import (
    _parameter_source,
    _write_parameter_action,
)
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.reply_stop import _fit
from tableau_local_mcp.sheet_lookup import _dashboard_named, _named
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.xml_order import _add_manifest_entry


class AddActionInput(ToolInput):
    """Input for adding a dashboard action."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    dashboard_name: str = Field(
        ..., description="Dashboard to add the action to", min_length=1
    )
    action_name: str = Field(
        ..., description="Display name for the action", min_length=1, max_length=200
    )
    action_type: str = Field(
        ...,
        description="Type of action: 'filter', 'highlight', 'url', 'go-to-sheet', or 'change-parameter'",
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
    target_sheet_name: str | None = Field(
        default=None,
        description="go-to-sheet: worksheet, dashboard or story to open",
    )
    parameter_name: str | None = Field(
        default=None, description="change-parameter: parameter to set"
    )
    field_name: str | None = Field(
        default=None,
        description="change-parameter: field whose value it takes",
    )
    aggregation: str | None = Field(
        default=None,
        description="change-parameter: sum, avg, min, max, count, countd, median, none. Default: as on the sheet.",
    )
    activation: str = Field(
        default="select",
        description="When the action triggers: 'select', 'hover', or 'menu'",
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
        allowed = {"filter", "highlight", "url", "go-to-sheet", "change-parameter"}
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
        allowed = {"select", "hover", "menu"}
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
    if kind == "change-parameter":
        for field in (
            "target_worksheets",
            "target_sheet_name",
            "field_mappings",
            "url",
        ):
            if getattr(params, field):
                raise ToolFailure(
                    f"{field} is not used by change-parameter actions; omit it."
                )
        for field in ("parameter_name", "field_name"):
            if not getattr(params, field):
                raise ToolFailure(f"{field} is required for change-parameter actions.")
        return
    for field in ("parameter_name", "field_name", "aggregation"):
        if getattr(params, field):
            name = "URL" if kind == "url" else kind
            raise ToolFailure(f"{field} is not used by {name} actions; omit it.")
    if kind == "go-to-sheet":
        for field in ("target_worksheets", "field_mappings", "url"):
            if getattr(params, field):
                raise ToolFailure(
                    f"{field} is not used by go-to-sheet actions; omit it."
                )
        if not params.target_sheet_name:
            raise ToolFailure("target_sheet_name is required for go-to-sheet actions.")
        return
    if params.target_sheet_name:
        name = "URL" if kind == "url" else kind
        raise ToolFailure(f"target_sheet_name is not used by {name} actions; omit it.")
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
    worksheets = root.findall("./worksheets/worksheet")
    actual: list[str] = []
    for name in names:
        sheet = _named(worksheets, name)
        if sheet is None:
            available = ", ".join(w.get("name", "") for w in worksheets) or "(none)"
            raise ToolFailure(
                f"{role} worksheet '{name}' not found. Available: {available}"
            )
        found = sheet.get("name", "")
        if found not in dashboard_sheets:
            raise ToolFailure(
                f"{role} worksheet '{found}' is not on dashboard '{dashboard}'."
                " Add it with add_dashboard_item."
            )
        actual.append(found)
    return list(dict.fromkeys(actual))


def _target_sheet(root: etree._Element, name: str, dashboard: etree._Element) -> str:
    """Find the sheet a go-to-sheet action on ``dashboard`` opens.

    Worksheets, dashboards and stories count; a dashboard wins a name clash with a
    worksheet.

    Returns:
        The name as the workbook spells it.

    Raises:
        ToolFailure: If no sheet has the name, or it is ``dashboard`` itself; the
            message says why.
    """
    # Stories are among the dashboards
    sheets = root.findall("./dashboards/dashboard")
    sheets += root.findall("./worksheets/worksheet")
    found = _named(sheets, name)
    if found is None:
        available = ", ".join(s.get("name", "") for s in sheets if s is not dashboard)
        raise ToolFailure(
            f"Target sheet '{name}' not found. Available: {available or '(none)'}"
        )
    if found is dashboard:
        raise ToolFailure(
            f"Target sheet '{found.get('name')}' is the dashboard the action is on."
            " Choose another worksheet, dashboard or story."
        )
    return found.get("name", "")


@mcp.tool(
    annotations=tool_labels(
        read_only=False,
        destructive=False,
        idempotent=True,
        title="Add a Dashboard Action",
    ),
)
async def add_action(params: AddActionInput) -> str:
    """Add a filter, highlight, URL, go-to-sheet, or change-parameter action to a dashboard.

    A URL is written unchanged, placeholders such as ``<Category>`` included.
    Field mappings go into one ``<link>`` before ``<command>``: source fields are
    looked up in the source sheets' datasource, target fields in the target
    sheets' one; the sheets of one side must share a datasource. highlight_fields
    writes the fields' captions; date parts as MONTH(Order Date).

    Sources and filter or highlight targets must be worksheets on the
    dashboard; a go-to-sheet target is any other sheet than that dashboard.
    All inputs are checked before the workbook changes.

    Args:
        params: Contains file_path, dashboard_name, action_name, action_type,
            source/target worksheets, activation mode, and optional field
            mappings, URL template, target sheet, or parameter, field and
            aggregation.

    Returns:
        str: One line naming the action; remove_action takes that name.

    Raises:
        ToolFailure: If an input is unknown, unused or missing, or the name is
            used; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    _check_unused_inputs(params)

    target_db = _dashboard_named(root, params.dashboard_name)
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
    target_sheet = (
        _target_sheet(root, params.target_sheet_name, target_db)
        if params.target_sheet_name
        else ""
    )
    parameter_source = (
        _parameter_source(
            root,
            source_ws_actual,
            params.parameter_name or "",
            params.field_name or "",
            params.aggregation or None,
        )
        if params.action_type == "change-parameter"
        else None
    )

    if any(
        a.get("caption", "").lower() == params.action_name.lower()
        for a in _workbook_actions(root)
    ):
        raise ToolFailure(
            f"An action named '{params.action_name}' already exists. "
            "Choose another name."
        )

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
    elif params.action_type == "go-to-sheet":
        action = _new_action(
            root, params.action_name, params.activation, tag="nav-action"
        )
        _add_source(action, db_name_actual, dashboard_sheets, source_ws_actual)
        _add_params(action, [("sheet", target_sheet)])
        _add_manifest_entry(root, "NavigationAction")
    elif parameter_source is not None:
        action = _new_action(
            root, params.action_name, params.activation, tag="edit-parameter-action"
        )
        _add_source(action, db_name_actual, dashboard_sheets, source_ws_actual)
        _write_parameter_action(action, parameter_source)
        _add_manifest_entry(root, "ParameterAction")
        _add_manifest_entry(root, "ParameterActionClearSelection")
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
    _store_workbook(params.file_path, tree)
    return _reply(
        f"Added action '{action.get('caption', params.action_name)}'.", *notes
    )


class RemoveActionInput(ToolInput):
    """Input for removing an action."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    action_name: str = Field(
        ..., description="Name (caption) of the action to remove", min_length=1
    )


@mcp.tool(
    annotations=ToolAnnotations(
        title="Remove a Dashboard Action",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def remove_action(params: RemoveActionInput) -> str:
    """Remove one of the workbook's actions by its name, ignoring case.

    Covers filter, highlight, URL, go-to-sheet, change-parameter and change-set-values
    actions. When several share the name, the first one is removed. Actions of a
    datasource are not touched.

    Args:
        params: Contains file_path and action_name.

    Returns:
        str: One line naming the removed action as the workbook spells it.

    Raises:
        ToolFailure: If no action has the name; the message lists the names.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()

    actions = _workbook_actions(root)
    for action in actions:
        caption = action.get("caption", action.get("name", ""))
        if caption.lower() == params.action_name.lower():
            if (parent := action.getparent()) is not None:
                parent.remove(action)
            _store_workbook(params.file_path, tree)
            return _reply(f"Removed action '{caption}'.")

    available = [a.get("caption", a.get("name", "?")) for a in actions]
    raise ToolFailure(
        f"Action '{params.action_name}' not found."
        f" Available: {', '.join(available) if available else '(none)'}"
    )


class ListActionsInput(ToolInput):
    """Input for listing all workbook actions."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath


@mcp.tool(
    annotations=ToolAnnotations(
        title="List All Dashboard Actions",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
    description=(
        "List the workbook's actions, one line each: name (as remove_action"
        " takes it), type, activation, sources → targets, what it sets, field"
        " mappings or a highlight's fields, URL and clearing."
    ),
)
async def list_actions(params: ListActionsInput) -> str:
    """List the workbook's actions, one line each.

    Lists the filter, highlight, URL, go-to-sheet, change-parameter and
    change-set-values actions of the workbook, not those of a datasource. Each
    line reads ``<name>: <type>, <activation>; <sources> → <targets>`` followed
    by what the action sets (``Parameter Rate``, ``Aggregation sum``, ``Set Top``,
    any other param as ``<name> <value>``), ``fields <source> → <target>`` (a highlight's fields
    as ``fields <a>, <b>``), ``url <url>`` and
    ``clearing <text>``, each part left out when empty. The name is the one
    ``remove_action`` takes; an action without one reads ``Action <i>``.

    Args:
        params: Contains file_path to the workbook.

    Returns:
        str: A count line, then one line per action, ending in ``N of M shown``
        when the stopping point is reached.
    """
    root = _parse_workbook(params.file_path).getroot()

    all_actions = _workbook_actions(root)
    if not all_actions:
        return "No actions found in this workbook."

    lines: list[str] = []
    for i, action in enumerate(all_actions, 1):
        desc = _describe_action(root, action)
        parts = _action_line(desc, action.get("clearing", ""))
        lines.append(f"{desc['name'] or f'Action {i}'}: {parts}")
    return _fit(lines, head=f"{len(all_actions)} actions")
