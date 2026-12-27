"""Schema findings: severity from `source-build`, a place without positions or lines."""

import copy

import pytest
from check_samples import DS, ROWS, Damage
from lxml import etree

from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.read import read_twb
from tableau_local_mcp.checks.run import check_file, check_root

SOURCE_BUILD = "source-build='2026.3.3 (20263.26.1214.1327)'"
NONSENSE = ("</table>", "<nonsense /></table>")


def _kinds(found: list[Finding], kind: str) -> list[Finding]:
    return [f for f in found if f.kind == kind]


@pytest.mark.parametrize(
    ("source_build", "severity"),
    [
        ("source-build='2026.2.0 (20262.25.1105.0911)'", "problem"),
        ("source-build='2026.1.4 (20261.26.0303.1200)'", "problem"),
        ("source-build='2025.3.0 (20253.25.0815.1650)'", "warning"),
        ("source-build='0.0.0 (0000.0.0.0)'", "warning"),
        ("source-build='unknown'", "problem"),
        ("", "problem"),
    ],
)
def test_schema_severity_follows_source_build(
    damage: Damage, source_build: str, severity: str
) -> None:
    found = _kinds(check_file(damage((SOURCE_BUILD, source_build), NONSENSE)), "schema")
    assert found
    assert {f.severity for f in found} == {severity}


def test_other_findings_stay_problems_under_an_old_release(damage: Damage) -> None:
    path = damage(
        (SOURCE_BUILD, "source-build='2025.3.0 (20253.25.0815.1650)'"),
        (ROWS, f"<rows>[{DS}].[none:Region:nk]</rows>"),
    )
    found = _kinds(check_file(path), "shelf")
    assert found
    assert {f.severity for f in found} == {"problem"}


def test_place_names_the_sheet_and_a_path_without_positions(damage: Damage) -> None:
    root = etree.fromstring(read_twb(damage(NONSENSE)))
    [before] = [f for f in check_root(root) if "'nonsense'" in f.message]
    assert before.owner == "worksheet 'Sheet 1'"
    assert before.message.startswith(
        "/workbook/worksheets/worksheet/table/nonsense: Element 'nonsense'"
    )
    sheets = root.find("worksheets")
    assert sheets is not None
    other = copy.deepcopy(sheets[0])
    other.set("name", "Other")
    table = other.find("table")
    nonsense = other.find("table/nonsense")
    assert table is not None and nonsense is not None
    table.remove(nonsense)
    sheets.insert(0, other)
    after = [f for f in check_root(root) if "'nonsense'" in f.message]
    assert [f.key for f in after] == [before.key]


def test_damage_outside_any_sheet_belongs_to_the_workbook(damage: Damage) -> None:
    path = damage(("<window class='worksheet'", "<window class='sheet'"))
    [found] = _kinds(check_file(path), "schema")
    assert found.owner == "workbook"
    assert found.message.startswith("/workbook/windows/window: ")
