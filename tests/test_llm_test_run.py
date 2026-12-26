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
from llm_test_setups import BEFORE, BETWEEN, INSTRUCTION_NAME, SAMPLE
from workbook_check import check_workbook, read_twb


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
    cases, refused = select(plan, ["WS-01", "READ-02", "CLEAR-01"], core=False)
    assert [case.id for case in cases] == ["CLEAR-01"]
    assert len(refused) == 2
    with pytest.raises(ValueError, match="NONE-01"):
        select(plan, ["NONE-01"], core=False)


def test_instruction_has_no_frontmatter() -> None:
    instruction = read_instruction(AGENT.read_text(encoding="utf-8"))
    assert instruction.startswith("You help a user")
    assert "mcpServers" not in instruction


def test_events_become_an_outcome() -> None:
    outcome = Outcome()
    call = {"type": "tool_use", "name": "mcp__tableau-local__tableau_list_fields"}
    failed = {"type": "tool_result", "content": '{"result":"Error: no such file"}'}
    good = {"type": "tool_result", "content": [{"type": "text", "text": "4 fields"}]}
    assert not read_event({"type": "system", "subtype": "init"}, outcome)
    assert not read_event(
        {"type": "assistant", "message": {"content": [call]}}, outcome
    )
    assert not read_event({"type": "user", "message": {"content": [failed]}}, outcome)
    assert not read_event({"type": "user", "message": {"content": [good]}}, outcome)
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
    assert "BadZipFile" in check_files(new, old)[0]


@pytest.mark.parametrize("case_id", sorted((BEFORE | BETWEEN).keys() - {"DMG-01"}))
def test_prepared_workbook_is_valid(case_id: str, tmp_path: Path) -> None:
    folder = tmp_path / "project" / case_id
    folder.mkdir(parents=True)
    shutil.copy(SAMPLE, folder / "demo.twbx")
    (BEFORE | BETWEEN)[case_id](folder)
    paths = [p for p in tmp_path.rglob("demo.*") if p.is_file()]
    assert paths
    assert [check_workbook(path, SAMPLE) for path in paths] == [[] for _ in paths]


def test_text_case_carries_the_instruction(tmp_path: Path) -> None:
    shutil.copy(SAMPLE, tmp_path / "demo.twbx")
    BEFORE["TEXT-01"](tmp_path)
    assert INSTRUCTION_NAME.encode() in read_twb(tmp_path / "demo.twbx")
