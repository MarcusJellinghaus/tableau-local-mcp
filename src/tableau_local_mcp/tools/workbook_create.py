"""MCP tool that creates a new workbook from a CSV file."""

import contextlib
import os
from datetime import datetime
from pathlib import Path

from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.csv_workbook import (
    _build_workbook,
    _column_types,
    _extract_entry,
    _inner_name,
    _package_bytes,
    _package_name,
    _read_csv,
    _typed_rows,
)
from tableau_local_mcp.field_columns import _datasource_fields, _field_labels
from tableau_local_mcp.hyper_engine import _extract_bytes
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.reply_stop import _fit_groups
from tableau_local_mcp.twb_writer import workbook_bytes
from tableau_local_mcp.workbook_io import _check_path, _forget_workbook, _unreadable

# The most unrecognised columns the reply's first line names; the rest are counted.
_MAX_NAMED = 10


def _kept_note(unrecognised: list[str]) -> str:
    """Name the columns kept as text, the first `_MAX_NAMED` of them, then count the rest.

    Returns:
        The note, or `""` without such columns.
    """
    if not unrecognised:
        return ""
    names = ", ".join(unrecognised[:_MAX_NAMED])
    more = len(unrecognised) - _MAX_NAMED
    if more > 0:
        names += f" and {more} more"
    return f"Kept as text, number or date format not recognised: {names}."


class CreateWorkbookInput(BaseModel):
    """Input for creating a workbook from a CSV file."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    csv_path: str = Field(
        ...,
        min_length=1,
        description="CSV file to copy into the workbook, relative to the project folder",
    )


def _exists(given: str) -> str:
    """Return the refusal for a target file that exists already."""
    return f"'{given}' exists already: nothing was written. Choose a new name."


def _write_new_file(path: str, given: str, data: bytes) -> None:
    """Write `data` to a new file at `path`; an existing file is never replaced.

    `given` is the path as the caller wrote it; every failure names it. A file this
    call created is deleted again when the write fails, so no partial file remains.

    Raises:
        ToolFailure: If the file exists already, or it can't be created or written.
    """
    created = False
    try:
        with open(path, "xb") as file:
            created = True
            file.write(data)
    except FileExistsError:
        raise ToolFailure(_exists(given)) from None
    except OSError as e:
        if created:
            with contextlib.suppress(OSError):
                os.remove(path)
        reason = e.strerror or type(e).__name__
        raise ToolFailure(f"Could not write '{given}': {reason}") from None


@mcp.tool(
    name="tableau_create_workbook",
    annotations=tool_labels(
        read_only=False,
        destructive=False,
        idempotent=True,
        title="Create Workbook from CSV",
    ),
)
async def tableau_create_workbook(params: CreateWorkbookInput) -> str:
    """Create a new .twbx from one UTF-8 CSV file, with one datasource and an empty Sheet 1.

    The file is written at once and never replaces an existing file. A column is a date
    only for YYYY-MM-DD values, a number only for plain numbers such as 1846.50, else text.

    Returns:
        One line naming the datasource and the sheet, then the fields by role and type.

    Raises:
        ToolFailure: If a path is refused, the target exists, or the CSV file is missing
            or can't be read; nothing is written then.
    """
    target = _check_path(params.filepath, (".twbx",))
    source = _check_path(params.csv_path, (".csv",))
    if os.path.exists(target):
        raise ToolFailure(_exists(params.filepath))
    if not os.path.isfile(source):
        raise ToolFailure(f"File not found: {params.csv_path}")
    # Read once: the bytes that are checked are the bytes that are packed.
    try:
        data = Path(source).read_bytes()
    except OSError as e:
        failure = _unreadable(params.csv_path, e)
        raise failure from None
    separator, header, rows = _read_csv(params.csv_path, data)
    types, unrecognised = _column_types(header, rows)
    typed = _typed_rows(types, rows)
    inner = [_inner_name(h) for h in header]
    hyper = _extract_bytes(params.filepath, inner, types, typed)
    counts = [len({row[i] for row in typed} - {None}) for i in range(len(header))]
    name = _package_name(source)
    caption = Path(source).stem
    tree = _build_workbook(
        caption, name, header, types, separator, counts, datetime.now()
    )
    package = _package_bytes(
        [
            (f"{Path(target).stem}.twb", workbook_bytes(tree, b"")),
            (f"Data/{name}", data),
            (_extract_entry(name), hyper),
        ]
    )
    _write_new_file(target, params.filepath, package)
    # A cached tree with unsaved edits for this path would win over the new file.
    _forget_workbook(target)

    ds = tree.getroot().find("datasources/datasource")
    fields = _datasource_fields(ds) if ds is not None else {}
    labels = _field_labels(fields)
    groups: dict[str, list[str]] = {}
    for key, col in fields.items():
        group = f"{col.get('role', '?')}s, {col.get('datatype', '?')}"
        groups.setdefault(group, []).append(labels[key])
    head = _reply(
        f"Created '{params.filepath}' from '{params.csv_path}': datasource "
        f"'{caption}', sheet 'Sheet 1'.",
        "The CSV was copied into the workbook; later changes to it don't reach it.",
        _kept_note(unrecognised),
    )
    return _fit_groups(
        list(groups.items()), head=f"{head}\n{caption}: {len(fields)} fields", hint=""
    )
