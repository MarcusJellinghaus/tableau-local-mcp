"""The command `tableau-local-mcp describe <file>`: a saved workbook as Markdown on stdout.

The file is read as the server reads it, so command and tool describe the same tree.
Nothing of the MCP app or the Hyper API is imported, so the command starts fast.
"""

import argparse
import io
import sys
from pathlib import Path
from typing import NoReturn

from lxml import etree

from tableau_local_mcp.describe.markdown import _describe_markdown
from tableau_local_mcp.twb_writer import xml_parser
from tableau_local_mcp.workbook_io import _UNREADABLE, _read_twb_bytes, _unreadable

SUFFIXES = (".twb", ".twbx")

# What describing a parsed tree can raise for a structure no saved workbook has
_DAMAGED = (AttributeError, IndexError, KeyError, TypeError, ValueError)


class _Parser(argparse.ArgumentParser):
    """An argument parser whose usage error is one line on stderr."""

    def error(self, message: str) -> NoReturn:
        """Print ``<prog>: <message>`` to stderr and exit 2, without the usage line.

        Raises:
            SystemExit: Always, with code 2.
        """
        print(f"{self.prog}: {message}", file=sys.stderr)
        raise SystemExit(2)


def _refusal(path: Path) -> str:
    """Say why a path is not a workbook file to describe.

    Returns:
        The reason, or "" for an existing .twb or .twbx file.
    """
    if not path.exists():
        return "no such file"
    if path.is_dir():
        return "is a folder"
    if path.suffix.lower() not in SUFFIXES:
        return "is not a .twb or .twbx"
    return ""


def run(argv: list[str]) -> int:
    """Describe the file given; a usage error exits 2 through `_Parser.error`.

    Returns:
        0 when the description is written; 2 when the file is missing, a folder, not a
        .twb or .twbx, can't be read or has a structure that can't be described, with
        one line on stderr and nothing on stdout.
    """
    parser = _Parser(
        prog="tableau-local-mcp describe",
        description=(
            "Describe a saved Tableau workbook (.twb, .twbx) as Markdown on stdout. "
            "Exit code 0: success; 2: a usage error or a file that is missing, a "
            "folder, of another type or unreadable."
        ),
    )
    parser.add_argument("file", help="The .twb or .twbx file to describe.")
    args = parser.parse_args(argv)
    given: str = args.file
    path = Path(given)
    reason = _refusal(path)
    if reason:
        print(f"{given}: {reason}", file=sys.stderr)
        return 2
    try:
        data = _read_twb_bytes(str(path))
        root = etree.parse(io.BytesIO(data), xml_parser()).getroot()
    except _UNREADABLE as error:
        print(str(_unreadable(given, error)), file=sys.stderr)
        return 2
    # Built in full first, so that a failure leaves stdout empty. A damaged file
    # exits 2 with one line, not with a traceback and exit code 1.
    try:
        text = _describe_markdown(root, path.name)
    except _DAMAGED as error:
        print(
            f"{given}: unexpected workbook structure ({type(error).__name__})",
            file=sys.stderr,
        )
        return 2
    # UTF-8 with LF on every OS: names may hold any character, and a diff of two
    # descriptions must not depend on where they were written.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stdout.write(text)
    return 0
