"""The command `tableau-local-mcp fingerprint check|strip <files>`: Tableau's fingerprint.

Tableau writes device and author IDs into every saved workbook. `check` names them,
`strip` removes them in place. Output holds names only, never the ID values.

Unlike the MCP server, a command may print to stdout and read and write any path it is
given.
"""

import argparse
import io
import sys
from pathlib import Path

from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.workbook_io import (
    _UNREADABLE,
    find_fingerprints,
    strip_fingerprints,
)

SUFFIXES = (".twb", ".twbx")

# Everything reading or writing one file can raise. An uncaught exception would end
# Python with exit code 1, which reads as "fingerprint found".
_FAILED: tuple[type[Exception], ...] = (*_UNREADABLE, ValueError, EOFError, ToolFailure)


def _reason(error: Exception) -> str:
    """The reason printed for a file that failed, without a resolved or temp path.

    Returns:
        An OSError's `strerror` when it has one, else the error's text, else its class name.
    """
    if isinstance(error, OSError) and error.strerror:
        return error.strerror
    return str(error) or type(error).__name__


def _one(command: str, given: str) -> int:
    """Handle one file; print its findings or its error line, with the path as given.

    Returns:
        2 when the file is missing, a folder, not a .twb or .twbx, can't be read or can't
        be written; else for `check` 1 with a fingerprint and 0 without, for `strip` 0.
    """
    path = Path(given)
    reason = ""
    if not path.exists():
        reason = "no such file"
    elif path.is_dir():
        reason = "is a folder"
    elif path.suffix.lower() not in SUFFIXES:
        reason = "is not a .twb or .twbx"
    if reason:
        print(f"{given}: {reason}", file=sys.stderr)
        return 2
    try:
        if command == "check":
            names = find_fingerprints(path)
            for name in names:
                print(f"{given}: {name}")
            return 1 if names else 0
        removed = strip_fingerprints(path)
    except _FAILED as error:
        print(f"{given}: {_reason(error)}", file=sys.stderr)
        return 2
    if removed:
        print(f"{given}: removed {removed} fingerprint entries")
    return 0


def run(argv: list[str]) -> int:
    """Run `fingerprint check|strip` on every file given; a usage error exits 2 through argparse.

    Returns:
        The highest exit code of the files: 2 before 1 before 0.
    """
    parser = argparse.ArgumentParser(
        prog="tableau-local-mcp fingerprint",
        description=(
            "Find or remove the device and author fingerprint Tableau writes into "
            "saved workbooks (.twb, .twbx). Prints names only, never the ID values."
        ),
    )
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser(
        "check",
        description=(
            "Print one line per fingerprint attribute or manifest entry. Exit code 0: "
            "no fingerprint; 1: a fingerprint found; 2: a usage error or a file that "
            "is missing, a folder, of another type or unreadable."
        ),
    )
    check.add_argument("files", nargs="+", help="The .twb or .twbx files to check.")
    strip = commands.add_parser(
        "strip",
        description=(
            "Remove the fingerprint in place, atomically and without a backup; a clean "
            "file is not written. Exit code 0: done; 2: a usage error or a file that "
            "is missing, a folder, of another type, unreadable or can't be written."
        ),
    )
    strip.add_argument("files", nargs="+", help="The .twb or .twbx files to strip.")
    args = parser.parse_args(argv)
    # Paths may hold any character; a pipe on Windows would otherwise be cp1252, and a
    # path it can't encode would end the run with exit code 1.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    code = 0
    for given in args.files:
        code = max(code, _one(args.command, given))
    return code
