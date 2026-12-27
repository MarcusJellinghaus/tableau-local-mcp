"""Unit tests of the reply helpers of the changing tools."""

import pytest

from tableau_local_mcp.replies import _also, _count, _mark_note, _reply


@pytest.mark.parametrize(
    ("n", "noun", "expected"),
    [
        (0, "action", ""),
        (1, "action", "1 action"),
        (2, "dashboard zone", "2 dashboard zones"),
    ],
)
def test_count(n: int, noun: str, expected: str) -> None:
    assert _count(n, noun) == expected


def test_also_without_items() -> None:
    assert _also("updated", []) == ""


def test_also_with_only_empty_items() -> None:
    assert _also("updated", ["", ""]) == ""


def test_also_lists_non_empty_items() -> None:
    assert _also("updated", ["window", "", "1 action"]) == (
        "Also updated: window, 1 action."
    )


def test_reply_head_only() -> None:
    assert _reply("Added bin 'A'.") == "Added bin 'A'."


def test_reply_leaves_out_empty_notes() -> None:
    assert _reply("H.", "", "N.", "") == "H. N."


def test_reply_with_empty_head() -> None:
    assert _reply("", "N.", "M.") == "N. M."


@pytest.mark.parametrize(
    ("given", "written"),
    [("Map", "Multipolygon"), ("Density", "Heatmap")],
)
def test_mark_note_when_names_differ(given: str, written: str) -> None:
    assert _mark_note(given, written) == f"Mark type: {given} (written as {written})."


def test_mark_note_names_its_input() -> None:
    assert _mark_note("Density", "Heatmap", of="measure_2") == (
        "Mark type of measure_2: Density (written as Heatmap)."
    )


@pytest.mark.parametrize(
    ("given", "written"),
    [("circle", "Circle"), ("Gantt Bar", "GanttBar"), ("BAR", "Bar")],
)
def test_no_mark_note_when_names_differ_in_spaces_or_case(
    given: str, written: str
) -> None:
    assert _mark_note(given, written) == ""
