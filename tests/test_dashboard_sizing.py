"""The sizing planner of dashboard containers: plans, reference size, boxes."""

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.dashboard_reference import _FALLBACK, RefSize, _reference_size
from tableau_local_mcp.dashboard_sizing import (
    _CONTENT_PX,
    Child,
    Size,
    _child_boxes,
    _free_runs,
    _parse_size,
    _plan,
)


def _chart(size: str | None = None) -> Child:
    return Child("worksheet", _parse_size(size, "c") if size else None, True)


def _text(size: str | None = None, kind: str = "text") -> Child:
    return Child(kind, _parse_size(size, "c") if size else None, False)


def _filter(size: str | None = None) -> Child:
    return _text(size, "filter")


# --- _parse_size ---


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("200px", Size(200, "px")),
        (" 20.5% ", Size(20.5, "%")),
        ("1px", Size(1, "px")),
        ("100%", Size(100, "%")),
    ],
)
def test_valid_sizes_are_parsed(value: str, expected: Size) -> None:
    assert _parse_size(value, "root.children[0]") == expected


@pytest.mark.parametrize(
    "value", [200, "0px", "1.5px", "20", True, "0%", "-5px", "200 px", "", None]
)
def test_other_sizes_are_refused(value: object) -> None:
    with pytest.raises(ToolFailure) as info:
        _parse_size(value, "root.children[0]")
    assert str(info.value) == (
        f"root.children[0].size is {value!r}; use '<n>px' or '<n>%', "
        "such as '200px' or '20%'."
    )


# --- _free_runs ---


@pytest.mark.parametrize(
    ("direction", "children", "expected"),
    [
        ("vert", [_text(), _chart(), _chart()], [range(1, 3)]),
        ("vert", [_chart(), _filter(), _chart()], []),
        ("horz", [_chart(), _chart(), _chart()], []),
        ("horz", [_chart(), _filter(), _text()], []),
        ("horz", [_text("200px"), _chart(), _chart()], [range(1, 3)]),
        (
            "horz",
            [_chart(), _chart(), _text("200px"), _chart(), _chart(), _chart()],
            [range(0, 2), range(3, 6)],
        ),
        ("horz", [_chart(), _text("200px"), _chart()], []),
    ],
)
def test_free_runs(
    direction: str, children: list[Child], expected: list[range]
) -> None:
    assert _free_runs(direction, children) == expected


def test_a_hidden_child_breaks_a_run() -> None:
    hidden = Child("worksheet", None, True, hidden=True)
    children = [_text("100px"), _chart(), hidden, _chart()]
    assert _free_runs("horz", children) == []


# --- _plan: equal shares ---


@pytest.mark.parametrize(("direction", "length"), [("horz", 1200), ("vert", 900)])
@pytest.mark.parametrize("count", [2, 3])
def test_equal_shares_are_even(direction: str, length: int, count: int) -> None:
    plan = _plan(direction, [_chart() for _ in range(count)], length, exact=True)
    assert plan.even
    assert plan.fixed == [None] * count
    assert plan.extents == pytest.approx([length / count] * count)
    assert plan.kept_free is None
    assert not plan.fit
    assert plan.notes == []


def test_text_and_filters_share_evenly_in_a_row() -> None:
    plan = _plan("horz", [_chart(), _filter(), _text()], 1200, exact=True)
    assert plan.even
    assert plan.extents == pytest.approx([400, 400, 400])


# --- _plan: content children in a column ---


def test_headline_and_chart_keep_the_chart_free_with_a_fit() -> None:
    plan = _plan("vert", [_text(), _chart()], 900, exact=True)
    assert not plan.even
    assert plan.fixed == [None, None]
    assert plan.kept_free == 1
    assert plan.fit
    assert plan.extents == pytest.approx([_CONTENT_PX, 900 - _CONTENT_PX])
    assert plan.notes == []


def test_headline_and_percentages_filling_the_column_keep_the_largest_free() -> None:
    children = [_text(), _chart("60%"), _chart("40%")]
    plan = _plan("vert", children, 900, exact=True)
    assert not plan.even
    assert plan.kept_free == 1
    assert plan.fixed == [None, None, 360]
    assert plan.fit
    assert sum(plan.extents) == pytest.approx(900)


def test_chart_filter_chart_in_a_column_fixes_the_first_chart() -> None:
    plan = _plan("vert", [_chart(), _filter(), _chart()], 900, exact=True)
    assert plan.fixed == [450, None, None]
    assert plan.kept_free == 2
    assert plan.fit
    assert plan.extents == pytest.approx([450, _CONTENT_PX, 450 - _CONTENT_PX])
    assert any("approximate" in note for note in plan.notes)


