"""MCP tools that read workbook structure and fields, and change, rename and save workbooks."""

from pathlib import Path

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.datasource_info import (
    ConnectionInfo,
    DatasourceInfo,
    _connection_label,
    _read_datasource,
    _real_connections,
    _shown_value,
)
from tableau_local_mcp.field_columns import _datasource_fields, _field_labels
from tableau_local_mcp.models_common import (
    DatasourceSelector,
    ReadWorkbookInput,
    WorkbookPath,
)
from tableau_local_mcp.replies import _count, _reply
from tableau_local_mcp.reply_stop import _fit, _fit_groups, _matches, _quoted
from tableau_local_mcp.workbook_io import (
    _check_path,
    _parse_workbook,
    _parse_workbook_for_edit,
    _save_workbook_to_disk,
    _store_workbook,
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
    """List the fields of a datasource: an overview, or the details of the fields named.

    Without `name`: the field names grouped by role and data type, calculated fields in
    groups of their own, and one line counting the fields per number format. With `name`:
    each field whose caption or internal name contains it, with its internal name, role,
    data type, whether it is calculated, and its number format. Fields with equal captions
    show their internal names. Each field appears once; a field stored only as a raw
    connection column has the role and type Tableau gives it by default. Formulas are
    listed by tableau_list_calculated_fields.

    Args:
        params (DatasourceSelector): filepath, optional datasource_name and name.

    Returns:
        str: Plain lines; a long reply ends after a complete name with "N of M shown,
        filter by name".
    """
    tree = _parse_workbook(params.filepath)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)

    fields = _datasource_fields(ds)
    if not fields:
        return f"No columns found in datasource '{ds_caption}'."
    labels = _field_labels(fields)

    if params.name:
        needle = params.name
        matches = [
            key
            for key, col in fields.items()
            if _matches(needle, col.get("caption") or key, key)
        ]
        if not matches:
            return f"No field in '{ds_caption}' matches '{needle}'."
        return _fit(
            [_field_details(key, fields[key], labels[key]) for key in matches],
            head=f"{ds_caption}: {len(matches)} of {len(fields)} fields match '{needle}'",
            hint="name",
        )

    groups: dict[str, list[str]] = {}
    formats: dict[str, int] = {}
    for key, col in fields.items():
        calculated = "calculated " if _is_calculated(col) else ""
        group = f"{calculated}{col.get('role', '?')}s, {col.get('datatype', '?')}"
        groups.setdefault(group, []).append(labels[key])
        if fmt := _format_of(col):
            formats[fmt] = formats.get(fmt, 0) + 1

    head = f"{ds_caption}: {len(fields)} fields"
    if formats:
        ranked = sorted(formats.items(), key=lambda item: -item[1])
        head += "\nnumber formats: " + ", ".join(
            f"{_quoted(f)} ({n})" for f, n in ranked
        )
    return _fit_groups(list(groups.items()), head=head, hint="name")


def _format_of(col: etree._Element) -> str:
    """Return the number format of a field.

    Tableau writes the default-format attribute with a leading '*'; older workbooks may
    hold <format> children instead.

    Returns:
        The format without the leading '*', or "" when the field has none.
    """
    fmt = col.get("default-format")
    if fmt:
        return fmt.removeprefix("*")
    format_elem = col.find(".//format[@attr='numbers']")
    if format_elem is None:
        format_elem = col.find(".//format[@attr='format-string']")
    return "" if format_elem is None else format_elem.get("value", "")


def _is_calculated(col: etree._Element) -> bool:
    """Tell whether a field has a calculation (a formula, a bin or a group).

    Returns:
        True for a calculated field.
    """
    return col.get("calculation") is not None or col.find("calculation") is not None


def _field_details(key: str, col: etree._Element, label: str) -> str:
    """Return the details line of one field.

    Returns:
        ``label: internal [name], <calculated >role, datatype<, format F>``.
    """
    calculated = "calculated " if _is_calculated(col) else ""
    parts = [
        f"internal {col.get('name') or f'[{key}]'}",
        f"{calculated}{col.get('role', '?')}",
        col.get("datatype", "?"),
    ]
    if fmt := _format_of(col):
        parts.append(f"format {_quoted(fmt)}")
    return f"{_quoted(label)}: {', '.join(parts)}"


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


