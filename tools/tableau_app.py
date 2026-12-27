"""Open a workbook in Tableau Public on macOS, one at a time, and read Tableau's log.

    .venv/bin/python tools/tableau_app.py status
    .venv/bin/python tools/tableau_app.py open <workbook>
    .venv/bin/python tools/tableau_app.py errors [--grep REGEX] [--last N]

For the UI tests in tests/LLM_TEST_PLAN.md. There is no command to close Tableau: quit it
through its own menu, so that it can ask about unsaved work.
"""

import argparse
import asyncio
import json
import re
import sys
from asyncio.subprocess import PIPE, STDOUT
from pathlib import Path

APPS_DIR = Path("/Applications")
LOGS_DIR = Path.home() / "Documents" / "My Tableau Repository" / "Logs"
_MAIN_PROCESS = r"Tableau Public.*\.app/Contents/MacOS/Tableau Public"
_MAX_TEXT = 600


async def _run(*command: str) -> tuple[int, str]:
    """Return the exit code and the output of a command."""
    process = await asyncio.create_subprocess_exec(*command, stdout=PIPE, stderr=STDOUT)
    output, _ = await process.communicate()
    return process.returncode or 0, output.decode(errors="replace").strip()


def running() -> list[str]:
    """Return the process IDs of the running Tableau Public copies."""
    _, output = asyncio.run(_run("/usr/bin/pgrep", "-f", _MAIN_PROCESS))
    return output.split()


def find_app(folder: Path) -> Path:
    """Return the installed Tableau Public; its name differs per install.

    Raises:
        FileNotFoundError: If the folder has no Tableau Public.
    """
    apps = sorted(folder.glob("Tableau Public*.app"))
    if not apps:
        raise FileNotFoundError(f"no Tableau Public in {folder}")
    return apps[-1]


def open_workbook(workbook: Path) -> str:
    """Open a workbook in the background.

    Tableau starts a new copy per file, and computer use reaches only the first one, so
    this refuses while a copy is running.

    Returns:
        Why it didn't work; empty if it did.
    """
    if not workbook.is_file():
        return f"no such file: {workbook}"
    if pids := running():
        return f"Tableau is still running (process {', '.join(pids)}): quit it first"
    app = find_app(APPS_DIR)
    code, output = asyncio.run(
        _run("/usr/bin/open", "-g", "-a", str(app), str(workbook.resolve()))
    )
    return output or f"open failed with code {code}" if code else ""


def read_log(text: str, pattern: str | None) -> list[str]:
    """Return the log entries that match the pattern; without one, the errors."""
    found = []
    for line in text.splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(entry, dict):
            continue
        if pattern is None:
            wanted = entry.get("sev") in {"error", "fatal"}
        else:
            wanted = re.search(pattern, line, re.IGNORECASE) is not None
        if wanted:
            value = entry.get("v")
            content = value if isinstance(value, str) else json.dumps(value)
            found.append(
                f"{entry.get('ts')} {entry.get('sev')} {entry.get('k')}: "
                f"{content[:_MAX_TEXT]}"
            )
    return found


def newest_log(folder: Path) -> Path:
    """Return the log file that Tableau wrote to last.

    Raises:
        FileNotFoundError: If the folder has no log.
    """
    logs = sorted(folder.glob("log*.txt"), key=lambda path: path.stat().st_mtime)
    if not logs:
        raise FileNotFoundError(f"no log*.txt in {folder}")
    return logs[-1]


def main() -> int:
    """Run the command given on the command line.

    Returns:
        The exit code; 0 means it worked.
    """
    parser = argparse.ArgumentParser(description="Tableau Public for the UI tests")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="say whether Tableau is running")
    opening = commands.add_parser("open", help="open a workbook in the background")
    opening.add_argument("workbook", type=Path)
    errors = commands.add_parser("errors", help="show errors from the newest log")
    errors.add_argument("--grep", metavar="REGEX", help="show matching entries instead")
    errors.add_argument("--last", type=int, default=15, help="number of entries")
    options = parser.parse_args()

    if options.command == "status":
        pids = running()
        print(f"running: process {', '.join(pids)}" if pids else "not running")
        return 0
    try:
        if options.command == "open":
            problem = open_workbook(options.workbook)
            print(problem or f"opened {options.workbook}")
            return int(bool(problem))
        log = newest_log(LOGS_DIR)
        entries = read_log(
            log.read_text(encoding="utf-8", errors="replace"), options.grep
        )
    except FileNotFoundError as error:
        print(error)
        return 1
    print(f"{log.name}: {len(entries)} entries", *entries[-options.last :], sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
