"""The command `tableau-local-mcp check <files>`: check saved workbooks, e.g. in CI.

Unlike the MCP server, a command may print to stdout and read any path it is given.
"""

import argparse
import io
import sys
from pathlib import Path

from .findings import problems
from .report import line
from .run import check_file

SUFFIXES = (".twb", ".twbx")


def _check_one(given: str) -> int:
    """Check one file and print its findings, with the path as given.

    Returns:
        0 when clean or only warnings, 1 with problems, 2 when the file is missing, a
        folder, not a .twb or .twbx, or can't be read.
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
        found = check_file(path)
    except OSError as error:
        print(f"{given}: can't be read: {error}", file=sys.stderr)
        return 2
    for finding in found:
        print(f"{given}: {finding.severity}: {line(finding)}")
    return 1 if problems(found) else 0


def run(argv: list[str]) -> int:
    """Check every file given; a usage error exits 2 through argparse.

    Returns:
        The highest exit code of the files: 2 before 1 before 0.
    """
    parser = argparse.ArgumentParser(
        prog="tableau-local-mcp check",
        description=(
            "Check saved Tableau workbooks (.twb, .twbx) and print one line per "
            "finding. Exit code 0: clean or only warnings; 1: problems; 2: a usage "
            "error or a file that is missing, a folder, of another type or unreadable."
        ),
    )
    parser.add_argument("files", nargs="+", help="The .twb or .twbx files to check.")
    args = parser.parse_args(argv)
    # Sheet names may hold any character; a pipe on Windows would otherwise be cp1252.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    code = 0
    for given in args.files:
        code = max(code, _check_one(given))
    return code
