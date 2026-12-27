"""Tests for the stopping point of tableau_get_field_dependencies."""

import re
from collections.abc import Callable
from pathlib import Path

from tableau_local_mcp.reply_stop import STOP_CHARS
from tableau_local_mcp.tools import field_dependencies


def _run(run_tool: Callable[..., str], path: Path, field: str) -> str:
    return run_tool(
        field_dependencies.tableau_get_field_dependencies,
        field_dependencies.FieldDependenciesInput,
        filepath=str(path),
        field_name=field,
    )


def _sheet_name(ds: int, sheet: int) -> str:
    return f"Sheet {ds:02d}-{sheet:03d} with a long name to fill the reply"


def _sheet(ds: int, sheet: int) -> str:
    name = f"federated.ds{ds:02d}"
    return (
        f"<worksheet name='{_sheet_name(ds, sheet)}'><table><view><datasources>"
        f"<datasource name='{name}' /></datasources></view>"
        f"<rows>[{name}].[sum:Amount:qk]</rows></table></worksheet>"
    )


def _book(datasources: int, sheets: int) -> str:
    sources = "".join(
        f"<datasource caption='Ds{n:02d}' name='federated.ds{n:02d}'>"
        "<column caption='Amount' datatype='real' name='[Amount]' role='measure' "
        "type='quantitative' /></datasource>"
        for n in range(datasources)
    )
    worksheets = "".join(
        _sheet(ds, sheet) for ds in range(datasources) for sheet in range(sheets)
    )
    return (
        "<?xml version='1.0' encoding='utf-8'?><workbook version='18.1'>"
        f"<datasources>{sources}</datasources>"
        f"<worksheets>{worksheets}</worksheets></workbook>"
    )


def _block(ds: int, sheets: int) -> str:
    names = ", ".join(_sheet_name(ds, sheet) for sheet in range(sheets))
    return (
        f"Amount [Amount] in Ds{ds:02d}: used in {sheets} places\n"
        f"rows ({sheets} sheets): {names}"
    )


def test_long_reply_ends_after_a_complete_datasource(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    count, sheets = 12, 40
    path = write_twb(_book(count, sheets))

    reply = _run(run_tool, path, "Amount")

    *blocks, stop = reply.split("\n\n")
    match = re.fullmatch(r"(\d+) of (\d+) shown, filter by datasource_name", stop)
    assert match, stop
    assert 0 < int(match[1]) == len(blocks) < count, stop
    assert int(match[2]) == count, stop
    for n, block in enumerate(blocks):
        assert block == _block(n, sheets), block
    assert len(reply) <= STOP_CHARS, len(reply)


def test_single_long_block_is_shown_whole(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    sheets = 500
    path = write_twb(_book(1, sheets))

    reply = _run(run_tool, path, "Amount")

    assert len(reply) > STOP_CHARS, len(reply)
    assert reply == _block(0, sheets), reply[-200:]
