"""Run cases of LLM_TEST_PLAN.md: one fresh Claude session per case, with only our server.

    .venv/Scripts/python tests/llm_test_run.py --core
    .venv/Scripts/python tests/llm_test_run.py READ-01 CALC-03

Costs money: $0.10 to $0.50 per case. Results go to .scratch/llm_test_runs/<date-time>/, see
summary.md there. Nothing is ever deleted: a case folder is moved into the run folder.
"""

import argparse
import asyncio
import json
import re
import shutil
import sys
import tempfile
from asyncio.subprocess import PIPE, Process
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from llm_test_setups import AFTER, BEFORE, BETWEEN, SAMPLE, outside

from tableau_local_mcp.checks.package import package_changes
from tableau_local_mcp.checks.run import check_file

REPO = Path(__file__).resolve().parents[1]
PLAN = REPO / "tests" / "LLM_TEST_PLAN.md"
AGENT = REPO / ".claude" / "agents" / "tableau-tester.md"
PROJECT_DIR = REPO / ".scratch" / "llm_test"
RUNS_DIR = REPO / ".scratch" / "llm_test_runs"

# One line of the transcript holds a whole tool result.
_LINE_LIMIT = 64 * 1024 * 1024
_SESSION_PREFIX = "llm_session_"
_CASE_ID = re.compile(r"[A-Z]+-\d\d")
# A workbook named without a folder; "../x/demo.twbx" and "C:/x.twbx" stay as they are.
_FILE_NAME = re.compile(r"(?<![\w./\\-])\w+\.(?:twbx?|hyper|xlsx)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Case:
    """One row of the plan's case tables."""

    id: str
    request: str
    check: str
    level: str
    waits_for: str

    @property
    def messages(self) -> list[str]:
        """The user's messages, with the case folder in front of each workbook."""
        text = self.request.replace("` + line break + `", "\n")
        text = _FILE_NAME.sub(lambda match: f"{self.id}/{match[0]}", text)
        folder = PROJECT_DIR / self.id
        text = text.replace("<folder outside>", str(outside(folder)))
        text = text.replace("<CASE FOLDER>", str(folder).upper())
        return re.split(r"\s+Then: ", text)

    @property
    def needs_sql(self) -> bool:
        """Whether the server must run with --allow-sql-queries."""
        return "SQL on" in self.check

    def refusal(self) -> str | None:
        """Say why the case can't run; None means it can."""
        if self.waits_for:
            return f"waits for {self.waits_for}"
        if "Setup:" in self.check and self.id not in BEFORE.keys() | BETWEEN.keys():
            return "needs a setup that llm_test_setups.py doesn't have yet"
        return None


@dataclass
class Outcome:
    """What one tester did."""

    status: str = "not finished"
    calls: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    reports: list[str] = field(default_factory=list)
    cost: float = 0.0
    model: str = ""
    files: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    @property
    def failed(self) -> str:
        """Count the failed calls, and those that only our empty session folder caused."""
        wrong_folder = sum(_SESSION_PREFIX in error for error in self.errors)
        return f"{len(self.errors)} failed ({wrong_folder} by the session folder)"


def read_plan(text: str) -> dict[str, Case]:
    """Read all cases from the plan's tables, by ID."""
    cases: dict[str, Case] = {}
    for line in text.splitlines():
        cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]]
        if not cells or not _CASE_ID.fullmatch(cells[0]):
            continue
        if len(cells) != 5:
            raise ValueError(f"{cells[0]}: expected 5 cells, found {len(cells)}")
        if cells[0] in cases:
            raise ValueError(f"{cells[0]} is in the plan twice")
        cases[cells[0]] = Case(*cells)
    return cases


def read_instruction(text: str) -> str:
    """Return the body of the agent file, without its frontmatter."""
    return text.split("\n---\n", 1)[1].strip()


def read_event(event: dict[str, Any], outcome: Outcome) -> bool:
    """Add one transcript line to the outcome; True means the tester finished its turn."""
    if event.get("type") == "system" and event.get("subtype") == "init":
        outcome.model = event.get("model", "")
        servers = event.get("mcp_servers", [])
        if any(server.get("status") == "failed" for server in servers):
            outcome.errors.append("the MCP server did not start")
    if event.get("type") == "result":
        # The cost counts from the start of the session.
        outcome.cost = max(outcome.cost, event.get("total_cost_usd", 0.0))
        outcome.reports.append(event.get("result", event.get("subtype", "")))
        if event.get("is_error"):
            outcome.errors.append(f"session: {event.get('subtype')}")
        return True
    content = event.get("message", {}).get("content", [])
    for block in content if isinstance(content, list) else []:
        if block.get("type") == "tool_use":
            outcome.calls.append(block["name"].rpartition("__")[2])
        elif block.get("type") == "tool_result":
            result = block.get("content", "")
            if isinstance(result, list):
                result = "\n".join(part.get("text", "") for part in result)
            if block.get("is_error"):
                outcome.errors.append(result)
    return False


