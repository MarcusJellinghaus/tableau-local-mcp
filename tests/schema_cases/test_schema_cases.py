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
from tableau_local_mcp.checks.report import compare
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

SchemaErrors = Callable[[Path], list[str]]

# Case id -> the open issue whose bug makes the checker find something after the call.
# The mark applies to this test only. A strict xfail covers the whole test, so it also hides a
# schema or xpath failure of that case: remove the entry as soon as the checker bug is fixed.
CHECKER_BUGS: dict[str, int] = {}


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


def _param(case: Case) -> Any:  # pytest.param's type is private (ParameterSet)
    """Return the case as a pytest parameter, a strict xfail when it is in CHECKER_BUGS."""
    marks = (
        [pytest.mark.xfail(strict=True, reason=f"#{CHECKER_BUGS[case.id]}")]
        if case.id in CHECKER_BUGS
        else []
    )
    return pytest.param(case, id=case.id, marks=marks)


@pytest.mark.parametrize("case", [_param(case) for case in CASES])
def test_modifying_tool_writes_valid_xml(
    case: Case, tmp_path: Path, schema_errors: SchemaErrors
) -> None:
    """The call succeeds, changes the cached XML, the schema accepts it and xpath matches.

    The checker also finds nothing the call added; findings the setup left are ignored.
    """
    path = tmp_path / "case.twb"
    file_path = start_case(case, path)
    tree_before = _parse_workbook(str(path))
    before = etree.tostring(tree_before)
    found_before = check_root(tree_before.getroot())

    reply = run_call(case.tool, case.model, {**file_path, **case.args})

    tree = state.context.workbooks[_check_path(str(path))]
    assert etree.tostring(tree) != before, reply
    assert schema_errors(path) == []
    if case.xpath:
        assert tree.xpath(case.xpath), case.xpath
    new, _ = compare(found_before, check_root(tree.getroot()))
    assert [finding.text for finding in new] == [], (
        f"checker found new findings; reply: {reply}"
    )
