"""_build_shelf: neighbouring fields with an axis are joined with +, the rest nested."""

import pytest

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
