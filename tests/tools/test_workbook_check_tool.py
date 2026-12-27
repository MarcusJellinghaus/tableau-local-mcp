"""Tests for tableau_check_workbook: the file, the unsaved edits, and both compared."""

import os
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest
from check_samples import DS, Damage, sample_xml, write_sample
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.checks.report import CLEAN
from tableau_local_mcp.models_common import ReadWorkbookInput
from tableau_local_mcp.tools import workbook_check
from tableau_local_mcp.tools.workbook_check import (
    NO_COMPARISON,
    tableau_check_workbook,
)
from tableau_local_mcp.workbook_io import (
    _check_path,
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)

RunTool = Callable[..., str]
GONE = "uses unknown field [Gone] (field 'A')"
ALSO_GONE = "uses unknown field [Also Gone] (field 'B')"
TWO_TWB = "the package must hold one .twb"
# Over libxml2's 10,000,000-character limit; built here, never committed
BIG = "x" * 10_000_001
THUMBNAIL = "<thumbnail height='248' name='Sheet 1' width='288'>"


def _check(run_tool: RunTool, path: Path | str) -> str:
    return run_tool(tableau_check_workbook, ReadWorkbookInput, filepath=str(path))


def _column(caption: str, formula: str) -> str:
    return (
        f"<column caption='{caption}' datatype='real' name='[Calculation_{caption}]'"
        " role='measure' type='quantitative'><calculation class='tableau'"
        f" formula='{formula}' /></column>"
    )


def _broken(damage: Damage) -> Path:
    """The sample with field 'A', whose formula uses an unknown field, on disk."""
    return damage(("<extract count", f"{_column('A', 'SUM([Gone])')}<extract count"))


def _datasource(root: etree._Element) -> etree._Element:
    datasource = root.find(f"./datasources/datasource[@name='{DS}']")
    assert datasource is not None
    return datasource


def _add_column(caption: str, formula: str) -> Callable[[etree._Element], None]:
    """An edit that adds a calculated field before the datasource's extract."""

    def _change(root: etree._Element) -> None:
        extract = _datasource(root).find("extract")
        assert extract is not None
        extract.addprevious(etree.fromstring(_column(caption, formula)))

    return _change


def _edit(path: Path, change: Callable[[etree._Element], None]) -> None:
    """Change the workbook in memory, as a modifying tool does, without saving."""
    tree = _parse_workbook_for_edit(str(path))
    change(tree.getroot())
    _store_workbook(str(path), tree)


def _section(reply: str, heading: str) -> list[str]:
    """Return the lines of a section of the reply; empty when it has none."""
    lines = reply.splitlines()
    if heading not in lines:
        return []
    rest = lines[lines.index(heading) + 1 :]
    section = []
    for text in rest:
        if not text.startswith("- "):
            break
        section.append(text[2:])
    return section


def _has(lines: list[str], text: str) -> bool:
    return any(text in line for line in lines)


def _cached(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


def test_sample_is_clean(damage: Damage, run_tool: RunTool) -> None:
    assert _check(run_tool, damage()) == CLEAN


def test_prepared_dashboard_is_clean(damage_rich: Damage, run_tool: RunTool) -> None:
    assert _check(run_tool, damage_rich()) == CLEAN


def test_problem_on_disk_without_edits(damage: Damage, run_tool: RunTool) -> None:
    reply = _check(run_tool, _broken(damage))
    assert reply.splitlines()[0] == "1 problem, 0 warnings."
    assert _has(_section(reply, "Problems:"), GONE)
    assert "tableau_modify_calculated_field" in reply


def test_problem_only_in_memory(damage: Damage, run_tool: RunTool) -> None:
    path = damage()
    _edit(path, _add_column("A", "SUM([Gone])"))
    reply = _check(run_tool, path)
    assert _has(_section(reply, "From the unsaved edits:"), GONE)
    assert _section(reply, "Already in the file on disk:") == []


def test_problem_fixed_by_the_edits_is_not_listed(
    damage: Damage, run_tool: RunTool
) -> None:
    path = _broken(damage)

    def _fix(root: etree._Element) -> None:
        calculation = _datasource(root).find(
            "column[@name='[Calculation_A]']/calculation"
        )
        assert calculation is not None
        calculation.set("formula", "1")

    _edit(path, _fix)
    assert _check(run_tool, path) == CLEAN


def test_problems_in_memory_and_on_disk(damage: Damage, run_tool: RunTool) -> None:
    path = _broken(damage)
    _edit(path, _add_column("B", "SUM([Also Gone])"))
    reply = _check(run_tool, path)
    assert reply.splitlines()[0] == "2 problems, 0 warnings."
    new = _section(reply, "From the unsaved edits:")
    old = _section(reply, "Already in the file on disk:")
    assert _has(new, ALSO_GONE)
    assert not _has(new, GONE)
    assert _has(old, GONE)
    assert not _has(old, ALSO_GONE)


def test_file_changed_on_disk_checks_memory_and_keeps_edits(
    damage: Damage, run_tool: RunTool
) -> None:
    path = damage()
    _edit(path, _add_column("A", "SUM([Gone])"))
    before = _cached(path)
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10**9))
    reply = _check(run_tool, path)
    assert _has(_section(reply, "Problems:"), GONE)
    assert reply.splitlines()[-1] == NO_COMPARISON
    assert _cached(path) == before