def _target_connection(ds: etree._Element) -> etree._Element:
    """Return the connection that tableau_modify_connection edits.

    That is the connection inside the only named connection of a federated datasource,
    else the datasource's own <connection>.

    Raises:
        ToolFailure: If there is no connection, or several named connections; the message
            says why and lists their captions (or names).
    """
    ds_caption = ds.get("caption") or ds.get("name", "?")
    conn = ds.find("connection")
    if conn is None:
        raise ToolFailure(f"No connection element found in datasource '{ds_caption}'.")
    real = _real_connections(ds)
    if len(real) > 1:
        named = [r.getparent() for r in real]
        labels = ", ".join(_connection_label(n) or "?" for n in named if n is not None)
        raise ToolFailure(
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

    Args:
        params (ModifyConnectionInput): Contains filepath, datasource_name, and
            optional server, port, dbname, username, filename fields.

    Returns:
        str: One line naming the datasource and each attribute with its old and new
        value.

    Raises:
        ToolFailure: If no attribute to change is given; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)
    conn = _target_connection(ds)

    changes = []
    for attr, value in [
        ("server", params.server),
        ("port", params.port),
        ("dbname", params.dbname),
        ("username", params.username),
        ("filename", params.filename),
    ]:
        if value is not None:
            changes.append(_connection_change(attr, conn.get(attr), value))
            conn.set(attr, value)

    if not changes:
        raise ToolFailure(
            "No changes specified. Provide at least one of: server, port, dbname, "
            "username, filename."
        )

    _store_workbook(params.filepath, tree)
    return _reply(f"Modified connection of '{ds_caption}': {', '.join(changes)}.")


def _connection_change(attr: str, raw_old: str | None, value: str) -> str:
    """Describe the change of one connection attribute as a reply may show it.

    Values reach the reply only through ``_shown_value``. The user name, a value with
    an embedded secret, and a path that cuts to nothing are only named.

    Returns:
        ``"<attr> '<old>' → '<new>'"``, with ``(not set)`` for a missing or empty
        value, or ``"<attr> changed"``.
    """
    if attr == "username":
        return "username changed"
    old, new = (_shown_value(attr, v) if v else None for v in (raw_old, value))
    if old == "" or new == "":
        return f"{attr} changed"
    old_text, new_text = ("(not set)" if v is None else f"'{v}'" for v in (old, new))
    return f"{attr} {old_text} → {new_text}"


class SaveWorkbookInput(BaseModel):
    """Input for saving a modified workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    create_backup: bool = Field(
        default=True, description="Whether to create a .bak backup before overwriting"
    )


@mcp.tool(
    name="tableau_save_workbook",
    annotations=tool_labels(
        read_only=False,
        destructive=True,
        idempotent=True,
        title="Save Modified Workbook",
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
    and makes no backup. A save that writes also removes Tableau's device and author
    fingerprint.

    Args:
        params (SaveWorkbookInput): Contains filepath and create_backup flag.

    Returns:
        str: One line, with the file name of the backup (it lies next to the
        workbook) and a note when the fingerprint was removed, or a "No changes" reply.
    """
    filepath = _check_path(params.filepath)
    written, backup_path, removed = _save_workbook_to_disk(
        filepath, params.create_backup, params.filepath
    )
    if not written:
        return (
            "No changes since the workbook was read: nothing written, no backup made."
        )
    return _reply(
        "Workbook saved.",
        f"Backup: {Path(backup_path).name}" if backup_path else "",
        "Tableau's fingerprint was removed." if removed else "",
    )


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
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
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
        One line with the old and new name and the number of references updated.

    Raises:
        ToolFailure: If the new caption is empty, reserved or used by another datasource;
            the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    new = params.new_caption.strip()
    if not new:
        raise ToolFailure("The new caption is empty.")
    if new.lower() == "parameters":
        raise ToolFailure("'Parameters' is reserved for the workbook's parameters.")

    ds, old = _find_datasource(tree, params.datasource_name)

    for other in root.findall("./datasources/datasource"):
        if other is ds:
            continue
        other_caption = other.get("caption") or ""
        other_name = other.get("name", "")
        if new.lower() in (other_caption.lower(), other_name.lower()):
            raise ToolFailure(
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
    refs = _count(count - 1, "reference") or "no references"
    return _reply(f"Renamed datasource '{old}' → '{new}', {refs} updated.")
