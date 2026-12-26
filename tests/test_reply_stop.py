"""Unit tests of the shared stopping point and its helpers."""

import pytest

from tableau_local_mcp.reply_stop import (
    LINE_CHARS,
    STOP_CHARS,
    STOP_LINES,
    _fit,
    _fit_groups,
    _matches,
    _quoted,
    _stop_line,
    _wrap,
)


def _lines(text: str) -> list[str]:
    return text.split("\n")


def test_fit_below_the_stopping_point_joins_everything() -> None:
    assert _fit(["a", "b", "c"], head="3 things", hint="name") == "3 things\na\nb\nc"


def test_fit_uses_the_separator_between_all_parts() -> None:
    assert _fit(["a", "b"], head="h", sep="\n\n") == "h\n\na\n\nb"


def test_fit_above_stop_chars_ends_after_a_complete_entry() -> None:
    entries = [f"entry {i} " + "x" * 490 for i in range(100)]
    reply = _fit(entries, head="100 entries", hint="name")
    assert len(reply) <= STOP_CHARS
    *body, last = _lines(reply)
    assert body[0] == "100 entries"
    assert body[1:] == entries[: len(body) - 1]
    assert last == f"{len(body) - 1} of 100 shown, filter by name"


def test_fit_above_stop_lines_keeps_the_closing_line() -> None:
    entries = [str(i) for i in range(2_000)]
    reply = _fit(entries, hint="name")
    lines = _lines(reply)
    assert len(lines) == STOP_LINES
    assert lines[-1] == f"{STOP_LINES - 1} of 2000 shown, filter by name"


def test_fit_counts_lines_inside_entries_and_separators() -> None:
    entries = ["a\nb"] * 1_000
    reply = _fit(entries, sep="\n\n")
    assert len(_lines(reply)) <= STOP_LINES
    assert reply.endswith(" of 1000 shown")
    assert not reply.endswith("\n")


def test_fit_without_hint_names_only_the_count() -> None:
    reply = _fit(["x" * 15_000, "y" * 15_000])
    assert reply == "x" * 15_000 + "\n1 of 2 shown"


def test_fit_returns_a_single_long_entry_whole() -> None:
    entry = "x" * (STOP_CHARS + 500)
    assert _fit([entry], hint="name") == entry


def test_fit_shows_the_first_entry_whole_even_when_it_is_too_long() -> None:
    first = "x" * (STOP_CHARS + 500)
    assert _fit([first, "y"], hint="name") == f"{first}\n1 of 2 shown, filter by name"


def test_fit_groups_below_the_limit_keeps_the_given_order() -> None:
    groups = [("dimensions, string", ["B", "C"]), ("measures, real", ["A"])]
    reply = _fit_groups(groups, head="Sales: 3 fields", hint="name")
    assert reply == (
        "Sales: 3 fields\ndimensions, string (2): B, C\nmeasures, real (1): A"
    )


def test_fit_groups_above_the_limit_starts_with_the_smallest_group() -> None:
    big = [f"Field number {i:05}" for i in range(3_000)]
    small = ["Region", "Segment"]
    groups = [("measures, real", big), ("dimensions, string", small)]
    reply = _fit_groups(groups, head="Sales: 3002 fields", hint="name")
    assert len(reply) <= STOP_CHARS
    lines = _lines(reply)
    assert lines[0] == "Sales: 3002 fields"
    assert lines[1] == "dimensions, string (2): Region, Segment"
    assert lines[2].startswith("measures, real (3000): Field number 00000, ")
    body = " ".join(line.strip() for line in lines[2:-1])
    shown = body.removeprefix("measures, real (3000): ").split(", ")
    assert shown == big[: len(shown)]
    assert lines[-1] == f"{len(shown) + 2} of 3002 shown, filter by name"


def test_fit_groups_cut_falls_after_a_complete_name() -> None:
    names = ["n" * 30 + str(i) for i in range(2_000)]
    reply = _fit_groups([("calculated fields", names)])
    *body, last = _lines(reply)
    assert not body[-1].endswith(",")
    shown = int(last.split(" of ")[0])
    assert last == f"{shown} of 2000 shown"
    assert body[-1].split(", ")[-1].strip() == names[shown - 1]


def test_wrap_puts_count_and_names_on_one_line() -> None:
    assert _wrap("measures, real", ["A", "B"], count=201) == [
        "measures, real (201): A, B"
    ]


def test_wrap_counts_the_items_without_count() -> None:
    assert _wrap("sets", ["A", "B", "C"]) == ["sets (3): A, B, C"]


def test_wrap_keeps_lines_within_line_chars() -> None:
    names = [f"Name {i:04}" for i in range(500)]
    lines = _wrap("dimensions, string", names)
    assert len(lines) > 1
    longest_name = max(len(name) for name in names)
    assert all(len(line) <= LINE_CHARS + longest_name for line in lines)
    assert all(line.startswith("  ") for line in lines[1:])
    body = " ".join(line.strip() for line in lines)
    assert body.removeprefix("dimensions, string (500): ").split(", ") == names


def test_wrap_quotes_a_name_with_a_comma() -> None:
    assert _wrap("sets", ["Sales, net", "Profit"]) == ['sets (2): "Sales, net", Profit']


@pytest.mark.parametrize(
    ("name", "expected"),
    [("Sales, net", '"Sales, net"'), ("Sales", "Sales")],
)
def test_quoted(name: str, expected: str) -> None:
    assert _quoted(name) == expected


@pytest.mark.parametrize(
    ("shown", "total", "hint", "expected"),
    [
        (60, 243, "name", "60 of 243 shown, filter by name"),
        (5, 9, "", "5 of 9 shown"),
    ],
)
def test_stop_line(shown: int, total: int, hint: str, expected: str) -> None:
    assert _stop_line(shown, total, hint) == expected


@pytest.mark.parametrize(
    ("needle", "names", "expected"),
    [
        ("sales", ("Sales Band", "[Calc_1]"), True),
        ("Sales", ("Sales Band",), True),
        ("[Profit]", ("Profit Ratio",), True),
        ("calc_1", ("Sales Band", "[Calc_1]"), True),
        ("AMOUNT", ("amount",), True),
        ("Region", ("Sales Band", "[Calc_1]"), False),
    ],
)
def test_matches(needle: str, names: tuple[str, ...], expected: bool) -> None:
    assert _matches(needle, *names) is expected