def test_file_removed_from_disk_checks_memory_and_keeps_edits(
    damage: Damage, run_tool: RunTool
) -> None:
    path = damage()
    _edit(path, _add_column("A", "SUM([Gone])"))
    before = _cached(path)
    path.unlink()
    reply = _check(run_tool, path)
    assert _has(_section(reply, "Problems:"), GONE)
    assert reply.splitlines()[-1] == NO_COMPARISON
    assert _cached(path) == before


def test_file_changed_and_unreadable_checks_memory_and_keeps_edits(
    damage: Damage, run_tool: RunTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = damage()
    _edit(path, _add_column("A", "SUM([Gone])"))
    before = _cached(path)
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10**9))

    def _locked(_: Path) -> None:
        raise PermissionError("locked")

    def _no_full_check(_: Path) -> None:
        raise AssertionError("the changed file was checked in full")

    monkeypatch.setattr(workbook_check, "package_entries", _locked)
    monkeypatch.setattr(workbook_check, "read_package", _no_full_check)
    reply = _check(run_tool, path)
    assert _has(_section(reply, "Problems:"), GONE)
    assert reply.splitlines()[-1] == NO_COMPARISON
    assert _cached(path) == before


def test_broken_zip_is_a_problem(tmp_path: Path, run_tool: RunTool) -> None:
    path = tmp_path / "broken.twbx"
    path.write_bytes(b"not a zip")
    reply = _check(run_tool, path)
    assert reply.splitlines()[0] == "1 problem, 0 warnings."
    assert _has(_section(reply, "Problems:"), "can't read the file")


def test_broken_xml_is_a_problem(damage: Damage, run_tool: RunTool) -> None:
    reply = _check(run_tool, damage(("</workbook>", "")))
    assert reply.splitlines()[0] == "1 problem, 0 warnings."
    assert _has(_section(reply, "Problems:"), "can't read the file")


def test_file_only_the_server_refuses_is_a_problem(
    damage: Damage, run_tool: RunTool
) -> None:
    reply = _check(run_tool, damage((THUMBNAIL, f"{THUMBNAIL}<![CDATA[{BIG}]]>")))
    assert reply.splitlines()[0] == "1 problem, 0 warnings."
    assert _has(_section(reply, "Problems:"), "the server can't read this file")
    assert _section(reply, "Warnings:") == []


@pytest.mark.parametrize(
    ("given", "message"),
    [
        ("missing.twb", "File not found: missing.twb"),
        ("data.xlsx", "is not a workbook"),
        ("../outside.twb", "refused"),
    ],
    ids=["missing", "xlsx", "outside"],
)
def test_refused(tmp_path: Path, run_tool: RunTool, given: str, message: str) -> None:
    (tmp_path / "data.xlsx").write_bytes(b"")
    with pytest.raises(ToolFailure, match=message):
        _check(run_tool, given)


def _two_twb(tmp_path: Path) -> Path:
    """The sample with a second .twb entry after its own."""
    path = write_sample(tmp_path / "two.twbx", sample_xml())
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("other.twb", sample_xml())
    return path


def test_two_twb_without_edits(tmp_path: Path, run_tool: RunTool) -> None:
    reply = _check(run_tool, _two_twb(tmp_path))
    assert _has(_section(reply, "Problems:"), TWO_TWB)


def test_two_twb_with_edits_is_old_not_fixed(tmp_path: Path, run_tool: RunTool) -> None:
    path = _two_twb(tmp_path)
    _edit(path, _add_column("A", "SUM([Gone])"))
    reply = _check(run_tool, path)
    assert _has(_section(reply, "Already in the file on disk:"), TWO_TWB)
    assert not _has(_section(reply, "From the unsaved edits:"), TWO_TWB)


def test_cached_tree_is_unchanged(damage: Damage, run_tool: RunTool) -> None:
    path = _broken(damage)
    tree = _parse_workbook(str(path))
    before = etree.tostring(tree)
    _check(run_tool, path)
    assert state.context.workbooks[_check_path(str(path))] is tree
    assert etree.tostring(tree) == before


def test_check_without_cache_caches_nothing(damage: Damage, run_tool: RunTool) -> None:
    _check(run_tool, damage())
    assert state.context.workbooks == {}
