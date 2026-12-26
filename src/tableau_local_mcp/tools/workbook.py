"""MCP tools that read workbook structure and fields, and change, rename and save workbooks."""

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.datasource_info import (
    ConnectionInfo,
    DatasourceInfo,
    _read_datasource,
    _real_connections,
    _shown_value,
)
from tableau_local_mcp.models_common import (
    DatasourceSelector,
    ReadWorkbookInput,
    WorkbookPath,
)
from tableau_local_mcp.workbook_io import (
    _check_path,
    _parse_workbook,
    _parse_workbook_for_edit,
    _save_workbook_to_disk,
    _store_workbook,
)
from tableau_local_mcp.xml_helpers import (
    _field_candidates,
    _field_column,
    _find_datasource,
    _unbracket,
)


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

    Shows the Tableau release that saved the file, then the datasources, worksheets,
    dashboards (stories included) and parameters, one per line. A datasource line holds
    its caption and internal name, where the data comes from (file, database or
    published datasource; several connections get a line each), its extract and the
    number of calculated fields. User names, passwords and the folders of absolute paths
    are never shown.

    Args:
        params (ReadWorkbookInput): Contains filepath to the .twb or .twbx file.

    Returns:
        str: Plain lines: the Tableau release and file format, then a
        "<Section> (N):" heading per list, followed by its items.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()

        build = (root.get("source-build") or "").partition(" ")[0]
        fmt = root.get("version") or "unknown"
        lines = [
            f"Saved by Tableau {build} (file format {fmt})"
            if build
            else f"File format {fmt}"
        ]

        # Top level only: worksheets repeat each datasource they use as a reference.
        datasources = root.findall("./datasources/datasource")
        ds_lines: list[str] = []
        ds_count = 0
        for ds in datasources:
            if ds.get("name") != "Parameters":
                ds_count += 1
                ds_lines += _datasource_lines(_read_datasource(ds))
        lines += [f"Datasources ({ds_count}):", *ds_lines]

        # Direct children only: a story's captured state repeats sheets by name.
        worksheets = [w.get("name", "") for w in root.findall("./worksheets/worksheet")]
        lines += _section("Worksheets", worksheets)

        dashboards = [d.get("name", "") for d in root.findall("./dashboards/dashboard")]
        if dashboards:
            lines += _section("Dashboards", dashboards)

        parameters = [
            f"{col.get('caption') or col.get('name', '')} ({col.get('datatype', '?')})"
            for ds in datasources
            if ds.get("name") == "Parameters"
            for col in ds.findall("column")
        ]
        if parameters:
            lines += _section("Parameters", parameters)

        return "\n".join(lines)

    except Exception as e:
        return f"Error reading workbook: {type(e).__name__}: {e}"


def _section(title: str, items: list[str]) -> list[str]:
    """Return a list's heading with its item count, followed by the items.

    Returns:
        The lines of the section.
    """
    return [f"{title} ({len(items)}):", *items]


def _connection_text(conn: ConnectionInfo) -> str:
    """Return where one connection reads its data from, in a few words.

    Returns:
        The text for the connection's kind; empty values are left out.
    """
    if conn.kind == "published":
        name = conn.friendly_name or conn.dbname
        parts = [
            f"published datasource {name}".rstrip(),
            conn.server,
            f"site {conn.site}" if conn.site else "",
        ]
        return ", ".join(p for p in parts if p)
    if conn.kind == "file":
        return f"{conn.cls} {conn.filename}"
    if conn.kind == "database":
        server = (
            f"{conn.server}:{conn.port}" if conn.server and conn.port else conn.server
        )
        return " ".join(p for p in (conn.cls, server, conn.dbname) if p)
    return conn.cls


