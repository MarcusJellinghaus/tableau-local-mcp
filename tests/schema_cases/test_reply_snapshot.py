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
