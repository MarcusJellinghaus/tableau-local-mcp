"""Tests for splitting formula text and escaping field names."""

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.formula_text import (
    _calls_table_calc,
    _chain_names,
    _escape_name,
    _is_name_chain,
    _split_formula,
    _unbracket,
)

_HINT = "A ] inside a name is written ]], e.g. [Size [cm]]]."


def _refs(formula: str) -> list[str]:
    return [text for kind, text in _split_formula(formula) if kind == "ref"]


def test_split_formula_pieces() -> None:
    assert _split_formula("SUM([Amount]) // x\n+ 'a''b'") == [
        ("code", "SUM("),
        ("ref", "[Amount]"),
        ("code", ") "),
        ("comment", "// x"),
        ("code", "\n+ "),
        ("string", "'a''b'"),
    ]


@pytest.mark.parametrize(
    "formula",
    [
        "",
        "1 + 2",
        "IF [A] > 1 // big\nTHEN 'x' ELSE \"y\" END",
        "IF [A] > 1 // big\r\nTHEN [B]\r\nEND",
        "/* a\r\nb */ [ds].[Amount] + 'it''s'",
        "[Size [cm]]] * 2\n",
    ],
)
def test_split_formula_round_trip(formula: str) -> None:
    assert "".join(text for _, text in _split_formula(formula)) == formula


def test_split_formula_doubled_quotes() -> None:
    assert _split_formula('\'it\'\'s\' + "say ""hi"""') == [
        ("string", "'it''s'"),
        ("code", " + "),
        ("string", '"say ""hi"""'),
    ]


@pytest.mark.parametrize(
    "formula",
    [
        "'[x]'",
        '"[x]"',
        "// [x]",
        "/* [x] */",
        "'a ] b'",
        "// a [ b",
        "/* ' */",
    ],
)
def test_split_formula_no_ref_in_string_or_comment(formula: str) -> None:
    assert _refs(formula) == []


def test_split_formula_line_comment_ends_at_line_break() -> None:
    assert _split_formula("1 // [x]\n[y]") == [
        ("code", "1 "),
        ("comment", "// [x]"),
        ("code", "\n"),
        ("ref", "[y]"),
    ]
    assert _split_formula("1 // [x]\r\n[y]") == [
        ("code", "1 "),
        ("comment", "// [x]"),
        ("code", "\r\n"),
        ("ref", "[y]"),
    ]


def test_split_formula_block_comment_over_lines() -> None:
    assert _split_formula("[a] /* x\n[b]\ny */ + [c]") == [
        ("ref", "[a]"),
        ("code", " "),
        ("comment", "/* x\n[b]\ny */"),
        ("code", " + "),
        ("ref", "[c]"),
    ]


@pytest.mark.parametrize(
    "ref",
    [
        "[ds].[Amount]",
        "[__tableau_internal_object_id__].[demo.csv_X]",
        "[A.B]",
        "[Parameters].[Rate]",
    ],
)
def test_split_formula_chains(ref: str) -> None:
    assert _split_formula(f"SUM({ref})") == [
        ("code", "SUM("),
        ("ref", ref),
        ("code", ")"),
    ]


def test_split_formula_escaped_bracket_in_name() -> None:
    assert _refs("[Size [cm]]] * 2") == ["[Size [cm]]]"]


def test_split_formula_unescaped_bracket_reads_as_one_name() -> None:
    assert _split_formula("[Size [cm]] + [Amount]") == [
        ("ref", "[Size [cm]] + [Amount]"),
    ]


@pytest.mark.parametrize(
    ("formula", "message"),
    [
        ("SUM([Amount", f"Unclosed bracket at position 5 of the formula. {_HINT}"),
        ("[Size [cm]]", f"Unclosed bracket at position 1 of the formula. {_HINT}"),
        ("1 + 'abc", "Unclosed quote at position 5 of the formula."),
        ('"abc', "Unclosed quote at position 1 of the formula."),
        ("1 /* x", "Unclosed comment at position 3 of the formula."),
        ("a ] b", f"Bracket ] without [ at position 3 of the formula. {_HINT}"),
    ],
)
def test_split_formula_errors(formula: str, message: str) -> None:
    with pytest.raises(ToolFailure) as exc:
        _split_formula(formula)
    assert str(exc.value) == message


@pytest.mark.parametrize(
    ("ref", "expected"),
    [
        ("[Amount]", ["[Amount]"]),
        ("[ds].[Amount]", ["[ds]", "[Amount]"]),
        ("[A.B]", ["[A.B]"]),
        ("[x].[Size [cm]]]", ["[x]", "[Size [cm]]]"]),
    ],
)
def test_chain_names(ref: str, expected: list[str]) -> None:
    assert _chain_names(ref) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("[Amount]", True),
        ("[ds].[Amount]", True),
        ("[Size [cm]]]", True),
        ("[Top [x]]", False),
        ("Amount", False),
        ("[a] [b]", False),
        ("[a].", False),
        ("", False),
    ],
)
def test_is_name_chain(text: str, expected: bool) -> None:
    assert _is_name_chain(text) is expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Amount", "[Amount]"),
        ("Size [cm]", "[Size [cm]]]"),
        ("[x]", "[[x]]]"),
        ("", "[]"),
    ],
)
def test_escape_name(name: str, expected: str) -> None:
    assert _escape_name(name) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("[[x]]]", "[x]"),
        ("[Size [cm]]]", "Size [cm]"),
        ("[Amount]", "Amount"),
        ("Amount", "Amount"),
    ],
)
def test_unbracket(name: str, expected: str) -> None:
    assert _unbracket(name) == expected


@pytest.mark.parametrize("name", ["Amount", "Size [cm]", "[x]", "a]]b"])
def test_unbracket_reverses_escape_name(name: str) -> None:
    assert _unbracket(_escape_name(name)) == name


@pytest.mark.parametrize(
    "formula",
    [
        "RUNNING_SUM(SUM([A]))",
        "window_avg(SUM([A]), -2, 0)",
        "RANK_DENSE(SUM([A]))",
        "INDEX()",
        "1 + LOOKUP (SUM([A]), -1)",
    ],
)
def test_calls_table_calc(formula: str) -> None:
    assert _calls_table_calc(formula)


@pytest.mark.parametrize(
    "formula",
    [
        "SUM([A])",
        "'RUNNING_SUM(SUM([A]))'",
        "[A] // RUNNING_SUM([A])",
        "/* INDEX() */ [A]",
        "[Rank (A)] * 2",
        "[Index]",
        "[A",
    ],
    ids=[
        "aggregate",
        "string",
        "line_comment",
        "block_comment",
        "reference",
        "field_named_like_a_function",
        "unreadable",
    ],
)
def test_calls_no_table_calc(formula: str) -> None:
    assert not _calls_table_calc(formula)
