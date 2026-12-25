"""MCP tools for workbook actions."""

import os
import uuid
from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.workbook_io import _parse_workbook, _parse_workbook_for_edit
from tableau_local_mcp.xml_helpers import _action_info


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
        <activation auto-clear="true" type="on-select|on-hover"/>
        <source dashboard="..." type="sheet" worksheet="..."/>
        <link .../> (optional, for filter field mappings)
        <command command="tsc:tsl-filter|tsc:brush">
          <param name="target" value="DashboardName"/>
          <param name="special-fields" value="all"/> (or field-captions/exclude)
        </command>
      </action>

    Call tableau_save_workbook afterwards to persist.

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

        # Validate dashboard exists
        target_db = None
        db_name_actual = ""
        for db in root.findall(".//dashboard"):
            if db.get("name", "").lower() == params.dashboard_name.lower():
                target_db = db
                db_name_actual = db.get("name", "")
                break
        if target_db is None:
            available = [db.get("name", "?") for db in root.findall(".//dashboard")]
            return f"Dashboard '{params.dashboard_name}' not found. Available: {', '.join(available)}"

        # Validate source worksheets exist
        existing_ws = {
            ws.get("name", "").lower(): ws.get("name", "")
            for ws in root.findall(".//worksheet")
        }
        source_ws_actual = []
        for src in params.source_worksheets:
            if src.lower() not in existing_ws:
                return f"Source worksheet '{src}' not found. Available: {', '.join(existing_ws.values())}"
            source_ws_actual.append(existing_ws[src.lower()])

        target_ws_actual = []
        if params.action_type in ("filter", "highlight"):
            if not params.target_worksheets:
                return (
                    f"target_worksheets is required for {params.action_type} actions."
                )
            for tgt in params.target_worksheets:
                if tgt.lower() not in existing_ws:
                    return f"Target worksheet '{tgt}' not found. Available: {', '.join(existing_ws.values())}"
                target_ws_actual.append(existing_ws[tgt.lower()])

        # Check for duplicate action name
        for existing_action in root.findall(".//action"):
            if existing_action.get("caption", "").lower() == params.action_name.lower():
                return f"Error: An action named '{params.action_name}' already exists."

        # Find or create <actions> element
        actions_elem = root.find("actions")
        if actions_elem is None:
            actions_elem = etree.SubElement(root, "actions")

        # Generate unique action name in Tableau's bracket format: [ActionN_GUID]
        guid = uuid.uuid4().hex.upper()
        existing_nums = []
        for a in root.findall(".//action"):
            n = a.get("name", "")
            if n.startswith("[Action"):
                try:
                    num = int(n.split("_")[0].replace("[Action", ""))
                    existing_nums.append(num)
                except (ValueError, IndexError):
                    pass
        next_num = max(existing_nums, default=0) + 1
        internal_name = f"[Action{next_num}_{guid}]"

        # Build action element with correct schema
        action = etree.SubElement(actions_elem, "action")
        action.set("caption", params.action_name)
        action.set("name", internal_name)

        # Child 1: <activation>
        activation_elem = etree.SubElement(action, "activation")
        activation_elem.set("auto-clear", "true")
        activation_elem.set("type", params.activation)

        # Determine command type and build structure
        if params.action_type == "filter":
            # Child 2: <source> — one per source worksheet
            for src_ws in source_ws_actual:
                source_elem = etree.SubElement(action, "source")
                source_elem.set("dashboard", db_name_actual)
                source_elem.set("type", "sheet")
                source_elem.set("worksheet", src_ws)

            # Child 3 (optional): <link> for field mappings
            # (complex filter links are typically generated by Tableau UI)

            # Child 4: <command>
            command_elem = etree.SubElement(action, "command")
            command_elem.set("command", "tsc:tsl-filter")

            # Determine exclude list (all worksheets in dashboard minus targets)
            all_dashboard_ws = set()
            for zone in target_db.findall(".//zone"):
                zn = zone.get("name", "")
                if zn:
                    all_dashboard_ws.add(zn)
            exclude_ws = sorted(
                all_dashboard_ws - set(target_ws_actual) - set(source_ws_actual)
            )
            if exclude_ws:
                exclude_param = etree.SubElement(command_elem, "param")
                exclude_param.set("name", "exclude")
                exclude_param.set("value", ",".join(exclude_ws))

            if params.field_mappings:
                # Use field-captions param
                captions = etree.SubElement(command_elem, "param")
                captions.set("name", "field-captions")
                captions.set("value", ",".join(params.field_mappings.keys()))
            else:
                # Default: all fields
                special = etree.SubElement(command_elem, "param")
                special.set("name", "special-fields")
                special.set("value", "all")

            target_param = etree.SubElement(command_elem, "param")
            target_param.set("name", "target")
            target_param.set("value", db_name_actual)

        elif params.action_type == "highlight":
            # Highlight actions use tsc:brush command
            # <source> — can specify dashboard-level or worksheet-level
            if len(source_ws_actual) == 1:
                source_elem = etree.SubElement(action, "source")
                source_elem.set("dashboard", db_name_actual)
                source_elem.set("type", "sheet")
                source_elem.set("worksheet", source_ws_actual[0])
            else:
                # Multiple sources: use dashboard-level source with exclude-sheet
                source_elem = etree.SubElement(action, "source")
                source_elem.set("dashboard", db_name_actual)
                source_elem.set("type", "sheet")

            # <command>
            command_elem = etree.SubElement(action, "command")
            command_elem.set("command", "tsc:brush")

            # Determine exclude list (worksheets NOT targeted)
            all_dashboard_ws = set()
            for zone in target_db.findall(".//zone"):
                zn = zone.get("name", "")
                if zn:
                    all_dashboard_ws.add(zn)
            exclude_ws = sorted(
                all_dashboard_ws - set(target_ws_actual) - set(source_ws_actual)
            )
            if exclude_ws:
                exclude_param = etree.SubElement(command_elem, "param")
                exclude_param.set("name", "exclude")
                exclude_param.set("value", ",".join(exclude_ws))

            # Use special-fields=all by default
            special = etree.SubElement(command_elem, "param")
            special.set("name", "special-fields")
            special.set("value", "all")

            target_param = etree.SubElement(command_elem, "param")
            target_param.set("name", "target")
            target_param.set("value", db_name_actual)

        elif params.action_type == "url":
            if not params.url:
                return "Error: 'url' is required for URL actions."

            for src_ws in source_ws_actual:
                source_elem = etree.SubElement(action, "source")
                source_elem.set("dashboard", db_name_actual)
                source_elem.set("type", "sheet")
                source_elem.set("worksheet", src_ws)

            command_elem = etree.SubElement(action, "command")
            command_elem.set("command", "tsc:tsl-navigate")
            url_param = etree.SubElement(command_elem, "param")
            url_param.set("name", "url")
            url_param.set("value", params.url)
            target_param = etree.SubElement(command_elem, "param")
            target_param.set("name", "target")
            target_param.set("value", "new")

        else:
            return f"Error: Unknown action_type '{params.action_type}'. Use 'filter', 'highlight', or 'url'."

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
        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return result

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
                    _workbook_cache[os.path.expanduser(params.filepath)] = tree
                    return (
                        f"Successfully removed action '{caption}'.\n\n"
                        f"**Important:** Call `tableau_save_workbook` to persist this change."
                    )

        available = []
        for action in root.findall(".//action"):
            available.append(action.get("caption", action.get("name", "?")))
        return f"Action '{params.action_name}' not found. Available: {', '.join(available) if available else '(none)'}"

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