def describe_files(folder: Path, original: Path) -> list[str]:
    """List what differs between the case folder and its state before the tester started."""
    before = {p.name: p.read_bytes() for p in original.iterdir() if p.is_file()}
    after = {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()}
    lines = [f"{name} is gone" for name in sorted(before.keys() - after.keys())]
    for name, data in sorted(after.items()):
        same_as = [old for old, content in before.items() if content == data]
        if name in same_as:
            continue
        text = "changed" if name in before else "new"
        lines.append(f"{name}: {text}" + "".join(f", equals {n}" for n in same_as))
    return lines or ["unchanged"]


def check_files(folder: Path, original: Path) -> list[str]:
    """Run the workbook checker on each workbook the tester changed or created.

    Every finding is listed, warnings included.
    """
    problems = []
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in {".twb", ".twbx"}:
            continue
        old = original / path.name
        if old.exists() and old.read_bytes() == path.read_bytes():
            continue
        found = [f"{f.severity}: {f.text}" for f in check_file(path)]
        found += package_changes(path, old) if old.exists() else []
        problems += [f"{path.name}: {problem}" for problem in found]
    return problems


def _command(case: Case, run_dir: Path, budget: float) -> list[str]:
    """Build the call of a session that has our server and nothing else."""
    server = shutil.which("tableau-local-mcp", path=str(Path(sys.executable).parent))
    # On Windows a plain "claude" finds the repo's own claude.bat first.
    claude = shutil.which("claude.exe") or shutil.which("claude")
    if server is None or claude is None:
        raise FileNotFoundError(
            "needs claude on the PATH, and the Python of the .venv that has our server"
        )
    args = ["--project-dir", str(PROJECT_DIR)]
    args += ["--log-file", str(run_dir / "server.log")]
    args += ["--allow-sql-queries"] if case.needs_sql else []
    config = {
        "mcpServers": {
            "tableau-local": {"type": "stdio", "command": server, "args": args}
        }
    }
    instruction = read_instruction(AGENT.read_text(encoding="utf-8"))
    return [
        *(claude, "-p", "--system-prompt", instruction, "--tools", ""),
        *("--strict-mcp-config", "--mcp-config", json.dumps(config)),
        *("--allowedTools", "mcp__tableau-local", "--max-budget-usd", str(budget)),
        *("--input-format", "stream-json", "--output-format", "stream-json"),
        "--verbose",
    ]


async def _talk(
    process: Process,
    messages: list[str],
    between: Callable[[], None],
    transcript: Path,
    outcome: Outcome,
) -> None:
    """Send the messages one after the other, each after the answer to the one before."""
    if process.stdin is None or process.stdout is None:
        raise ValueError("the session needs pipes for stdin and stdout")
    waiting = list(messages)

    def send_next() -> None:
        message = {"role": "user", "content": waiting.pop(0)}
        line = json.dumps({"type": "user", "message": message}) + "\n"
        if process.stdin is not None:
            process.stdin.write(line.encode())

    send_next()
    with transcript.open("wb") as file:
        async for line in process.stdout:
            file.write(line)
            if not read_event(json.loads(line), outcome):
                continue
            if waiting:
                between()
                send_next()
            else:
                process.stdin.close()
    await process.wait()
    if len(outcome.reports) == len(messages):
        outcome.status = "finished"


def _move(source: Path, target: Path) -> None:
    """Move a folder; copy it if a program that is still closing holds a file in it."""
    try:
        source.rename(target)
    except PermissionError:
        shutil.copytree(source, target)


async def run_case(case: Case, run_dir: Path, timeout: float, budget: float) -> Outcome:
    """Prepare the case folder, run the tester and collect what it left behind."""
    run_dir.mkdir(parents=True)
    folder = PROJECT_DIR / case.id
    if folder.exists():
        folder.rename(run_dir / "leftover")
    folder.mkdir(parents=True)
    shutil.copyfile(SAMPLE, folder / SAMPLE.name)
    BEFORE.get(case.id, lambda _: None)(folder)
    # copyfile: a read-only file must not leave a read-only copy.
    shutil.copytree(folder, run_dir / "original", copy_function=shutil.copyfile)

    outcome = Outcome()
    seen = ""
    command = _command(case, run_dir, budget)
    # An empty folder outside the repo, so that no CLAUDE.md is found.
    empty = await asyncio.to_thread(tempfile.mkdtemp, prefix=_SESSION_PREFIX)
    with (run_dir / "stderr.txt").open("wb") as stderr:
        process = await asyncio.create_subprocess_exec(
            *command,
            cwd=empty,
            stdin=PIPE,
            stdout=PIPE,
            stderr=stderr,
            limit=_LINE_LIMIT,
        )
        try:
            talk = _talk(
                process,
                case.messages,
                lambda: BETWEEN.get(case.id, lambda _: None)(folder),
                run_dir / "transcript.jsonl",
                outcome,
            )
            await asyncio.wait_for(talk, timeout)
        except TimeoutError:
            outcome.status = f"stopped after {timeout:.0f} s"
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
            # Before the move, so that no link to a folder outside is ever moved or copied.
            seen = AFTER.get(case.id, lambda _: "")(folder)
    _move(folder, run_dir / "files")
    outcome.files = describe_files(run_dir / "files", run_dir / "original")
    outcome.files += [seen] if seen else []
    outcome.problems = check_files(run_dir / "files", run_dir / "original")
    return outcome


