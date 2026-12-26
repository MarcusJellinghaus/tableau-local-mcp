"""Tests for the reference chain split and the prefix:name:suffix readings."""

import pytest

from tableau_local_mcp.formula_text import _Qualifier, _qualifier_readings, _split_chain


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("[ds].[Amount]", ("[ds]", "[Amount]")),
        ("[ds].[a].[b]", ("[ds]", "[a].[b]")),
        ("[ds].[Size [cm]]]", ("[ds]", "[Size [cm]]]")),
        ("[ds].[Ratio: A.B]", ("[ds]", "[Ratio: A.B]")),
        ("[Amount]", None),
        ("[Top [x]]", None),
        ("Amount", None),
        ("ds.Amount", None),
    ],
)
def test_split_chain(text: str, expected: tuple[str, str] | None) -> None:
    """A chain of two or more names splits after its first name; anything else gives None."""
    assert _split_chain(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("sum:Amount:qk", [_Qualifier(("sum",), "Amount", "qk", "")]),
        (
            "sum:Ratio: A:qk",
            [
                _Qualifier(("sum",), "Ratio: A", "qk", ""),
                _Qualifier(("sum", "Ratio"), " A", "qk", ""),
            ],
        ),
        (
            "pcto:sum:Amount:qk",
            [
                _Qualifier(("pcto",), "sum:Amount", "qk", ""),
                _Qualifier(("pcto", "sum"), "Amount", "qk", ""),
            ],
        ),
        (
            "pcto:sum:Amount:qk:2",
            [
                _Qualifier(("pcto",), "sum:Amount", "qk", ":2"),
                _Qualifier(("pcto", "sum"), "Amount", "qk", ":2"),
            ],
        ),
        ("sum:Size [cm]:qk", [_Qualifier(("sum",), "Size [cm]", "qk", "")]),
        ("[sum:Amount:qk]", [_Qualifier(("sum",), "Amount", "qk", "")]),
        ("[sum:Size [cm]]:qk]", [_Qualifier(("sum",), "Size [cm]", "qk", "")]),
        (
            "[__tableau_internal_object_id__].[cnt:demo.csv_X:qk]",
            [
                _Qualifier(
                    ("cnt",), "[__tableau_internal_object_id__].[demo.csv_X]", "qk", ""
                )
            ],
        ),
        (":Measure Names", []),
        ("[:Measure Names]", []),
        ("Amount", []),
        ("a:b", []),
    ],
)
def test_qualifier_readings(text: str, expected: list[_Qualifier]) -> None:
    """Readings come one prefix first, then one per leading prefix moved out of the name."""
    assert _qualifier_readings(text) == expected