def test_percentage_next_to_a_headline_is_approximate() -> None:
    plan = _plan("vert", [_text(), _chart("20%"), _chart()], 900, exact=True)
    assert plan.fixed == [None, 180, None]
    assert plan.kept_free == 2
    assert plan.fit
    assert any("approximate" in note for note in plan.notes)
    assert any("20% = 180 px" in note for note in plan.notes)


def test_pixels_next_to_a_headline_are_not_approximate() -> None:
    plan = _plan("vert", [_text(), _chart("200px"), _chart()], 900, exact=True)
    assert plan.fixed == [None, 200, None]
    assert not any("approximate" in note for note in plan.notes)


def test_pixels_already_filling_a_column_with_a_headline_are_noted() -> None:
    children = [_text(), _chart("450px"), _chart("450px")]
    plan = _plan("vert", children, 900, exact=True)
    assert plan.fixed == [None, 450, 450]
    assert plan.kept_free is None
    assert sum(plan.extents) == pytest.approx(900)
    assert any("pixel sizes already fill the column" in note for note in plan.notes)
    box = (0, 0, 100000, 100000)
    for x, y, w, h in _child_boxes(box, "vert", plan.extents, 900):
        assert x == 0
        assert w == 100000
        assert y >= 0
        assert h >= 1
        assert y + h <= 100000


# --- _plan: some children sized ---


def test_free_text_in_a_row_is_fixed_and_the_chart_kept() -> None:
    children = [_chart(), _filter("200px"), _text()]
    plan = _plan("horz", children, 1200, exact=True)
    assert plan.fixed == [None, 200, 500]
    assert plan.kept_free == 0
    assert plan.fit
    assert plan.extents == pytest.approx([500, 200, 500])


@pytest.mark.parametrize("exact", [True, False])
def test_no_sheet_in_the_free_part_fixes_everything(exact: bool) -> None:
    column = Child("vert", None, False)
    plan = _plan("horz", [_chart("900px"), column], 1200, exact=exact)
    assert plan.fixed == [900, 300]
    assert plan.kept_free is None
    assert not plan.fit
    grows = [note for note in plan.notes if "doesn't grow" in note]
    assert bool(grows) is not exact


def test_filter_and_text_in_a_row_are_all_fixed() -> None:
    plan = _plan("horz", [_filter("200px"), _text()], 1200, exact=False)
    assert plan.fixed == [200, 1000]
    assert plan.kept_free is None
    assert any("doesn't grow" in note for note in plan.notes)


def test_no_room_for_a_free_child_is_refused_on_a_fixed_dashboard() -> None:
    children = [_chart("800px"), _chart("600px"), _chart()]
    with pytest.raises(ToolFailure) as info:
        _plan("horz", children, 1200, exact=True)
    assert "1400" in str(info.value)
    assert "1200" in str(info.value)


def test_no_room_for_a_free_child_is_noted_otherwise() -> None:
    children = [_chart("800px"), _chart("600px"), _chart()]
    plan = _plan("horz", children, 1200, exact=False)
    assert plan.fixed[:2] == [800, 600]
    assert any("1400" in note and "1200" in note for note in plan.notes)
    assert sum(plan.extents) == pytest.approx(1200, abs=1)
    assert all(extent >= 1 for extent in plan.extents)


# --- _plan: all children sized ---


@pytest.mark.parametrize(("first", "second"), [("60%", "39%"), ("60%", "41%")])
def test_percentages_near_100_keep_the_largest_free(first: str, second: str) -> None:
    plan = _plan("horz", [_chart(second), _chart(first)], 1200, exact=True)
    assert plan.kept_free == 1
    assert plan.fixed[1] is None
    assert plan.fixed[0] == round(float(second[:-1]) * 12)
    assert sum(plan.extents) == pytest.approx(1200)
    assert plan.fit


def test_percentages_over_the_container_overflow() -> None:
    with pytest.raises(ToolFailure, match="1800"):
        _plan("horz", [_chart("100%"), _chart("50%")], 1200, exact=True)
    plan = _plan("horz", [_chart("100%"), _chart("50%")], 1200, exact=False)
    assert plan.kept_free is None
    assert plan.fixed == [1200, 600]
    assert any("1800" in note for note in plan.notes)
    assert sum(plan.extents) == pytest.approx(1200)


def test_sizes_filling_the_container_leave_no_room_for_a_free_child() -> None:
    children = [_chart("700px"), _chart("500px"), _chart()]
    with pytest.raises(ToolFailure) as refused:
        _plan("horz", children, 1200, exact=True)
    assert str(refused.value) == (
        "The sizes fill all 1200 px: no room for a child without a size;"
        " make them smaller."
    )
    plan = _plan("horz", children, 1200, exact=False)
    assert plan.notes[0].startswith(
        "The sizes fill all 1200 px: no room for a child without a size;"
    )
    assert not any("more than" in note for note in plan.notes)


