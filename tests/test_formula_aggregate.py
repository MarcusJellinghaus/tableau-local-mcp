"""Tests for _is_aggregate: whether a formula is aggregated (written with usr:, not sum:)."""

import pytest

from tableau_local_mcp.formula_text import _is_aggregate


def _never(_ref: str) -> bool:
    return False


@pytest.mark.parametrize(
    "formula",
    [
        "SUM([Amount])",
        "sum ( [Amount] )",
        "COUNTD([Id])",
        "ATTR([Region])",
        "MAX([a])",
        "{FIXED : SUM([a])} / SUM([b])",
        "WINDOW_SUM(SUM([a]))",
        "RUNNING_AVG(SUM([a]))",
        "INDEX()",
        "RANK_DENSE(SUM([a]))",
        'RAWSQLAGG_REAL("SUM(%1)", [Amount])',
        'rawsqlagg_str("MAX(%1)", [Name])',
        'RAWSQLAGG_BOOL("MAX(%1) > 0", [a])',
        'RAWSQLAGG_DATE("MAX(%1)", [d])',
        'RAWSQLAGG_DATETIME("MAX(%1)", [d])',
        'RAWSQLAGG_INT("COUNT(%1)", [a])',
    ],
)
def test_aggregated_formulas(formula: str) -> None:
    assert _is_aggregate(formula, _never) is True


@pytest.mark.parametrize(
    "formula",
    [
        "[Amount] * 2",
        "MAX([a], [b])",
        "MIN(1, [a])",
        "{FIXED [Region] : SUM([Amount])}",
        '"SUM(" + [Name]',
        "// SUM([a])",
        'RAWSQL_REAL("%1 * 2", [a])',
    ],
)
def test_row_level_formulas(formula: str) -> None:
    assert _is_aggregate(formula, _never) is False


def test_reference_to_aggregated_field_is_aggregate() -> None:
    assert _is_aggregate("[Profit Ratio] * 100", lambda ref: ref == "[Profit Ratio]")


def test_reference_inside_lod_is_not_asked() -> None:
    asked: list[str] = []

    def record(ref: str) -> bool:
        asked.append(ref)
        return True

    assert _is_aggregate("{FIXED [Region] : MAX([Ratio])} + [x]", record) is True
    assert asked == ["[x]"]


def test_unclosed_bracket_is_not_aggregate() -> None:
    assert _is_aggregate("SUM([Amount", _never) is False
