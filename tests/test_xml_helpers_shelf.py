"""_build_shelf: neighbouring fields with an axis are joined with +, the rest nested."""

import pytest
from lxml import etree

from tableau_local_mcp.xml_helpers import _build_shelf

_A = "[ds].[sum:A:qk]"
_B = "[ds].[sum:B:qk]"
_D = "[ds].[none:D:nk]"
_E = "[ds].[none:E:nk]"
_SLASH = "[ds].[sum:A / B:qk]"
_PLUS = "[ds].[none:C + D:nk]"


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ([], ""),
        ([(_A, True)], _A),
        ([(_A, True), (_B, True)], f"({_A} + {_B})"),
        ([(_A, True), (_A, True)], f"({_A} + {_A})"),
        ([(_D, False), (_A, True), (_B, True)], f"({_D} / ({_A} + {_B}))"),
        ([(_A, True), (_D, False)], f"({_A} / {_D})"),
        ([(_D, False), (_E, False)], f"({_D} / {_E})"),
        ([(_A, True), (_D, False), (_B, True)], f"({_A} / {_D} / {_B})"),
        ([(_PLUS, False), (_SLASH, True)], f"({_PLUS} / {_SLASH})"),
        ([(_SLASH, True), (_SLASH, True)], f"({_SLASH} + {_SLASH})"),
    ],
    ids=[
        "empty",
        "one_measure",
        "two_measures",
        "same_measure_twice",
        "dimension_then_measures",
        "measure_then_dimension",
        "two_dimensions",
        "only_neighbours_joined",
        "names_with_operators_nested",
        "names_with_operators_joined",
    ],
)
def test_build_shelf(fields: list[tuple[str, bool]], expected: str) -> None:
    assert _build_shelf(fields) == expected


_C = "[ds].[sum:C:qk]"
_OK = "[ds].[sum:A:ok]"
_MULTI = "[ds].[Multiple Values]"
_LAT = "[ds].[Latitude (generated)]"
_PAREN = "[ds].[none:a) (b:nk]"
_PLUS_AXIS = "[ds].[sum:C + D:qk]"


@pytest.mark.parametrize(
    ("current", "fields", "expected"),
    [
        (_A, [(_C, True)], f"({_A} + {_C})"),
        (f"({_D} / {_A})", [(_C, True)], f"({_D} / ({_A} + {_C}))"),
        (f"({_D} / ({_A} + {_B}))", [(_C, True)], f"({_D} / ({_A} + {_B} + {_C}))"),
        (f"({_A} + {_B})", [(_C, True)], f"({_A} + {_B} + {_C})"),
        (f"{_A} + {_B}", [(_C, True)], f"{_A} + {_B} + {_C}"),
        (
            f"({_D} / {_A})",
            [(_C, True), (_E, False)],
            f"(({_D} / ({_A} + {_C})) / {_E})",
        ),
        (
            f"({_D} / {_E})",
            [(_B, True), (_C, True)],
            f"(({_D} / {_E}) / ({_B} + {_C}))",
        ),
        (f"({_A} / {_D})", [(_C, True)], f"(({_A} / {_D}) / {_C})"),
        (f"({_A} / {_D})", [(_E, False)], f"(({_A} / {_D}) / {_E})"),
        (
            f"{_A} + {_B}",
            [(_C, True), (_E, False)],
            f"(({_A} + {_B} + {_C}) / {_E})",
        ),
        (f"{_D} * {_A}", [(_E, False)], f"(({_D} * {_A}) / {_E})"),
        (f"{_D} * {_A}", [(_C, True)], f"{_D} * ({_A} + {_C})"),
        (f"({_D} / {_PAREN})", [(_E, False)], f"(({_D} / {_PAREN}) / {_E})"),
        (f"({_D} / {_OK})", [(_C, True)], f"(({_D} / {_OK}) / {_C})"),
        (f"({_D} / {_MULTI})", [(_C, True)], f"({_D} / ({_MULTI} + {_C}))"),
        (_LAT, [(_C, True)], f"({_LAT} + {_C})"),
        (
            f"({_D} / ({_A} + {_SLASH}))",
            [(_C, True)],
            f"({_D} / ({_A} + {_SLASH} + {_C}))",
        ),
        (f"({_D} / {_PLUS_AXIS})", [(_C, True)], f"({_D} / ({_PLUS_AXIS} + {_C}))"),
    ],
    ids=[
        "measure",
        "dimension_then_measure",
        "dimension_then_two_measures",
        "bracketed_measures",
        "measures_without_brackets",
        "measure_then_dimension_added",
        "measures_after_dimensions",
        "axis_not_at_the_end",
        "dimension_added",
        "unbracketed_then_dimension",
        "crossing_then_dimension",
        "crossing_then_measure",
        "brackets_in_names",
        "discrete_measure_at_the_end",
        "multiple_values",
        "generated_latitude",
        "slash_in_name",
        "plus_in_name",
    ],
)
def test_build_shelf_on_current(
    current: str, fields: list[tuple[str, bool]], expected: str
) -> None:
    table = etree.fromstring("<table/>")
    assert _build_shelf(fields, current, table) == expected


def test_build_shelf_on_current_without_table_reads_the_qk_suffix() -> None:
    assert _build_shelf([(_C, True)], f"({_D} / {_A})") == f"({_D} / ({_A} + {_C}))"


def test_build_shelf_reads_the_type_from_the_dependencies() -> None:
    table = etree.fromstring(
        "<table><view><datasource-dependencies datasource='ds'>"
        "<column name='[Calc]' type='quantitative'/>"
        "</datasource-dependencies></view></table>"
    )
    current = f"({_D} / [ds].[Calc])"
    assert _build_shelf([(_C, True)], current, table) == (
        f"({_D} / ([ds].[Calc] + {_C}))"
    )
