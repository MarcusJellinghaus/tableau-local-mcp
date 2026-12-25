"""MCP tools that read workbook structure and fields, and change, rename and save workbooks."""

import contextlib
import os
import shutil
import tempfile
import zipfile
from datetime import datetime

from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.models_common import DatasourceSelector, ReadWorkbookInput
from tableau_local_mcp.state import _workbook_cache, _workbook_disk_state
from tableau_local_mcp.workbook_io import (
    _forget_workbook,
    _mtime_ns,
    _parse_workbook,
    _parse_workbook_for_edit,
    _twb_entry_name,
)
from tableau_local_mcp.xml_helpers import _find_datasource


@mcp.tool(
    name="tableau_read_workbook_structure",
    annotations=ToolAnnotations(
        title="Read Tableau Workbook Structure",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_read_workbook_structure(params: ReadWorkbookInput) -> str:
    """Parse and display the full structure of a Tableau Workbook (.twb or .twbx) file.

    Returns workbook version, list of datasources with their connection types,
    all worksheets, dashboards, and a summary of calculated fields and parameters.

    Args:
        params (ReadWorkbookInput): Contains filepath to the .twb or .twbx file.

    Returns:
        str: Markdown-formatted summary of the workbook structure.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()

        version = root.get("version", "unknown")
        lines = [
            f"# Workbook Structure\n**File:** `{os.path.basename(params.filepath)}`\n**Tableau Version:** {version}\n"
        ]

        # --- Datasources ---
        # Top level only: worksheets repeat each datasource they use as a reference.
        datasources = root.findall("./datasources/datasource")
        lines.append(f"## Datasources ({len(datasources)})\n")
        for ds in datasources:
            caption = ds.get("caption", ds.get("name", "unnamed"))
            ds_name = ds.get("name", "")
            conn = ds.find(".//connection")
            conn_class = conn.get("class", "unknown") if conn is not None else "N/A"
            conn_server = conn.get("server", "") if conn is not None else ""
            conn_dbname = conn.get("dbname", "") if conn is not None else ""
            conn_filename = conn.get("filename", "") if conn is not None else ""

            lines.append(f"- **{caption}** (internal: `{ds_name}`)")
            lines.append(f"  - Connection: `{conn_class}`")
            if conn_server:
                lines.append(f"  - Server: `{conn_server}`")
            if conn_dbname:
                lines.append(f"  - Database: `{conn_dbname}`")
            if conn_filename:
                lines.append(f"  - File: `{conn_filename}`")

            # Parameters also hold a <calculation>; they are listed below instead.
            if ds_name != "Parameters":
                calcs = [
                    c for c in ds.findall("column") if c.find("calculation") is not None
                ]
                if calcs:
                    lines.append(f"  - Calculated fields: {len(calcs)}")

        # --- Worksheets ---
        worksheets = root.findall(".//worksheet")
        lines.append(f"\n## Worksheets ({len(worksheets)})\n")
        for ws in worksheets:
            lines.append(f"- {ws.get('name', 'unnamed')}")

        # --- Dashboards ---
        dashboards = root.findall(".//dashboard")
        if dashboards:
            lines.append(f"\n## Dashboards ({len(dashboards)})\n")
            for db in dashboards:
                lines.append(f"- {db.get('name', 'unnamed')}")

        # --- Parameters ---
        params_ds = root.find(".//datasource[@name='Parameters']")
        if params_ds is not None:
            param_cols = params_ds.findall(".//column")
            if param_cols:
                lines.append(f"\n## Parameters ({len(param_cols)})\n")
                for col in param_cols:
                    pname = col.get("caption", col.get("name", "?"))
                    ptype = col.get("datatype", "?")
                    lines.append(f"- **{pname}** (type: {ptype})")

        return "\n".join(lines)

    except Exception as e:
        return f"Error reading workbook: {type(e).__name__}: {e}"


@mcp.tool(
    name="tableau_list_fields",
    annotations=ToolAnnotations(
        title="List Fields in a Datasource",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_list_fields(params: DatasourceSelector) -> str:
    """List all fields (columns) in a specific datasource of a Tableau workbook.

    Shows field name, data type, role (dimension/measure), and whether it is a calculated field.

    Args:
        params (DatasourceSelector): Contains filepath and optional datasource_name.

    Returns:
        str: Markdown-formatted table of all fields.
    """
    try:
        tree = _parse_workbook(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        columns = ds.findall(".//column")
        if not columns:
            return f"No columns found in datasource '{ds_caption}'."

        lines = [f"# Fields in '{ds_caption}'\n"]
        lines.append("| # | Name | Data Type | Role | Calculated | Format |")
        lines.append("|---|------|-----------|------|------------|--------|")

        for i, col in enumerate(columns, 1):
            name = col.get("caption", col.get("name", "?"))
            dtype = col.get("datatype", "?")
            role = col.get("role", "?")
            has_calc = (
                "Yes"
                if col.get("calculation") is not None
                or col.find("calculation") is not None
                else "No"
            )

            # Detect default formatting
            default_format = "-"
            format_elem = col.find(".//format[@attr='numbers']")
            if format_elem is None:
                format_elem = col.find(".//format[@attr='format-string']")
            if format_elem is not None:
                default_format = f"`{format_elem.get('value')}`"

            lines.append(
                f"| {i} | {name} | {dtype} | {role} | {has_calc} | {default_format} |"
            )

        lines.append(f"\n**Total fields:** {len(columns)}")
        return "\n".join(lines)

    except Exception as e:
        return f"Error listing fields: {type(e).__name__}: {e}"


class ModifyConnectionInput(BaseModel):
    """Input for modifying a datasource connection."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    server: str | None = Field(default=None, description="New server hostname/IP")
    port: str | None = Field(default=None, description="New port number")
    dbname: str | None = Field(default=None, description="New database name")
    username: str | None = Field(default=None, description="New username")
    filename: str | None = Field(
        default=None,
        description="New file path (for file-based connections like Excel, CSV)",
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
    name="tableau_modify_connection",
    annotations=ToolAnnotations(
        title="Modify Datasource Connection",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_modify_connection(params: ModifyConnectionInput) -> str:
    """Modify the connection details (server, database, file path, etc.) of a datasource.

    Only the attributes you provide will be changed; others remain untouched.
    Call tableau_save_workbook afterwards to persist.

    Args:
        params (ModifyConnectionInput): Contains filepath, datasource_name, and
            optional server, port, dbname, username, filename fields.

    Returns:
        str: Summary of changes made, or error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)
        conn = ds.find(".//connection")

        if conn is None:
            return f"Error: No connection element found in datasource '{ds_caption}'."

        changes = []
        for attr, value in [
            ("server", params.server),
            ("port", params.port),
            ("dbname", params.dbname),
            ("username", params.username),
            ("filename", params.filename),
        ]:
            if value is not None:
                old = conn.get(attr, "(not set)")
                conn.set(attr, value)
                changes.append(f"- **{attr}:** `{old}` → `{value}`")

        if not changes:
            return "No changes specified. Provide at least one of: server, port, dbname, username, filename."

        _workbook_cache[os.path.expanduser(params.filepath)] = tree

        return (
            f"Modified connection for datasource '{ds_caption}':\n\n"
            + "\n".join(changes)
            + "\n\n**Important:** Call `tableau_save_workbook` to persist these changes."
        )

    except Exception as e:
        return f"Error modifying connection: {type(e).__name__}: {e}"


class SaveWorkbookInput(BaseModel):
    """Input for saving a modified workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to the .twb file to save", min_length=1
    )
    output_path: str | None = Field(
        default=None,
        description="Optional output path. If omitted, overwrites the original (after creating a backup). Must have the same extension as filepath.",
    )
    create_backup: bool = Field(
        default=True, description="Whether to create a .bak backup before overwriting"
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


def _make_backup(output: str, enabled: bool) -> str | None:
    """Copy `output` to a timestamped `.bak` next to it; None when disabled or `output` doesn't exist.

    Returns:
        The backup path, or None if no backup was made.
    """
    if not enabled or not os.path.exists(output):
        return None
    backup_path = f"{output}.{datetime.now():%Y%m%d_%H%M%S}.bak"
    shutil.copy2(output, backup_path)
    return backup_path


@mcp.tool(
    name="tableau_save_workbook",
    annotations=ToolAnnotations(
        title="Save Modified Workbook",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_save_workbook(params: SaveWorkbookInput) -> str:
    """Save a modified workbook back to disk.

    By default creates a timestamped .bak backup of the original file before
    overwriting. You can also specify an alternative output_path to save a copy.

    Args:
        params (SaveWorkbookInput): Contains filepath, optional output_path,
            and create_backup flag.

    Returns:
        str: Confirmation with backup path and save location.
    """
    try:
        filepath = os.path.expanduser(params.filepath)
        output = (
            os.path.expanduser(params.output_path) if params.output_path else filepath
        )
        # The validator limits filepath to lowercase .twb / .twbx.
        ext = os.path.splitext(filepath)[1]
        if os.path.splitext(output)[1].lower() != ext:
            return f"Error: output_path must end in '{ext}', like the workbook. Nothing was written."

        tree = _workbook_cache.get(filepath)
        if tree is None:
            return (
                "Error: No modifications found in memory for this workbook. "
                "Use a read or modify tool first, then call save."
            )

        if _mtime_ns(filepath) != _workbook_disk_state[filepath][0]:
            _forget_workbook(filepath)
            return (
                f"Error: '{filepath}' changed on disk since it was read, or was removed. "
                "Nothing was written and the in-memory edits were discarded. "
                "Read the workbook again and redo the changes."
            )

        if filepath.endswith(".twbx"):
            tmp_twb = tempfile.mktemp(suffix=".twb")  # noqa: S306  # a private temp file would change the archive entry's permissions
            tmp_twbx = tempfile.mktemp(suffix=".twbx")  # noqa: S306  # a private temp file would change the saved workbook's permissions
            try:
                tree.write(
                    tmp_twb, xml_declaration=True, encoding="utf-8", pretty_print=True
                )
                # Entries come from filepath, never from the output: the output may
                # be another workbook. Order is kept; only the .twb that was read is
                # replaced, under its own name.
                with (
                    zipfile.ZipFile(filepath, "r") as zin,
                    zipfile.ZipFile(tmp_twbx, "w", zipfile.ZIP_DEFLATED) as zout,
                ):
                    twb_name = _twb_entry_name(zin)
                    for item in zin.infolist():
                        if item.filename == twb_name:
                            zout.write(tmp_twb, twb_name)
                        else:
                            zout.writestr(item, zin.read(item.filename))
                # The backup follows the build, so a failed build touches nothing.
                # If the move fails, the .bak is kept: it may be the only good copy.
                backup_path = _make_backup(output, params.create_backup)
                shutil.move(tmp_twbx, output)
            finally:
                # Suppressed, so that the original error reaches the except below.
                for tmp in (tmp_twb, tmp_twbx):
                    with contextlib.suppress(OSError):
                        os.remove(tmp)
        else:
            backup_path = _make_backup(output, params.create_backup)
            # Written in place, not via a temp file + move: that could change the
            # file's permissions.
            tree.write(
                output, xml_declaration=True, encoding="utf-8", pretty_print=True
            )

        # Clear cache for this file
        _forget_workbook(filepath)

        result = f"Workbook saved to `{output}`."
        if backup_path:
            result += f"\nBackup created at `{backup_path}`."
        return result

    except Exception as e:
        return f"Error saving workbook: {type(e).__name__}: {e}"


class SetDatasourceCaptionInput(BaseModel):
    """Input for changing a datasource's display name."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    datasource_name: str = Field(..., description="Current datasource name or caption")
    new_caption: str = Field(..., description="New display name for the datasource")


@mcp.tool(
    name="tableau_set_datasource_caption",
    description="Set or update the display name (caption) of a datasource.",
)
async def tableau_set_datasource_caption(params: SetDatasourceCaptionInput) -> str:
    """Rename a datasource's display name.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        for ds in root.findall(".//datasource"):
            ds_name = ds.get("name", "")
            ds_caption = ds.get("caption", "")
            if ds_name == "Parameters":
                continue
            if params.datasource_name in (ds_caption, ds_name):
                old = ds_caption or ds_name
                ds.set("caption", params.new_caption)
                _workbook_cache[os.path.expanduser(params.filepath)] = tree
                return (
                    f"✅ Renamed datasource **{old}** → **{params.new_caption}**\n\n"
                    f"**Important:** Call `tableau_save_workbook` to persist."
                )

        return f"Error: Datasource '{params.datasource_name}' not found."
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
