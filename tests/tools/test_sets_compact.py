"""Tests for the overview and the details of tableau_list_sets."""

import re
from collections.abc import Callable
from pathlib import Path

from compact_workbook import MEMBERS, build_compact_workbook
from set_samples import set_group, union_filter, with_sales

from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.reply_stop import STOP_CHARS, STOP_LINES
from tableau_local_mcp.tools import sets

Run = Callable[..., str]

_BUCKET = set_group(
    "Amount Set",
    "<groupfilter expression='[Amount]' function='bucket'>"
    "<groupfilter expression='100' function='bucket-size' /></groupfilter>",
)


def _list(run_tool: Run, path: Path, **fields: str) -> str:
    return run_tool(
        sets.tableau_list_sets,
        DatasourceSelector,
        filepath=str(path),
        datasource_name="Sales",
        **fields,
    )


def test_overview_names_every_set(tmp_path: Path, run_tool: Run) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    reply = _list(run_tool, path)

    assert reply.splitlines() == [
        "Sales: 2 sets",
        f"Manual Regions: manual, {MEMBERS} members",
        "Top Regions: top 5 of [Region] by SUM([Amount])",
    ], reply


def test_overview_shows_a_bin_set(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    reply = _list(run_tool, write_twb(with_sales(_BUCKET)))

    assert reply.splitlines() == [
        "Sales: 1 sets",
        "Amount Set: bin of [Amount], size 100",
    ], reply


def test_details_of_a_manual_set_show_every_member(
    tmp_path: Path, run_tool: Run
) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    reply = _list(run_tool, path, name="manual")

    members = ", ".join(f"R{i}" for i in range(MEMBERS))
    assert reply.splitlines() == [
        "Sales: 1 of 2 sets match 'manual'",
        f"Manual Regions: manual, {MEMBERS} members",
        "field: [Region]",
        f"members ({MEMBERS}): {members}",
    ], reply


def test_name_matches_several_sets_by_internal_name(
    tmp_path: Path, run_tool: Run
) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    reply = _list(run_tool, path, name="[regions]")

    lines = reply.splitlines()
    assert lines[0] == "Sales: 2 of 2 sets match '[regions]'", reply
    assert lines[1] == f"Manual Regions: manual, {MEMBERS} members", reply
    assert lines[-1] == "Top Regions: top 5 of [Region] by SUM([Amount])", reply


def test_no_match_is_a_normal_reply(tmp_path: Path, run_tool: Run) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    reply = _list(run_tool, path, name="Nope")

    assert reply == "No set in 'Sales' matches 'Nope'.", reply


def test_shown_caption_is_accepted_by_remove_set(tmp_path: Path, run_tool: Run) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)
    caption = _list(run_tool, path).splitlines()[2].split(": ")[0]

    removed = run_tool(
        sets.tableau_remove_set,
        sets.RemoveSetInput,
        filepath=str(path),
        datasource_name="Sales",
        set_name=caption,
    )

    assert removed.startswith("Removed set 'Top Regions'"), removed
    assert _list(run_tool, path).splitlines()[0] == "Sales: 1 sets"


def test_many_sets_end_after_a_complete_line(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    total = 2000
    groups = [set_group(f"Set {i}", union_filter('"East"')) for i in range(total)]
    path = write_twb(with_sales(*groups))

    reply = _list(run_tool, path)

    lines = reply.splitlines()
    assert lines[0] == f"Sales: {total} sets", lines[0]
    match = re.fullmatch(r"(\d+) of (\d+) shown, filter by name", lines[-1])
    assert match, lines[-1]
    assert 0 < int(match[1]) < total, lines[-1]
    assert int(match[2]) == total, lines[-1]
    assert len(lines) - 2 == int(match[1]), lines[-1]
    assert len(reply) <= STOP_CHARS and len(lines) <= STOP_LINES
    assert re.fullmatch(r"Set \d+: manual, 1 member", lines[-2]), lines[-2]
