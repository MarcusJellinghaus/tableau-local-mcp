"""Every modifying tool writes XML that Tableau's schema accepts and that holds its change."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.all_cases import CASES
from schema_cases.schema_case import (
    BASE_TWB,
    COPIES_TWB,
    Case,
    parameter_copies,
    run_call,
    start_case,
)

from tableau_local_mcp import state
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

SchemaErrors = Callable[[Path], list[str]]


def test_base_workbook_is_valid(tmp_path: Path, schema_errors: SchemaErrors) -> None:
    path = tmp_path / "base.twb"
    path.write_text(BASE_TWB, encoding="utf-8")
    _parse_workbook(str(path))
    assert schema_errors(path) == []


def test_copies_workbook_is_schema_valid(
    write_twb: Callable[[str], Path], schema_errors: SchemaErrors
) -> None:
    path = write_twb(COPIES_TWB)
    _parse_workbook(str(path))
    assert schema_errors(path) == []


def test_parameter_copies_workbook_is_schema_valid(
    write_twb: Callable[[str], Path], schema_errors: SchemaErrors
) -> None:
    path = write_twb(parameter_copies(BASE_TWB))
    _parse_workbook(str(path))
    assert schema_errors(path) == []


def test_every_modifying_tool_has_a_case(modifying_tools: dict[str, Any]) -> None:
    assert {case.tool.__name__ for case in CASES} == set(modifying_tools)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_modifying_tool_writes_valid_xml(
    case: Case, tmp_path: Path, schema_errors: SchemaErrors
) -> None:
    """The call succeeds, changes the cached XML, the schema accepts it and xpath matches."""
    path = tmp_path / "case.twb"
    filepath = start_case(case, path)
    before = etree.tostring(_parse_workbook(str(path)))

    reply = run_call(case.tool, case.model, {**filepath, **case.args})

    tree = state.context.workbooks[_check_path(str(path))]
    assert etree.tostring(tree) != before, reply
    assert schema_errors(path) == []
    if case.xpath:
        assert tree.xpath(case.xpath), case.xpath