def _datasource_lines(info: DatasourceInfo) -> list[str]:
    """Return the overview lines of one datasource.

    One connection is shown on the datasource's line; several get an indented line
    each below it.

    Returns:
        The datasource's line, then one line per connection if it has several.
    """
    label = (
        f"{info.caption} ({info.name})"
        if info.caption and info.caption != info.name
        else info.name
    )
    texts = [_connection_text(c) for c in info.connections]
    parts = list(texts) if len(texts) == 1 else []
    if info.extract is False:
        parts.append("extract switched off")
    elif info.extract:
        parts.append("with extract" if texts else "extract only")
    elif not texts:
        parts.append("no connection")
    if n := info.calculated_fields:
        parts.append(f"{n} calculated field" + ("s" if n > 1 else ""))
    nested = ["  " + t for t in texts] if len(texts) > 1 else []
    return [f"{label}: {', '.join(parts)}".rstrip(), *nested]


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
    Each field appears once, by its internal name; a field stored only as a raw connection
    column is shown with the role and type Tableau gives it by default.

    Args:
        params (DatasourceSelector): Contains filepath and optional datasource_name.

    Returns:
        str: Markdown-formatted table of all fields.
    """
    try:
        tree = _parse_workbook(params.filepath)
        ds, ds_caption = _find_datasource(tree, params.datasource_name)

        # Columns with a role come first, so they win over the raw copy of a field.
        fields: dict[str, etree._Element] = {}
        for candidate in _field_candidates(ds):
            if candidate.get("datatype") == "table":
                continue  # the internal table object, not a field
            field = candidate if candidate.get("role") else _field_column(candidate)
            fields.setdefault(_unbracket(field.get("name", "")), field)
        if not fields:
            return f"No columns found in datasource '{ds_caption}'."

        lines = [f"# Fields in '{ds_caption}'\n"]
        lines.append("| # | Name | Data Type | Role | Calculated | Format |")
        lines.append("|---|------|-----------|------|------------|--------|")

        for i, (key, col) in enumerate(fields.items(), 1):
            name = col.get("caption") or key
            dtype = col.get("datatype", "?")
            role = col.get("role", "?")
            has_calc = (
                "Yes"
                if col.get("calculation") is not None
                or col.find("calculation") is not None
                else "No"
            )

            # Tableau writes the default-format attribute with a leading '*';
            # older workbooks may hold <format> children instead.
            default_format = "-"
            fmt = col.get("default-format")
            if fmt:
                default_format = f"`{fmt.removeprefix('*')}`"
            else:
                format_elem = col.find(".//format[@attr='numbers']")
                if format_elem is None:
                    format_elem = col.find(".//format[@attr='format-string']")
                if format_elem is not None:
                    default_format = f"`{format_elem.get('value')}`"

            lines.append(
                f"| {i} | {name} | {dtype} | {role} | {has_calc} | {default_format} |"
            )

        lines.append(f"\n**Total fields:** {len(fields)}")
        return "\n".join(lines)

    except Exception as e:
        return f"Error listing fields: {type(e).__name__}: {e}"


class ModifyConnectionInput(BaseModel):
    """Input for modifying a datasource connection."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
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


