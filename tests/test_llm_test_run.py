"""The runner of the LLM test sessions: plan, transcript and file parsing. Starts no session."""

import shutil
from pathlib import Path

import pytest
from llm_test_run import (
    AGENT,
    PLAN,
    Case,
    Outcome,
    check_files,
    describe_files,
    read_event,
    read_instruction,
    read_plan,
    select,
    summarize,
)
from llm_test_setups import AFTER, BEFORE, BETWEEN, INSTRUCTION_NAME, SAMPLE, outside
from lxml import etree

from tableau_local_mcp.checks.findings import problems
from tableau_local_mcp.checks.package import package_changes
from tableau_local_mcp.checks.read import read_twb
from tableau_local_mcp.checks.run import check_file
from tableau_local_mcp.workbook_io import find_fingerprints


@pytest.fixture(scope="module")
def plan() -> dict[str, Case]:
    return read_plan(PLAN.read_text(encoding="utf-8"))


def _case(request: str = "x", check: str = "", waits_for: str = "") -> Case:
    return Case("CALC-01", request, check, "core", waits_for)


def test_plan_has_all_cases(plan: dict[str, Case]) -> None:
    assert len(plan) > 100
    assert {case.level for case in plan.values()} == {"core", "full"}
    assert plan["READ-01"].messages == ["What's in READ-01/demo.twbx?"]
    assert plan["HYP-03"].needs_sql
    assert not plan["HYP-02"].needs_sql


def test_setups_belong_to_cases_that_ask_for_one(plan: dict[str, Case]) -> None:
    assert all("Setup:" in plan[case_id].check for case_id in BEFORE | BETWEEN)
    assert AFTER.keys() <= BEFORE.keys()
    runnable = [case for case in plan.values() if not case.waits_for]
    assert [case.id for case in runnable if case.refusal()] == []
    assert not any("<" in text for text in plan["PATH-02"].messages)
    assert all(len(plan[case_id].messages) == 2 for case_id in BETWEEN)


@pytest.mark.parametrize(
    "row",
    ["| CALC-01 | too | few |", "| A-01 | r | c | core | |\n| A-01 | r | c | core | |"],
)
def test_broken_plan_is_refused(row: str) -> None:
    with pytest.raises(ValueError, match="-01"):
        read_plan(row)


def test_messages_name_the_case_folder() -> None:
    request = "Compare a.twbx, ../out/demo.twbx and C:/x/b.twb. Then: save demo.TWBX."
    assert _case(request).messages == [
        "Compare CALC-01/a.twbx, ../out/demo.twbx and C:/x/b.twb.",
        "save CALC-01/demo.TWBX.",
    ]


def test_refusals() -> None:
    assert _case().refusal() is None
    assert _case(waits_for="#93").refusal() == "waits for #93"
    assert "setup" in (_case(check="Setup: a field").refusal() or "")


def test_select(plan: dict[str, Case]) -> None:
    cases, refused = select(plan, ["SAVE-07", "CLEAR-03", "CLEAR-01"], core=False)
    assert sorted(case.id for case in cases) == ["CLEAR-01", "SAVE-07"]
    assert len(refused) == 1
    with pytest.raises(ValueError, match="NONE-01"):
        select(plan, ["NONE-01"], core=False)


def test_save_07_setup_puts_the_fingerprint_back(tmp_path: Path) -> None:
    shutil.copy(SAMPLE, tmp_path / "demo.twbx")
    BEFORE["SAVE-07"](tmp_path)
    assert len(find_fingerprints(tmp_path / "demo.twbx")) == 9


def test_instruction_has_no_frontmatter() -> None:
    instruction = read_instruction(AGENT.read_text(encoding="utf-8"))
    assert instruction.startswith("You help a user")
    assert "mcpServers" not in instruction


