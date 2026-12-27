"""Tests for the overview and the details of tableau_list_parameters."""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from compact_workbook import MEMBERS, build_compact_workbook
from pydantic import ValidationError

from tableau_local_mcp.models_common import ReadWorkbookInput
from tableau_local_mcp.reply_stop import STOP_CHARS, STOP_LINES
from tableau_local_mcp.tools import parameters
from tableau_local_mcp.tools.workbook import tableau_read_workbook_structure

Run = Callable[..., str]

_VALUES = ", ".join(f'"R{i}"' for i in range(MEMBERS))


def _list(run_tool: Run, path: Path, **fields: str) -> str:
    return run_tool(
        parameters.tableau_list_parameters,
        parameters.ListParametersInput,
        filepath=str(path),
        **fields,
    )


def _many_parameters(total: int) -> str:
    columns = "".join(
        f"<column caption='Param {i}' datatype='integer' name='[Parameter {i + 1}]' "
        "param-domain-type='range' role='measure' type='quantitative' value='1'>"
        "<calculation class='tableau' formula='1' />"
        "<range granularity='1' max='9' min='0' /></column>"
        for i in range(total)
    )
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n"
        "<workbook version='26.3' xmlns:user='http://www.tableausoftware.com/xml/user'>"
        "<datasources><datasource hasconnection='false' inline='true' "
        f"name='Parameters' version='26.3'>{columns}</datasource></datasources>"
        "<worksheets /><windows /></workbook>\n"
    )


def test_overview_names_every_parameter(tmp_path: Path, run_tool: Run) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    reply = _list(run_tool, path)

    assert reply.splitlines() == [
        "2 parameters",
        "Bin Size: integer, 10, range 0 to 100 step 1",
        f'Pick Region: string, "R0", list of {MEMBERS} values',
    ], reply


def test_details_show_every_value_and_the_internal_name(
    tmp_path: Path, run_tool: Run
) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    reply = _list(run_tool, path, name="pick")

    assert reply.splitlines() == [
        "1 of 2 parameters match 'pick'",
        'Pick Region: internal [Parameter 2], string, current "R0", domain list',
        f"values ({MEMBERS}): {_VALUES}",
    ], reply


def test_details_of_a_range_parameter(tmp_path: Path, run_tool: Run) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    reply = _list(run_tool, path, name="bin size")

    assert reply.splitlines() == [
        "1 of 2 parameters match 'bin size'",
        "Bin Size: internal [Parameter 1], integer, current 10, domain range, "
        "range 0 to 100, step 1",
    ], reply


def test_name_matches_several_parameters_by_internal_name(
    tmp_path: Path, run_tool: Run
) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    reply = _list(run_tool, path, name="[parameter")

    lines = reply.splitlines()
    assert lines[0] == "2 of 2 parameters match '[parameter'", reply
    assert lines[1].startswith("Bin Size: internal [Parameter 1]"), reply
    assert lines[2].startswith("Pick Region: internal [Parameter 2]"), reply
    assert lines[3] == f"values ({MEMBERS}): {_VALUES}", reply


def test_no_match_is_a_normal_reply(tmp_path: Path, run_tool: Run) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    reply = _list(run_tool, path, name="Nope")

    assert reply == "No parameter matches 'Nope'.", reply


def test_shown_caption_is_accepted_by_modify_parameter(
    tmp_path: Path, run_tool: Run
) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)
    caption = _list(run_tool, path).splitlines()[2].split(": ")[0]

    reply = run_tool(
        parameters.tableau_modify_parameter,
        parameters.ModifyParameterInput,
        filepath=str(path),
        param_name=caption,
        new_value="R3",
    )

    assert reply.startswith("Modified parameter 'Pick Region'"), reply
    assert _list(run_tool, path).splitlines()[2] == (
        f'Pick Region: string, "R3", list of {MEMBERS} values'
    )


def test_many_parameters_end_after_a_complete_line(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    total = 2000
    path = write_twb(_many_parameters(total))

    reply = _list(run_tool, path)

    lines = reply.splitlines()
    assert lines[0] == f"{total} parameters", lines[0]
    match = re.fullmatch(r"(\d+) of (\d+) shown, filter by name", lines[-1])
    assert match, lines[-1]
    assert 0 < int(match[1]) < total, lines[-1]
    assert int(match[2]) == total, lines[-1]
    assert len(lines) - 2 == int(match[1]), lines[-1]
    assert len(reply) <= STOP_CHARS and len(lines) <= STOP_LINES
    assert re.fullmatch(r"Param \d+: integer, 1, range 0 to 9 step 1", lines[-2]), (
        lines[-2]
    )


def test_read_workbook_structure_refuses_name(tmp_path: Path, run_tool: Run) -> None:
    path = build_compact_workbook(tmp_path / "compact.twb", sheets=0)

    with pytest.raises(ValidationError, match="name"):
        run_tool(
            tableau_read_workbook_structure,
            ReadWorkbookInput,
            filepath=str(path),
            name="Bin",
        )