def _target_connection(ds: etree._Element) -> etree._Element:
    """Return the connection that tableau_modify_connection edits.

    That is the connection inside the only named connection of a federated datasource,
    else the datasource's own <connection>.

    Raises:
        ValueError: No connection; or several named connections, listing their captions
            (or names).
    """
    ds_caption = ds.get("caption") or ds.get("name", "?")
    conn = ds.find("connection")
    if conn is None:
        raise ValueError(f"No connection element found in datasource '{ds_caption}'.")
    real = _real_connections(ds)
    if len(real) > 1:
        named = [r.getparent() for r in real]
        labels = ", ".join(
            n.get("caption") or n.get("name", "?") for n in named if n is not None
        )
        raise ValueError(
            f"Datasource '{ds_caption}' has several connections: {labels}. "
            "Only a datasource with one connection can be modified."
        )
    return real[0] if real else conn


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
    On a federated datasource the connection inside its only named connection is
    changed; a federated datasource with several named connections is refused.
    The reply names each changed attribute; the user name is never shown, and of an
    absolute path only the file name.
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
        try:
            conn = _target_connection(ds)
        except ValueError as e:
            return f"Error: {e}"

        changes = []
        for attr, value in [
            ("server", params.server),
            ("port", params.port),
            ("dbname", params.dbname),
            ("username", params.username),
            ("filename", params.filename),
        ]:
            if value is not None:
                old, new = (
                    _shown_value(attr, v) if v else "(not set)"
                    for v in (conn.get(attr), value)
                )
                conn.set(attr, value)
                # The user name, and a path that cuts to nothing, are only named.
                changes.append(
                    f"- {attr}: `{old}` → `{new}`"
                    if old and new
                    else f"- {attr} changed"
                )

        if not changes:
            return "No changes specified. Provide at least one of: server, port, dbname, username, filename."

        _store_workbook(params.filepath, tree)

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
    filepath: WorkbookPath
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
    """Save a modified workbook back to disk, atomically.

    The complete new file is written to a temp file next to the workbook, which then
    replaces it, so the workbook is always either the old or the new version. By default
    a timestamped .bak backup of the original is made first. A failed save leaves the
    file unchanged and keeps the edits in memory, so the save can be repeated. If the
    file was changed or removed on disk since it was read, the save is refused and the
    edits are discarded.

    The XML is written in Tableau's own style, with the line endings of the source file.
    Its content is checked against the edited tree before the file is replaced. In a
    .twbx, every entry keeps its order, timestamp, compression and attributes, and the
    archive comment is kept. A save with nothing changed since the read writes nothing
    and makes no backup.

    Args:
        params (SaveWorkbookInput): Contains filepath and create_backup flag.

    Returns:
        str: Confirmation with backup path and save location, or a "No changes" reply.
    """
    try:
        filepath = _check_path(params.filepath)
        written, backup_path = _save_workbook_to_disk(filepath, params.create_backup)
    except ValueError as e:
        return f"Error: {e}"
    except Exception as e:
        return f"Error saving workbook: {type(e).__name__}: {e}"
    if not written:
        return (
            "No changes since the workbook was read: nothing written, no backup made."
        )
    result = f"Workbook saved to `{filepath}`."
    if backup_path:
        result += f"\nBackup created at `{backup_path}`."
    return result


class SetDatasourceCaptionInput(BaseModel):
    """Input for changing a datasource's display name."""

    filepath: WorkbookPath
    datasource_name: str = Field(..., description="Current datasource name or caption")
    new_caption: str = Field(..., description="New display name for the datasource")


@mcp.tool(
    name="tableau_set_datasource_caption",
    description=(
        "Rename a datasource (its caption) and update the references to it in sheets, "
        "dashboards and actions."
    ),
)
async def tableau_set_datasource_caption(params: SetDatasourceCaptionInput) -> str:
    """Rename a datasource and every reference to it.

    References are the <datasource> elements under a <datasources> element in sheets,
    dashboards, actions and shared views. They are matched by internal name, not by
    caption, so a stale caption is repaired too, and references without a caption get
    one. The new caption is stripped and must not be empty, 'Parameters', or the
    caption or internal name of another datasource (any case). All checks run before
    the first change, so a refusal leaves the workbook unchanged.

    Returns:
        One line with the old and new name and the number of references updated, or a
        one-line error message.
    """  # noqa: DOC501  # each ValueError is caught below and becomes the reply
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        new = params.new_caption.strip()
        if not new:
            raise ValueError("The new caption is empty.")
        if new.lower() == "parameters":
            raise ValueError("'Parameters' is reserved for the workbook's parameters.")

        ds, old = _find_datasource(tree, params.datasource_name)

        for other in root.findall("./datasources/datasource"):
            if other is ds:
                continue
            other_caption = other.get("caption") or ""
            other_name = other.get("name", "")
            if new.lower() in (other_caption.lower(), other_name.lower()):
                raise ValueError(
                    f"Datasource '{other_caption or other_name}' already uses the "
                    f"name '{new}'."
                )

        # Story points hold <datasource> elements outside <datasources>, where the
        # schema forbids a caption; <named-connection> is a different tag.
        count = 0
        for elem in root.iterfind(".//datasources/datasource"):
            if elem.get("name") == ds.get("name"):
                elem.set("caption", new)
                count += 1

        _store_workbook(params.filepath, tree)
        return (
            f"Renamed datasource '{old}' → '{new}', {count - 1} references updated. "
            "Call tableau_save_workbook to persist."
        )
    except (ValueError, ToolFailure) as e:
        return f"Error: {e}"
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