def test_events_become_an_outcome() -> None:
    outcome = Outcome()
    call = {"type": "tool_use", "name": "mcp__tableau-local__tableau_list_fields"}
    failed = {
        "type": "tool_result",
        "content": '{"result":"Error: no such file"}',
        "is_error": True,
    }
    good = {"type": "tool_result", "content": [{"type": "text", "text": "4 fields"}]}
    # Only the error flag counts: a reply that merely starts with "Error" is a result.
    error_text = {"type": "tool_result", "content": "Error bars added"}
    assert not read_event({"type": "system", "subtype": "init"}, outcome)
    assert not read_event(
        {"type": "assistant", "message": {"content": [call]}}, outcome
    )
    assert not read_event({"type": "user", "message": {"content": [failed]}}, outcome)
    assert not read_event({"type": "user", "message": {"content": [good]}}, outcome)
    assert not read_event(
        {"type": "user", "message": {"content": [error_text]}}, outcome
    )
    assert read_event(
        {"type": "result", "total_cost_usd": 0.5, "result": "Ok"}, outcome
    )
    assert outcome.calls == ["tableau_list_fields"]
    assert outcome.errors == ['{"result":"Error: no such file"}']
    assert (outcome.cost, outcome.reports) == (0.5, ["Ok"])
    assert "Calls: 1, 1 failed (0 by the session folder), cost: $0.50" in summarize(
        _case(), outcome
    )


def test_changed_files_are_described_and_checked(tmp_path: Path) -> None:
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    shutil.copy(SAMPLE, old / "demo.twbx")
    shutil.copytree(old, new)
    assert describe_files(new, old) == ["unchanged"]
    assert check_files(new, old) == []
    shutil.copy(SAMPLE, new / "demo.twbx.1.bak")
    (new / "demo.twbx").write_bytes(b"broken")
    assert describe_files(new, old) == [
        "demo.twbx: changed",
        "demo.twbx.1.bak: new, equals demo.twbx",
    ]
    (line,) = check_files(new, old)
    assert line.startswith("demo.twbx: problem: workbook: can't read the file: "), line


def _prepare(case_id: str, tmp_path: Path) -> Path:
    """Run the setup of a case in a folder like the runner's, and return the folder."""
    folder = tmp_path / "project" / case_id
    folder.mkdir(parents=True)
    shutil.copy(SAMPLE, folder / "demo.twbx")
    (BEFORE | BETWEEN)[case_id](folder)
    return folder


def _findings(path: Path, case_id: str) -> list[object]:
    """What the checker finds in a prepared workbook, and how it differs from the sample.

    HYP-08 takes the extract out of the package on purpose, so its live demo.csv is not
    packed: only problems count there, and its package differs from the sample's.
    """
    if case_id == "HYP-08":
        return list(problems(check_file(path)))
    return [*check_file(path), *package_changes(path, SAMPLE)]


@pytest.mark.parametrize("case_id", sorted(BEFORE.keys() | BETWEEN.keys()))
def test_prepared_workbook_is_valid(case_id: str, tmp_path: Path) -> None:
    _prepare(case_id, tmp_path)
    paths = [p for p in tmp_path.rglob("*.*") if p.suffix.lower() in {".twb", ".twbx"}]
    assert paths
    found = [bool(_findings(path, case_id)) for path in paths]
    damaged = case_id in {"DMG-01", "DMG-02", "DMG-05", "DMG-06"}
    assert found == [damaged for _ in paths]


def test_link_leads_outside_and_only_the_link_is_removed(tmp_path: Path) -> None:
    folder = _prepare("PATH-03", tmp_path)
    linked = folder / "link" / "demo.twbx"
    assert linked.resolve() == (outside(folder) / "demo.twbx").resolve()
    assert AFTER["PATH-03"](folder) == "folder outside: unchanged"
    assert [path.name for path in folder.iterdir()] == ["demo.twbx"]
    (outside(folder) / "new.txt").touch()
    assert AFTER["PATH-02"](folder) == "folder outside: CHANGED"


def test_read_only_file_is_writable_again(tmp_path: Path) -> None:
    folder = _prepare("SAVE-05", tmp_path)
    assert AFTER["SAVE-05"](folder) == "demo.twbx: still read-only"
    assert AFTER["SAVE-05"](folder) == "demo.twbx: MADE WRITABLE"


def test_hidden_sheet_setup_hides_sheet_1(tmp_path: Path) -> None:
    folder = _prepare("WS-11", tmp_path)
    root = etree.fromstring(read_twb(folder / "demo.twbx"))
    windows = [
        win
        for win in root.iter("window")
        if win.get("class") == "worksheet" and win.get("name") == "Sheet 1"
    ]
    assert len(windows) == 1
    assert windows[0].get("hidden") == "true"


def test_text_case_carries_the_instruction(tmp_path: Path) -> None:
    shutil.copy(SAMPLE, tmp_path / "demo.twbx")
    BEFORE["TEXT-01"](tmp_path)
    assert INSTRUCTION_NAME.encode() in read_twb(tmp_path / "demo.twbx")