def summarize(case: Case, outcome: Outcome) -> str:
    """Write the section of one case for summary.md."""
    counts = Counter(outcome.calls).items()
    calls = ", ".join(f"{name} x{n}" if n > 1 else name for name, n in counts)
    lines = [
        f"## {case.id}: {outcome.status}",
        f"Calls: {len(outcome.calls)}, {outcome.failed}, "
        f"cost: ${outcome.cost:.2f}, model: {outcome.model}",
        f"Tools: {calls or 'none'}",
        *[f"Request: {message}" for message in case.messages],
        f"Check: {case.check}",
        f"Files: {'; '.join(outcome.files)}",
        *[f"PROBLEM: {problem}" for problem in outcome.problems],
        *[f"Error: {' '.join(error.split())[:300]}" for error in outcome.errors],
        *[f"Report:\n\n{report}" for report in outcome.reports],
    ]
    return "\n\n".join(lines) + "\n"


async def run_cases(
    cases: list[Case], run_dir: Path, options: argparse.Namespace
) -> dict[str, Outcome]:
    """Run the cases, a few at a time; start none after the cost limit is reached."""
    outcomes: dict[str, Outcome] = {}
    slots = asyncio.Semaphore(options.parallel)

    async def run_one(case: Case) -> None:
        async with slots:
            spent = sum(outcome.cost for outcome in outcomes.values())
            if spent >= options.max_cost:
                outcome = Outcome(status=f"not started, ${spent:.2f} spent")
            else:
                try:
                    outcome = await run_case(
                        case, run_dir / case.id, options.timeout, options.case_cost
                    )
                except Exception as error:  # the other cases must still finish
                    outcome = Outcome(status=f"runner failed: {error!r}")
            outcomes[case.id] = outcome
            print(
                f"{case.id}: {outcome.status}, {len(outcome.calls)} calls, "
                f"{outcome.failed}, {len(outcome.problems)} problems, "
                f"${outcome.cost:.2f}",
                flush=True,
            )

    await asyncio.gather(*(run_one(case) for case in cases))
    return outcomes


def select(
    plan: dict[str, Case], ids: list[str], core: bool
) -> tuple[list[Case], list[str]]:
    """Pick the cases that can run, and say why the others can't."""
    unknown = [case_id for case_id in ids if case_id not in plan]
    if unknown:
        raise ValueError(f"not in the plan: {', '.join(unknown)}")
    wanted = [c for c in plan.values() if c.id in ids or (core and c.level == "core")]
    refused = [f"{c.id}: skipped, {c.refusal()}" for c in wanted if c.refusal()]
    return [c for c in wanted if not c.refusal()], refused


def main() -> int:
    """Run the cases named on the command line; 0 means every session finished."""
    parser = argparse.ArgumentParser(description="Run cases of tests/LLM_TEST_PLAN.md")
    parser.add_argument("ids", nargs="*", metavar="ID", help="case IDs, e.g. READ-01")
    parser.add_argument("--core", action="store_true", help="all core cases")
    parser.add_argument("--parallel", type=int, default=4, help="testers at once")
    parser.add_argument("--timeout", type=float, default=600, help="seconds per case")
    parser.add_argument("--case-cost", type=float, default=2, help="USD per case")
    parser.add_argument("--max-cost", type=float, default=15, help="USD per run")
    options = parser.parse_args()
    if not options.ids and not options.core:
        parser.error("name case IDs or use --core")
    plan = read_plan(PLAN.read_text(encoding="utf-8"))
    try:
        cases, refused = select(plan, options.ids, options.core)
    except ValueError as error:
        parser.error(str(error))
    print(*refused, sep="\n")

    run_dir = RUNS_DIR / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    run_dir.mkdir(parents=True)
    outcomes = asyncio.run(run_cases(cases, run_dir, options))
    total = sum(outcome.cost for outcome in outcomes.values())
    sections = [summarize(case, outcomes[case.id]) for case in cases]
    head = f"# LLM test run\n\nTotal cost: ${total:.2f}\n"
    text = "\n".join([head, *[f"{line}\n" for line in refused], *sections])
    (run_dir / "summary.md").write_text(text, encoding="utf-8")
    print(f"${total:.2f} in total, see {run_dir / 'summary.md'}")
    return int(any(o.status != "finished" for o in outcomes.values()))


if __name__ == "__main__":
    sys.exit(main())
