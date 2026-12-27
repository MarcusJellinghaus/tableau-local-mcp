"""Comparing disk and memory findings, grouping them and writing the reply."""

from copy import deepcopy
from pathlib import Path

from check_samples import DS, ROWS, Damage, write_sample
from lxml import etree

from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.read import read_package
from tableau_local_mcp.checks.report import CLEAN, compare, group_lines, line, report
from tableau_local_mcp.checks.run import check_file, check_root

UNKNOWN = f"<rows>[{DS}].[none:Region:nk]</rows>"
SHELF_MESSAGE = "[none:Region:nk] is used but not declared"


def _problem(owner: str = "worksheet 'A'", message: str = "m") -> Finding:
    return Finding("problem", "shelf", owner, message)


def _warning(message: str = "w") -> Finding:
    return Finding("warning", "data-file", "datasource 'demo'", message)


def _root(path: Path) -> etree._Element:
    root, _, _ = read_package(path)
    assert root is not None
    return root


def _with_sheet_0(path: Path) -> Path:
    """Copy Sheet 1 and its window as 'Sheet 0', put first, and write the file again."""
    root = _root(path)
    for parent, uuid in (
        ("worksheets", "{44444444-4444-4444-8444-444444444444}"),
        ("windows", "{55555555-5555-4555-8555-555555555555}"),
    ):
        holder = root.find(parent)
        assert holder is not None
        copy = deepcopy(holder[0])
        copy.set("name", "Sheet 0")
        copy.attrib.pop("maximized", "")
        simple_id = copy.find("simple-id")
        assert simple_id is not None
        simple_id.set("uuid", uuid)
        holder.insert(0, copy)
    xml = etree.tostring(root, xml_declaration=True, encoding="utf-8").decode("utf-8")
    return write_sample(path, xml)


def _without_sheet_0(root: etree._Element) -> etree._Element:
    for path in (
        "worksheets/worksheet[@name='Sheet 0']",
        "windows/window[@name='Sheet 0']",
    ):
        element = root.find(path)
        assert element is not None
        parent = element.getparent()
        assert parent is not None
        parent.remove(element)
    return root


def test_only_in_memory_is_new_only_on_disk_is_gone_in_both_is_old() -> None:
    both, disk_only, memory_only = _problem(message="both"), _problem(), _problem("x")
    assert compare([both, disk_only], [memory_only, both]) == ([memory_only], [both])


def test_equal_problems_are_counted() -> None:
    same = _problem()
    new, old = compare([same, same], [same, same, same])
    assert (len(new), len(old)) == (1, 2)


def test_old_problem_stays_old_after_another_sheet_was_removed(damage: Damage) -> None:
    path = _with_sheet_0(damage((ROWS, UNKNOWN)))
    disk = check_file(path)
    assert {f.owner for f in disk} == {"worksheet 'Sheet 0'", "worksheet 'Sheet 1'"}
    memory = check_root(_without_sheet_0(_root(path)), read_package(path)[1])
    new, old = compare(disk, memory)
    assert new == []
    assert [(f.owner, f.message) for f in old] == [
        ("worksheet 'Sheet 1'", SHELF_MESSAGE)
    ]


def test_the_same_unknown_field_on_two_sheets_is_one_line(damage: Damage) -> None:
    found = check_file(_with_sheet_0(damage((ROWS, UNKNOWN))))
    assert group_lines(found) == [
        f"{SHELF_MESSAGE} (worksheet 'Sheet 0', worksheet 'Sheet 1')"
        " → tableau_modify_worksheet"
    ]


def test_repeated_owner_is_counted() -> None:
    found = [_problem(), _problem("worksheet 'B'"), _problem()]
    assert group_lines(found) == [
        "m (worksheet 'A' ×2, worksheet 'B') → tableau_modify_worksheet"
    ]


def test_line_has_the_hint_only_for_a_kind_with_one() -> None:
    assert line(_problem()) == "worksheet 'A': m → tableau_modify_worksheet"
    assert line(_warning()) == "datasource 'demo': w"


def test_clean_reply() -> None:
    assert report([]) == CLEAN
    assert report([], []) == CLEAN
    assert CLEAN == "No problems found. That doesn't prove that Tableau opens the file."


def test_warnings_only_reply() -> None:
    assert report([_warning()], []) == "\n".join(
        [CLEAN, "Warnings:", "- w (datasource 'demo')"]
    )


def test_reply_with_new_and_old_problems() -> None:
    text = report(
        [_problem("worksheet 'Old'"), _warning()], [_problem("worksheet 'New'")]
    )
    assert text.splitlines() == [
        "2 problems, 1 warning.",
        "From the unsaved edits:",
        "- m (worksheet 'New') → tableau_modify_worksheet",
        "Already in the file on disk:",
        "- m (worksheet 'Old') → tableau_modify_worksheet",
        "Warnings:",
        "- w (datasource 'demo')",
    ]


def test_reply_of_the_file_alone() -> None:
    assert report([_problem()]).splitlines() == [
        "1 problem, 0 warnings.",
        "Problems:",
        "- m (worksheet 'A') → tableau_modify_worksheet",
    ]


def test_note_is_the_last_line() -> None:
    assert report([_problem()], note="Note.").splitlines()[-1] == "Note."
    assert report([], [_warning()], note="Note.").splitlines()[-1] == "Note."
    assert report([], note="Note.") == f"{CLEAN}\nNote."