def test_pixels_leaving_space_empty_are_noted() -> None:
    plan = _plan("horz", [_chart("300px"), _chart("300px")], 1200, exact=True)
    assert plan.fixed == [300, 300]
    assert plan.kept_free is None
    assert not plan.fit
    assert plan.extents == pytest.approx([300, 300])
    assert any("600 px" in note and "empty" in note for note in plan.notes)


def test_a_column_of_unsized_filters_has_no_empty_note() -> None:
    plan = _plan("vert", [_filter(), _text()], 900, exact=True)
    assert not plan.even
    assert plan.fixed == [None, None]
    assert plan.kept_free is None
    assert plan.notes == []


def test_pixels_filling_the_container_have_no_note() -> None:
    children = [_chart("200px"), _chart("500px"), _chart("500px")]
    plan = _plan("horz", children, 1200, exact=True)
    assert plan.fixed == [200, 500, 500]
    assert plan.notes == []


def test_a_hidden_child_is_ignored() -> None:
    hidden = Child("worksheet", None, True, hidden=True)
    plan = _plan("horz", [_chart("300px"), hidden, _chart("300px")], 1200, exact=True)
    assert plan.fixed == [300, None, 300]
    assert plan.extents[1] == 0
    assert plan.kept_free is None
    assert any("empty" in note for note in plan.notes)


def test_a_hidden_child_is_not_counted_in_even_shares() -> None:
    hidden = Child("worksheet", None, True, hidden=True)
    plan = _plan("horz", [_chart(), hidden, _chart()], 1200, exact=True)
    assert plan.even
    assert plan.extents == pytest.approx([600, 0, 600])


# --- _reference_size ---


def _size(**attrs: str) -> etree._Element:
    return etree.Element("size", {k.replace("_", "-"): v for k, v in attrs.items()})


def test_fixed_size_is_exact() -> None:
    size = _size(minwidth="1000", maxwidth="1000", minheight="800", maxheight="800")
    assert _reference_size(size) == RefSize(1000, 800, True, "")


def test_no_size_uses_the_fallback() -> None:
    ref = _reference_size(None)
    assert (ref.width, ref.height) == _FALLBACK
    assert not ref.exact
    assert "1200×900" in ref.note


def test_automatic_size_uses_the_fallback() -> None:
    ref = _reference_size(_size(sizing_mode="automatic"))
    assert (ref.width, ref.height, ref.exact) == (1200, 900, False)
    assert ref.note


def test_range_with_minimum() -> None:
    size = _size(
        sizing_mode="range",
        minwidth="800",
        minheight="600",
        maxwidth="1600",
        maxheight="1200",
    )
    ref = _reference_size(size)
    assert (ref.width, ref.height, ref.exact) == (800, 600, False)
    assert "800×600" in ref.note
    assert "minimum" in ref.note


def test_range_with_only_maximum() -> None:
    ref = _reference_size(_size(sizing_mode="range", maxwidth="1600", maxheight="1000"))
    assert (ref.width, ref.height, ref.exact) == (1600, 1000, False)
    assert "maximum" in ref.note


def test_half_a_minimum_falls_back_per_dimension() -> None:
    ref = _reference_size(_size(sizing_mode="range", minwidth="700"))
    assert (ref.width, ref.height, ref.exact) == (700, 900, False)
    assert "700×900" in ref.note


def test_range_with_equal_bounds_is_not_exact() -> None:
    size = _size(
        sizing_mode="range",
        minwidth="1000",
        maxwidth="1000",
        minheight="700",
        maxheight="700",
    )
    ref = _reference_size(size)
    assert (ref.width, ref.height, ref.exact) == (1000, 700, False)
    assert ref.note


def test_one_fixed_dimension_is_not_exact() -> None:
    ref = _reference_size(_size(minwidth="1000", maxwidth="1000", minheight="500"))
    assert (ref.width, ref.height, ref.exact) == (1000, 500, False)
    assert ref.note


# --- _child_boxes ---


def test_two_halves() -> None:
    boxes = _child_boxes((0, 0, 100000, 100000), "horz", [600, 600], 1200)
    assert boxes == [(0, 0, 50000, 100000), (50000, 0, 50000, 100000)]


def test_three_children_fill_the_container() -> None:
    box = (1000, 2000, 98000, 50000)
    boxes = _child_boxes(box, "vert", [300, 300, 300], 900)
    assert [b[0] for b in boxes] == [1000] * 3
    assert [b[2] for b in boxes] == [98000] * 3
    assert boxes[0][1] == 2000
    assert sum(b[3] for b in boxes) == 50000
    assert boxes[2][1] + boxes[2][3] == 52000


def test_a_zero_extent_gets_at_least_one() -> None:
    boxes = _child_boxes((0, 0, 100000, 100000), "horz", [600, 0, 600], 1200)
    assert [b[2] for b in boxes] == [50000, 1, 50000]
