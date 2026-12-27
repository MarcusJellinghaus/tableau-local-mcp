"""Unit tests of the sharing note of the filter tools and of the shared-sheet lookup."""

from lxml import etree

from tableau_local_mcp.filter_groups import (
    _shared_sheets,
    _sharing_note,
    _view_filters,
)


def _sheet(name: str, *filters: tuple[str, str | None]) -> str:
    parts = []
    for column, group in filters:
        attr = f" filter-group='{group}'" if group is not None else ""
        parts.append(f"<filter column='{column}'{attr}/>")
    return (
        f"<worksheet name='{name}'><table><view>{''.join(parts)}</view></table>"
        "</worksheet>"
    )


def _workbook(*sheets: str, extra: str = "") -> etree._Element:
    return etree.fromstring(
        f"<workbook><worksheets>{''.join(sheets)}</worksheets>{extra}</workbook>"
    )


def _removed(root: etree._Element, sheet: str) -> list[etree._Element]:
    return root.findall(f"./worksheets/worksheet[@name='{sheet}']/table/view/filter")


def test_replaced_names_the_other_sheet() -> None:
    root = _workbook(
        _sheet("Sheet 1", ("[Region]", "1")), _sheet("Sheet 2", ("[Region]", "1"))
    )
    note = _sharing_note(root, "Sheet 1", _removed(root, "Sheet 1"), replaced=True)
    assert note == "No longer shared; the old filter stays on 'Sheet 2'."


def test_removed_names_the_other_sheet() -> None:
    root = _workbook(
        _sheet("Sheet 1", ("[Region]", "1")), _sheet("Sheet 2", ("[Region]", "1"))
    )
    note = _sharing_note(root, "Sheet 1", _removed(root, "Sheet 1"), replaced=False)
    assert note == "The shared filter stays on 'Sheet 2'."


def test_sheets_in_document_order() -> None:
    root = _workbook(
        _sheet("Sheet 1", ("[Region]", "1")),
        _sheet("Sheet 2", ("[Region]", "1")),
        _sheet("Sheet 3", ("[Region]", "1")),
    )
    note = _sharing_note(root, "Sheet 1", _removed(root, "Sheet 1"), replaced=False)
    assert note == "The shared filter stays on 'Sheet 2', 'Sheet 3'."


def test_filter_without_group_gives_no_note() -> None:
    root = _workbook(
        _sheet("Sheet 1", ("[Region]", None)), _sheet("Sheet 2", ("[Region]", "1"))
    )
    assert _sharing_note(root, "Sheet 1", _removed(root, "Sheet 1"), True) == ""


def test_number_no_other_sheet_has_gives_no_note() -> None:
    root = _workbook(
        _sheet("Sheet 1", ("[Region]", "1")), _sheet("Sheet 2", ("[Region]", "2"))
    )
    assert _sharing_note(root, "Sheet 1", _removed(root, "Sheet 1"), True) == ""


def test_same_number_on_another_field_counts() -> None:
    root = _workbook(
        _sheet("Sheet 1", ("[Region]", "1")), _sheet("Sheet 2", ("[Segment]", "1"))
    )
    note = _sharing_note(root, "Sheet 1", _removed(root, "Sheet 1"), replaced=False)
    assert note == "The shared filter stays on 'Sheet 2'."


def test_two_groups_name_each_sheet_once() -> None:
    root = _workbook(
        _sheet("Sheet 1", ("[Region]", "1"), ("[Segment]", "2")),
        _sheet("A", ("[Region]", "1")),
        _sheet("B", ("[Segment]", "2")),
        _sheet("C", ("[Region]", "1"), ("[Segment]", "2")),
    )
    note = _sharing_note(root, "Sheet 1", _removed(root, "Sheet 1"), replaced=False)
    assert note == "The shared filter stays on 'A', 'B', 'C'."


def test_more_than_ten_sheets_are_counted() -> None:
    others = [_sheet(f"S{i:02}", ("[Region]", "1")) for i in range(1, 13)]
    root = _workbook(_sheet("Sheet 1", ("[Region]", "1")), *others)
    note = _sharing_note(root, "Sheet 1", _removed(root, "Sheet 1"), replaced=False)
    names = ", ".join(f"'S{i:02}'" for i in range(1, 11))
    assert note == f"The shared filter stays on {names}, 2 more."


def test_story_point_worksheet_is_not_named() -> None:
    story = (
        "<dashboards><dashboard name='Story 1' type-v2='storyboard'>"
        "<story-points><story-point><currentDeltas>"
        f"{_sheet('Sheet 2', ('[Region]', '1'))}"
        "</currentDeltas></story-point></story-points>"
        "</dashboard></dashboards>"
    )
    root = _workbook(_sheet("Sheet 1", ("[Region]", "1")), extra=story)
    assert _sharing_note(root, "Sheet 1", _removed(root, "Sheet 1"), True) == ""


def test_named_sheet_is_never_named() -> None:
    root = _workbook(_sheet("Sheet 1", ("[Region]", "1"), ("[Segment]", "1")))
    removed = _removed(root, "Sheet 1")[:1]
    assert _sharing_note(root, "Sheet 1", removed, replaced=True) == ""


def _shared(root: etree._Element, sheet: str, index: int = 0) -> list[str]:
    ws = root.find(f"./worksheets/worksheet[@name='{sheet}']")
    assert ws is not None
    return _shared_sheets(root, ws, _removed(root, sheet)[index])


def test_group_shared_by_three_sheets_names_the_two_others_in_order() -> None:
    root = _workbook(
        _sheet("B", ("[Region]", "1")),
        _sheet("Sheet 1", ("[Region]", "1")),
        _sheet("A", ("[Segment]", "1")),
        _sheet("C", ("[Region]", "2")),
    )
    assert _shared(root, "Sheet 1") == ["B", "A"]


def test_number_only_one_sheet_has_shares_nothing() -> None:
    root = _workbook(
        _sheet("Sheet 1", ("[Region]", "1"), ("[Segment]", "7")),
        _sheet("Sheet 2", ("[Region]", "1")),
    )
    assert _shared(root, "Sheet 1", index=1) == []


def test_filter_without_number_shares_nothing() -> None:
    root = _workbook(
        _sheet("Sheet 1", ("[Region]", None)), _sheet("Sheet 2", ("[Region]", None))
    )
    assert _shared(root, "Sheet 1") == []


def test_story_copies_are_not_shared_sheets() -> None:
    story = (
        "<dashboards><dashboard name='Story 1' type-v2='storyboard'>"
        "<story-points><story-point><currentDeltas>"
        f"{_sheet('Sheet 2', ('[Region]', '1'))}"
        "</currentDeltas></story-point></story-points>"
        "</dashboard></dashboards>"
    )
    root = _workbook(
        _sheet("Sheet 1", ("[Region]", "1")),
        _sheet("Sheet 3", ("[Region]", "1")),
        extra=story,
    )
    assert _shared(root, "Sheet 1") == ["Sheet 3"]


def test_view_filters_are_those_of_the_view() -> None:
    ws = etree.fromstring(
        "<worksheet name='S'><table><view><filter column='[Region]' /></view>"
        "</table></worksheet>"
    )

    assert [f.get("column") for f in _view_filters(ws)] == ["[Region]"]
    assert not _view_filters(etree.fromstring("<worksheet name='S' />"))
