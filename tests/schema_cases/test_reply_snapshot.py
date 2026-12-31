"""Guard test: the reply of every schema case and every ReplyCase matches a fixed snapshot.

Every case runs on a file named case.twb, so a reply naming the file is the same in every
case. The timestamp in the name of a backup is replaced by "<time>". Regenerate
`reply_snapshot.json`
with `UPDATE_REPLY_SNAPSHOT=1`, review the diff, then rerun without the variable.
"""

import json
import os
import re
from pathlib import Path
from statistics import mean

import pytest
from schema_cases.all_cases import CASES
from schema_cases.reply_cases_calcs import REPLY_CASES_CALCS
from schema_cases.reply_cases_dashboards import REPLY_CASES_DASHBOARDS
from schema_cases.reply_cases_fields import REPLY_CASES_FIELDS
from schema_cases.reply_cases_filters import REPLY_CASES_FILTERS
from schema_cases.reply_cases_format import REPLY_CASES_FORMAT
from schema_cases.reply_cases_marks import REPLY_CASES_MARKS
from schema_cases.reply_cases_sheets import REPLY_CASES_SHEETS
from schema_cases.reply_cases_worksheets import REPLY_CASES_WORKSHEETS
from schema_cases.schema_case import ReplyCase, run_call, start_case

SNAPSHOT = Path(__file__).parents[1] / "reply_snapshot.json"

ZONE_LIST_TOOLS = {"tableau_create_dashboard", "tableau_modify_dashboard_layout"}
# Measured size plus 10%. An issue that adds reply text on purpose raises the limits in its PR.
AVERAGE_LIMIT = 44  # replies of all other tools
LONGEST_LIMIT = 100
ZONE_AVERAGE_LIMIT = 377  # replies of the zone-list tools
ZONE_LONGEST_LIMIT = 605

REPLY_CASES: list[ReplyCase] = [
    *REPLY_CASES_SHEETS,
    *REPLY_CASES_FIELDS,
    *REPLY_CASES_CALCS,
    *REPLY_CASES_WORKSHEETS,
    *REPLY_CASES_MARKS,
    *REPLY_CASES_FORMAT,
    *REPLY_CASES_FILTERS,
    *REPLY_CASES_DASHBOARDS,
]

_TIME = re.compile(r"\d{8}_\d{6}")


def _normalise(reply: str) -> str:
    """Replace a backup's timestamp, eight digits, "_" and six digits, by "<time>"."""
    return _TIME.sub("<time>", reply)


def _replies(tmp_path: Path) -> dict[str, str]:
    """{case id: normalised reply} of every case in CASES and REPLY_CASES."""
    replies: dict[str, str] = {}
    for i, case in enumerate([*CASES, *REPLY_CASES]):
        filepath = start_case(case, tmp_path / str(i) / "case.twb")
        reply = run_call(case.tool, case.model, {**filepath, **case.args})
        replies[case.id] = _normalise(reply)
    return replies


def test_replies_match_snapshot(tmp_path: Path) -> None:
    replies = _replies(tmp_path)
    if os.environ.get("UPDATE_REPLY_SNAPSHOT") == "1":
        SNAPSHOT.write_text(
            json.dumps(replies, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        pytest.fail(
            "Wrote tests/reply_snapshot.json: review the diff, then rerun without UPDATE_REPLY_SNAPSHOT."
        )
    assert replies == json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def _snapshot() -> dict[str, str]:
    """The stored replies, keyed by case id."""
    snapshot: dict[str, str] = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    return snapshot


def test_reply_size_budget() -> None:
    """The CASES replies stay short; the zone-list tools have their own, larger budget."""
    snapshot = _snapshot()
    groups = {
        zone: [
            len(snapshot[case.id])
            for case in CASES
            if (case.tool.__name__ in ZONE_LIST_TOOLS) == zone
        ]
        for zone in (False, True)
    }
    assert mean(groups[False]) <= AVERAGE_LIMIT
    assert max(groups[False]) <= LONGEST_LIMIT
    assert mean(groups[True]) <= ZONE_AVERAGE_LIMIT
    assert max(groups[True]) <= ZONE_LONGEST_LIMIT


def test_no_reply_mentions_saving() -> None:
    """The save reminder lives in the server instructions, never in a reply."""
    for case_id, reply in _snapshot().items():
        for text in ("tableau_save_workbook", "Not saved", "persist"):
            assert text not in reply, (case_id, reply)


def test_case_ids_are_unique() -> None:
    ids = [case.id for case in [*CASES, *REPLY_CASES]]
    assert len(ids) == len(set(ids))


def test_normalise_replaces_backup_time() -> None:
    assert _normalise("Backup: case.twb.20261226_223002.bak") == (
        "Backup: case.twb.<time>.bak"
    )


@pytest.mark.parametrize("case", REPLY_CASES, ids=lambda c: c.id)
def test_reply_case(case: ReplyCase, tmp_path: Path) -> None:
    """The reply holds each expected text and no absent one; the follow-up call succeeds."""
    filepath = start_case(case, tmp_path / "case.twb")
    reply = run_call(case.tool, case.model, {**filepath, **case.args})
    for text in case.expect:
        assert text in reply, reply
    for text in case.absent:
        assert text not in reply, reply
    if case.then is not None:
        tool, model, args = case.then(reply)
        run_call(tool, model, {**filepath, **args})
