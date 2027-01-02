"""MCP tool that checks a workbook for damage, its unsaved edits included."""

from pathlib import Path

from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.read import package_entries, read_package
from tableau_local_mcp.checks.report import compare, report
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.state import context
from tableau_local_mcp.workbook_io import (
    _check_path,
    _file_stamp,
    _tree_hash,
    _unreadable,
)


class CheckWorkbookInput(ToolInput):
    """Input for check_workbook."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath


NO_COMPARISON = (
    "The file changed or was removed on disk since it was read: no comparison with "
    "it, and a save will be refused."
)


def _promote(found: list[Finding]) -> list[Finding]:
    """Make a file only the server's parser refuses an unreadable file.

    The server's tools can't open such a file, so for them it is unreadable, not a
    warning.

    Returns:
        The findings, each `server-refuses` warning as a problem of kind `unreadable`.
    """
    return [
        Finding("problem", "unreadable", finding.owner, finding.message)
        if finding.kind == "server-refuses"
        else finding
        for finding in found
    ]


def _entries_if_readable(key: str) -> list[str] | None:
    """Return the entry names of the file on disk, for the data-file check.

    Used when the file changed or was removed since it was read: a file that can't be
    opened then counts as missing, so the edits are still checked.

    Returns:
        The names; None for a .twb, or a file that is missing, damaged or unreadable.
    """
    try:
        return package_entries(Path(key))
    except OSError:
        return None


@mcp.tool(
    description=(
        "Check a workbook for damage: schema, names, windows, dashboard items, unknown fields, "
        "missing data files. Checks the unsaved edits if there are any, else the file, "
        "and lists problems the edits caused apart from those already in the file."
    ),
    annotations=tool_labels(
        read_only=True, destructive=False, idempotent=True, title="Check Workbook"
    ),
)
async def check_workbook(params: CheckWorkbookInput) -> str:
    """Check the cached workbook with its unsaved edits, or else the file on disk.

    The cache is read directly and never changed: nothing is parsed into it, and edits
    are kept even when the file changed on disk. The package checks always use the file
    on disk, since a save keeps its other entries. When the file changed or was removed
    while there are edits, only its entry names are read and only the edits are checked.
    A damaged zip or XML is a reported problem, not a failure.

    Args:
        params (CheckWorkbookInput): Contains file_path to the .twb or .twbx file.

    Returns:
        str: The report: the counts, the problems from the unsaved edits apart from
        those already on disk, the warnings, and a note when the file on disk can't be
        compared.

    Raises:
        ToolFailure: If the path is refused, the type is wrong, or the file is missing
            or can't be opened; not when there are edits and the file changed or was
            removed since it was read.
    """
    given = params.file_path
    key = _check_path(given)
    tree = context.workbooks.get(key)
    edited = tree is not None and _tree_hash(tree) != context.disk_state[key][1]
    stamp = _file_stamp(key)
    if tree is not None and edited and stamp != context.disk_state[key][0]:
        memory = check_root(tree.getroot(), _entries_if_readable(key))
        return report(memory, note=NO_COMPARISON)
    if stamp is None:
        raise ToolFailure(f"File not found: {given}")
    try:
        root, entries, file_found = read_package(Path(key))
    except OSError as e:
        failure = _unreadable(given, e)
        raise failure from e
    disk = _promote(file_found) + (
        check_root(root, entries) if root is not None else []
    )
    if tree is None or not edited:
        return report(disk)
    # The package findings are the same for the tree in memory: a save keeps the zip.
    memory = [f for f in file_found if f.kind == "package"] + check_root(
        tree.getroot(), entries
    )
    new, old = compare(disk, memory)
    return report(old, new)
