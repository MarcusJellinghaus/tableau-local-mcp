"""MCP tools for workbook actions."""

import os
from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.action_xml import (
    _action_info,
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
from tableau_local_mcp.app import mcp
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.xml_helpers import _resolve_field_full


class AddActionInput(BaseModel):
    """Input for adding a dashboard action."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v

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


def _check_unused_inputs(params: AddActionInput) -> str | None:
    """Reject inputs the action type does not use, and require the ones it needs.

    An empty list or mapping counts as not given.

    Returns:
        An ``Error …`` reply, or None when the inputs fit the action type.
    """
    kind = params.action_type
    if kind == "url":
        if params.target_worksheets:
            return "Error: target_worksheets is not used by URL actions; omit it."
        if params.field_mappings:
            return "Error: field_mappings is not used by URL actions; omit it."
        if not params.url:
            return "Error: 'url' is required for URL actions."
        return None
    if params.url:
        return f"Error: url is not used by {kind} actions; omit it."
    if kind == "highlight" and params.field_mappings:
        return "Error: field_mappings is not used by highlight actions; omit it."
    if not params.target_worksheets:
        return f"Error: target_worksheets is required for {kind} actions."
    return None


def _resolve_sheets(
    root: etree._Element,
    role: str,
    names: list[str],
    dashboard: str,
    dashboard_sheets: list[str],
) -> list[str] | str:
    """Map worksheet names case-insensitively to the workbook's, without duplicates.

    ``role`` ("Source" or "Target") names the input in error replies.

    Returns:
        The worksheet names as the workbook spells them, in input order, or an
        ``Error …`` reply for a name that is no worksheet or not on the dashboard.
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
            return f"Error: {role} worksheet '{name}' not found. Available: {available}"
        if found not in dashboard_sheets:
            return (
                f"Error: {role} worksheet '{found}' is not on dashboard '{dashboard}'."
            )
        actual.append(found)
    return list(dict.fromkeys(actual))


def _mapping_pairs(
    root: etree._Element,
    field_mappings: dict[Any, Any],
    sources: list[str],
    targets: list[str],
) -> list[tuple[str, str]] | str:
    """Resolve field mappings to (source, target) qualified refs.

    Source fields are looked up in the datasource of the source sheets, target
    fields in that of the target sheets.

    Returns:
        The pairs in input order, or an ``Error …`` reply for a non-string key or
        value, sheets of one side on different datasources, or an unknown field.
    """
    for key, value in field_mappings.items():
        if not isinstance(key, str) or not isinstance(value, str):
            return (
                f"Error: field_mappings must map field names to field names;"
                f" got {key!r}: {value!r}."
            )
    try:
        src_ds, src_name = _side_datasource(root, sources)
        tgt_ds, tgt_name = _side_datasource(root, targets)
    except ValueError as e:
        return f"Error: {e}"
    pairs: list[tuple[str, str]] = []
    for source_field, target_field in field_mappings.items():
        source = _resolve_field_full(source_field, src_ds, src_name)
        if source is None:
            return (
                f"Error: Field '{source_field}' not found in datasource '{src_name}'."
            )
        target = _resolve_field_full(target_field, tgt_ds, tgt_name)
        if target is None:
            return (
                f"Error: Field '{target_field}' not found in datasource '{tgt_name}'."
            )
        pairs.append((source["qualified_ref"], target["qualified_ref"]))
    return pairs


@mcp.tool(
    name="tableau_add_action",
    annotations=ToolAnnotations(
        title="Add a Dashboard Action",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
async def tableau_add_action(params: AddActionInput) -> str:
    """Add a filter, highlight, or URL action to a dashboard.

    Creates action XML matching Tableau's internal schema:
      <action caption="..." name="[ActionN_GUID]">
        <activation auto-clear="true" type="on-select|on-hover|explicit"/>
        <source dashboard="..." type="sheet" worksheet="..."/>  (one source sheet)
        <source dashboard="..." type="sheet">                   (several)
          <exclude-sheet name="..."/>  (each dashboard sheet not a source)
        </source>
        <link caption="..." expression="tsl:..."/>  (filter field mappings)
        <command command="tsc:tsl-filter|tsc:brush">  (filter, highlight)
          <param name="exclude" value="..."/>  (dashboard sheets not targets)
          <param name="special-fields" value="all"/>  (or field-captions)
          <param name="target" value="DashboardName"/>
        </command>
        <link caption="..." expression="https://..."/>  (URL, no command)
      </action>

    A URL is written unchanged, placeholders such as ``<Category>`` included.
    Field mappings go into one ``<link>`` before ``<command>``: source fields are
    looked up in the source sheets' datasource, target fields in the target
    sheets' one; the sheets of one side must share a datasource.

    Every source and target must be a worksheet on the dashboard. All inputs
    are checked before the workbook changes. Call tableau_save_workbook
    afterwards to persist.

    Args:
        params: Contains filepath, dashboard_name, action_name, action_type,
            source/target worksheets, activation mode, and optional field
            mappings or URL template.

    Returns:
        str: Confirmation with action details.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()
        error = _check_unused_inputs(params)
        if error:
            return error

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
            return (
                f"Error: Dashboard '{params.dashboard_name}' not found."
                f" Available: {available or '(none)'}"
            )
        db_name_actual = target_db.get("name", "")
        dashboard_sheets = _dashboard_sheets(root, target_db)

        source_ws_actual = _resolve_sheets(
            root, "Source", params.source_worksheets, db_name_actual, dashboard_sheets
        )
        if isinstance(source_ws_actual, str):
            return source_ws_actual
        target_ws_actual = _resolve_sheets(
            root,
            "Target",
            params.target_worksheets or [],
            db_name_actual,
            dashboard_sheets,
        )
        if isinstance(target_ws_actual, str):
            return target_ws_actual

        if any(
            a.get("caption", "").lower() == params.action_name.lower()
            for a in _workbook_actions(root)
        ):
            return f"Error: An action named '{params.action_name}' already exists."

        pairs: list[tuple[str, str]] = []
        if params.field_mappings:
            resolved = _mapping_pairs(
                root, params.field_mappings, source_ws_actual, target_ws_actual
            )
            if isinstance(resolved, str):
                return resolved
            pairs = resolved

        if params.action_type == "url":
            action = _new_action(root, params.action_name, params.activation)
            _add_source(action, db_name_actual, dashboard_sheets, source_ws_actual)
            _add_link(action, params.action_name, params.url or "")
        else:
            exclude = _join_exclude(
                sorted(set(dashboard_sheets) - set(target_ws_actual))
            )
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
                list(params.field_mappings or {}) or None,
            )
        internal_name = action.get("name", "")

        result = (
            f"Successfully added {params.action_type} action:\n\n"
            f"- **Name:** {params.action_name}\n"
            f"- **Internal ID:** `{internal_name}`\n"
            f"- **Type:** {params.action_type}\n"
            f"- **Activation:** {params.activation}\n"
            f"- **Sources:** {', '.join(source_ws_actual)}\n"
        )
        if target_ws_actual:
            result += f"- **Targets:** {', '.join(target_ws_actual)}\n"
        if params.url:
            result += f"- **URL:** `{params.url}`\n"
        if params.field_mappings:
            result += f"- **Field mappings:** {len(params.field_mappings)} mappings\n"
        result += (
            "\n**Important:** Call `tableau_save_workbook` to persist this change."
        )
        _store_workbook(params.filepath, tree)
        return result

    except ValueError as e:
        return f"Error: {e}"
    except Exception as e:
        return f"Error adding action: {type(e).__name__}: {e}"


class RemoveActionInput(BaseModel):
    """Input for removing an action."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    action_name: str = Field(
        ..., description="Name (caption) of the action to remove", min_length=1
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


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
    """Remove an action from the workbook by name.

    Searches all <action> elements and removes the one matching the given name.
    Call tableau_save_workbook afterwards to persist.

    Args:
        params: Contains filepath and action_name.

    Returns:
        str: Confirmation or error if action not found.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        for actions_parent in [root] + list(root.findall(".//dashboard")):
            actions_elem = actions_parent.find("actions")
            if actions_elem is None:
                continue
            for action in actions_elem.findall("action"):
                caption = action.get("caption", action.get("name", ""))
                if caption.lower() == params.action_name.lower():
                    actions_elem.remove(action)
                    _store_workbook(params.filepath, tree)
                    return (
                        f"Successfully removed action '{caption}'.\n\n"
                        f"**Important:** Call `tableau_save_workbook` to persist this change."
                    )

        available = []
        for action in root.findall(".//action"):
            available.append(action.get("caption", action.get("name", "?")))
        return f"Error: Action '{params.action_name}' not found. Available: {', '.join(available) if available else '(none)'}"

    except Exception as e:
        return f"Error removing action: {type(e).__name__}: {e}"


class ListActionsInput(BaseModel):
    """Input for listing all workbook actions."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


@mcp.tool(
    name="tableau_list_actions",
    annotations=ToolAnnotations(
        title="List All Dashboard Actions",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_list_actions(params: ListActionsInput) -> str:
    """List all actions in a Tableau workbook with full details.

    Shows filter actions, highlight actions, URL actions, go-to-sheet actions,
    and parameter actions. For each action displays: name, type, activation
    (hover/select/menu), source and target worksheets/dashboards, and field
    mappings or URL templates.

    Args:
        params: Contains filepath to the workbook.

    Returns:
        str: Markdown-formatted list of all actions with details.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()
        lines = [f"# Actions in `{os.path.basename(params.filepath)}`\n"]

        all_actions = root.findall(".//action")
        if not all_actions:
            return "No actions found in this workbook."

        for i, action in enumerate(all_actions, 1):
            name = action.get("caption", action.get("name", f"Action {i}"))
            action_type, url = _action_info(action)

            type_map = {
                "filter": "Filter",
                "highlight": "Highlight",
                "url": "URL",
                "viz": "Go to Sheet",
                "parameter": "Change Parameter",
            }
            readable_type = type_map.get(action_type.lower(), action_type) or "unknown"

            lines.append(f"## {i}. {name}")
            lines.append(f"**Type:** {readable_type}")

            act = action.find("activation")
            activation = (
                act.get("type", "") if act is not None else action.get("activation", "")
            )
            act_map = {
                "on-select": "On Select",
                "on-hover": "On Hover",
                "on-menu": "On Menu",
            }
            if activation:
                lines.append(f"**Activation:** {act_map.get(activation, activation)}")

            sources = action.findall(".//source")
            if sources:
                src_list = []
                for s in sources:
                    ws = s.get("worksheet", "")
                    db = s.get("dashboard", "")
                    if ws:
                        src_list.append(ws)
                    elif db:
                        src_list.append(f"[Dashboard] {db}")
                if src_list:
                    lines.append(f"**Source:** {', '.join(src_list)}")

            targets = action.findall(".//target")
            if targets:
                tgt_list = []
                for t in targets:
                    ws = t.get("worksheet", "")
                    db = t.get("dashboard", "")
                    if ws:
                        tgt_list.append(ws)
                    elif db:
                        tgt_list.append(f"[Dashboard] {db}")
                if tgt_list:
                    lines.append(f"**Target:** {', '.join(tgt_list)}")

            field_maps = action.findall(".//link")
            if field_maps:
                lines.append("**Field Mappings:**")
                for fm in field_maps:
                    src_field = fm.get("srcfield", fm.get("source", "?"))
                    dst_field = fm.get("dstfield", fm.get("target", "?"))
                    lines.append(f"  - `{src_field}` → `{dst_field}`")

            if url:
                lines.append(f"**URL:** `{url}`")

            clearing = action.get("clearing", "")
            if clearing:
                clear_map = {
                    "SA_CLEAR_ON_NEW": "Clear on new selection",
                    "SA_KEEP": "Keep selection",
                    "SA_CLEAR": "Clear all",
                }
                lines.append(f"**Clearing:** {clear_map.get(clearing, clearing)}")

            lines.append("")

        lines.append(f"**Total actions:** {len(all_actions)}")
        return "\n".join(lines)

    except Exception as e:
        return f"Error listing actions: {type(e).__name__}: {e}"
