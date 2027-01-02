"""MCP tools that read fields, and change, rename and save workbooks."""

from pathlib import Path

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.datasource_info import (
    _connection_label,
    _real_connections,
    _shown_value,
)
from tableau_local_mcp.describe.datasources import (
    CalcInfo,
    FieldInfo,
    _read_calcs,
    _read_fields,
)
from tableau_local_mcp.describe.field_parts import _detail_lines
from tableau_local_mcp.hierarchy_xml import _hierarchies, _hierarchy_text
from tableau_local_mcp.models_common import DatasourceInput, ToolInput, WorkbookPath
from tableau_local_mcp.replies import _count, _reply
from tableau_local_mcp.reply_stop import _fit, _fit_groups, _matches, _quoted, _wrap
from tableau_local_mcp.workbook_io import (
    _check_path,
    _discard_edits,
    _parse_workbook,
    _parse_workbook_for_edit,
    _save_workbook_to_disk,
    _store_workbook,
)
from tableau_local_mcp.xml_helpers import _find_datasource


class ListFieldsInput(DatasourceInput):
    """Input for listing the fields of a datasource."""

    field_name: str | None = Field(
        default=None,
        description="Show details of the fields whose caption or internal name contains this text",
    )


@mcp.tool(
    annotations=ToolAnnotations(
        title="List Fields in a Datasource",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def list_fields(params: ListFieldsInput) -> str:
    """List the fields of a datasource: an overview, or the details of the fields named.

    Without `field_name`: the field names grouped by role and data type, calculated
    fields in groups of their own, then bins (`<name> (bin of <field>)`) and groups
    (`<name> (group of <field>)`), one line counting the fields per number format and
    one entry with every hierarchy as `<name> (<field> > <field>)`.
    With `field_name`: each field whose caption or internal name contains it, with its
    internal name, role, data type, whether it is calculated and its number format; a
    calculated field adds its full formula, a bin its field and size or size parameter,
    a group its field; and, when set, hidden, folder, hierarchy, description, aliases,
    group members and compute using. Formulas show fields by caption where the caption
    leads back to the field, so they work as input again. Fields with equal captions show
    their internal names. Each field appears once; a field stored only as a raw
    connection column has the role and type Tableau gives it by default.

    Args:
        params (ListFieldsInput): file_path, optional data_source_name and field_name.

    Returns:
        str: Plain lines; a long reply ends after a complete name with "N of M shown,
        filter by field_name".
    """
    tree = _parse_workbook(params.file_path)
    root = tree.getroot()
    ds, ds_caption = _find_datasource(tree, params.data_source_name)

    fields = _read_fields(ds)
    if not fields:
        return f"No columns found in datasource '{ds_caption}'."
    calcs = {c.internal: c for c in _read_calcs(root, ds)}

    if params.field_name:
        needle = params.field_name
        matches = [f for f in fields if _matches(needle, f.caption, f.key)]
        if not matches:
            return f"No field in '{ds_caption}' matches '{needle}'."
        entries = []
        for f in matches:
            lines = [_field_details(f)]
            if calc := calcs.get(f.internal):
                lines.append(_calc_details(calc))
            entries.append("\n".join([*lines, *_detail_lines(root, ds, f.key)]))
        return _fit(
            entries,
            head=f"{ds_caption}: {len(matches)} of {len(fields)} fields match '{needle}'",
            hint="field_name",
        )

    groups: dict[str, list[str]] = {}
    sourced: dict[str, list[str]] = {"bins": [], "groups": []}
    formats: dict[str, int] = {}
    for f in fields:
        calc = calcs.get(f.internal)
        if calc is not None and calc.kind != "calculated":
            sourced[f"{calc.kind}s"].append(f"{f.label} ({calc.kind} of {calc.source})")
        else:
            group = f"{'calculated ' if f.calculated else ''}{f.role}s, {f.datatype}"
            groups.setdefault(group, []).append(f.label)
        if fmt := f.number_format:
            formats[fmt] = formats.get(fmt, 0) + 1
    groups.update({group: names for group, names in sourced.items() if names})

    head = f"{ds_caption}: {len(fields)} fields"
    if formats:
        ranked = sorted(formats.items(), key=lambda item: -item[1])
        head += "\nnumber formats: " + ", ".join(
            f"{_quoted(f)} ({n})" for f, n in ranked
        )
    if hierarchies := _hierarchies(ds):
        labels = {f.key: f.label for f in fields}
        texts = [_hierarchy_text(path, labels) for path in hierarchies]
        head += "\n" + "\n".join(_wrap("hierarchies", texts))
    return _fit_groups(list(groups.items()), head=head, hint="field_name")


def _field_details(field: FieldInfo) -> str:
    """Return the details line of one field.

    Returns:
        ``label: internal [name], <calculated >role, datatype<, format F>``.
    """
    parts = [
        f"internal {field.internal}",
        f"{'calculated ' if field.calculated else ''}{field.role}",
        field.datatype,
    ]
    if fmt := field.number_format:
        parts.append(f"format {_quoted(fmt)}")
    return f"{_quoted(field.label)}: {', '.join(parts)}"


def _calc_details(calc: CalcInfo) -> str:
    """Return what a calculated field, bin or group is made of.

    Returns:
        ``formula: …`` with the full formula, ``bin of F, size S`` or ``group of F``.
    """
    if calc.kind == "calculated":
        return f"formula: {calc.formula}"
    parts = [f"{calc.kind} of {calc.source}"]
    if calc.bin_size:
        parts.append(calc.bin_size)
    return ", ".join(parts)


class ModifyConnectionInput(ToolInput):
    """Input for modifying a datasource connection."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    server: str | None = Field(default=None, description="New server hostname/IP")
    port: str | None = Field(default=None, description="New port number")
    database_name: str | None = Field(default=None, description="New database name")
    username: str | None = Field(default=None, description="New username")
    file_name: str | None = Field(
        default=None,
        description="New file path (for file-based connections like Excel, CSV)",
    )


def _target_connection(ds: etree._Element) -> etree._Element:
    """Return the connection that modify_connection edits.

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
    annotations=ToolAnnotations(
        title="Modify Datasource Connection",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def modify_connection(params: ModifyConnectionInput) -> str:
    """Modify the connection details (server, database, file path, etc.) of a datasource.

    Only the attributes you provide will be changed; others remain untouched.
    On a federated datasource the connection inside its only named connection is
    changed; a federated datasource with several named connections is refused.
    The reply names each changed attribute; the user name is never shown, and of an
    absolute path only the file name.

    Args:
        params (ModifyConnectionInput): Contains file_path, data_source_name, and
            optional server, port, database_name, username, file_name fields.

    Returns:
        str: One line naming the datasource and each attribute with its old and new
        value.

    Raises:
        ToolFailure: If no attribute to change is given; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)
    conn = _target_connection(ds)

    changes = []
    for attr, value in [
        ("server", params.server),
        ("port", params.port),
        ("dbname", params.database_name),
        ("username", params.username),
        ("filename", params.file_name),
    ]:
        if value is not None:
            changes.append(_connection_change(attr, conn.get(attr), value))
            conn.set(attr, value)

    if not changes:
        raise ToolFailure(
            "No changes specified. Provide at least one of: server, port, "
            "database_name, username, file_name."
        )

    _store_workbook(params.file_path, tree)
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


class SaveWorkbookInput(ToolInput):
    """Input for saving a modified workbook."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    create_backup: bool = Field(
        default=True, description="Whether to create a .bak backup before overwriting"
    )
    discard_edits: bool = Field(
        default=False,
        description=(
            "True: drop all edits since the last save instead of saving; the file is "
            "not touched and create_backup is ignored."
        ),
    )


@mcp.tool(
    annotations=tool_labels(
        read_only=False,
        destructive=True,
        idempotent=True,
        title="Save Modified Workbook",
    ),
)
async def save_workbook(params: SaveWorkbookInput) -> str:
    """Save a modified workbook back to disk atomically, or discard its unsaved edits.

    The workbook is replaced as a whole, so it is always either the old or the new
    version; by default a timestamped .bak backup is made first. A failed save keeps the
    edits in memory. If the file was changed or removed on disk since it was read, the
    save is refused and the edits are discarded. Nothing changed: nothing is written.
    A save that writes removes Tableau's device and author fingerprint.

    Args:
        params (SaveWorkbookInput): file_path, create_backup and discard_edits.

    Returns:
        str: One line, with the file name of the backup (it lies next to the
        workbook) and a note when the fingerprint was removed, or a "No changes" reply;
        with discard_edits, whether there were edits to discard.
    """
    filepath = _check_path(params.file_path)
    if params.discard_edits:
        if _discard_edits(filepath):
            return _reply("Discarded all edits since the last save.")
        return "No unsaved edits."
    written, backup_path, removed = _save_workbook_to_disk(
        filepath, params.create_backup, params.file_path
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


class SetDatasourceCaptionInput(ToolInput):
    """Input for changing a datasource's display name."""

    file_path: WorkbookPath
    data_source_name: str = Field(..., description="Current datasource name or caption")
    new_name: str = Field(..., description="New display name for the datasource")


@mcp.tool(
    description=(
        "Rename a datasource (its caption) and update the references to it in sheets, "
        "dashboards and actions."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def modify_data_source(params: SetDatasourceCaptionInput) -> str:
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
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()

    new = params.new_name.strip()
    if not new:
        raise ToolFailure("The new name is empty.")
    if new.lower() == "parameters":
        raise ToolFailure("'Parameters' is reserved for the workbook's parameters.")

    ds, old = _find_datasource(tree, params.data_source_name)

    for other in root.findall("./datasources/datasource"):
        if other is ds:
            continue
        other_caption = other.get("caption") or ""
        other_name = other.get("name", "")
        if new.lower() in (other_caption.lower(), other_name.lower()):
            raise ToolFailure(
                f"Datasource '{other_caption or other_name}' already uses the "
                f"name '{new}'. Choose another name."
            )

    # Story points hold <datasource> elements outside <datasources>, where the
    # schema forbids a caption; <named-connection> is a different tag.
    count = 0
    for elem in root.iterfind(".//datasources/datasource"):
        if elem.get("name") == ds.get("name"):
            elem.set("caption", new)
            count += 1

    _store_workbook(params.file_path, tree)
    refs = _count(count - 1, "reference") or "no references"
    return _reply(f"Renamed datasource '{old}' → '{new}', {refs} updated.")
