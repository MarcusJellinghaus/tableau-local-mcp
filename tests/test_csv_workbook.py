"""Reading a CSV file's bytes: separator, encoding, header, column types, package name."""

import csv

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.csv_workbook import (
    _column_types,
    _package_name,
    _read_csv,
    _separator,
)


@pytest.mark.parametrize("sep", [",", ";", "\t", "|"])
def test_separator_is_detected(sep: str) -> None:
    data = sep.join(["Order Date", "Amount", "Region"]) + "\n"
    data += sep.join(["2025-01-14", "1846.50", "North"]) + "\n"

    separator, header, rows = _read_csv("sales.csv", data.encode())

    assert separator == sep
    assert header == ["Order Date", "Amount", "Region"]
    assert rows == [["2025-01-14", "1846.50", "North"]]


def test_quoted_separator_does_not_count() -> None:
    """`"a,b";c` is two columns split by `;`, not two split by `,`."""
    assert _separator('"a,b";c\n1;2\n') == ";"


@pytest.mark.parametrize("text", ["a;b,c\n", "a|b\tc\n", "Amount\n12\n", ""])
def test_tie_or_single_column_gives_comma(text: str) -> None:
    assert _separator(text) == ","


def test_bom_is_ignored() -> None:
    plain = _read_csv("a.csv", "Größe,b\n1,2\n".encode())
    with_bom = _read_csv("a.csv", "﻿Größe,b\n1,2\n".encode())

    assert with_bom == plain
    assert plain[1] == ["Größe", "b"]


@pytest.mark.parametrize(
    "data",
    ["Größe,b\n1,2\n".encode("latin-1"), "a,b\n1,2\n".encode("utf-16")],
    ids=["latin-1", "utf-16"],
)
def test_other_encodings_are_refused(data: bytes) -> None:
    with pytest.raises(ToolFailure) as info:
        _read_csv("data/a.csv", data)

    assert "'data/a.csv' is not UTF-8" in str(info.value)
    assert "save the CSV file as UTF-8" in str(info.value)


@pytest.mark.parametrize("data", [b"", b"\n1,2\n"], ids=["empty", "blank first row"])
def test_missing_header_is_refused(data: bytes) -> None:
    with pytest.raises(ToolFailure) as info:
        _read_csv("a.csv", data)

    assert "'a.csv'" in str(info.value)
    assert "the first row must hold the column names" in str(info.value)


def test_empty_header_name_is_refused() -> None:
    with pytest.raises(ToolFailure) as info:
        _read_csv("a.csv", b"Region, ,Amount\nNorth,x,12\n")

    assert "'a.csv' has an empty column name in column 2" in str(info.value)


def test_duplicate_header_names_are_refused_ignoring_case() -> None:
    with pytest.raises(ToolFailure) as info:
        _read_csv("a.csv", b"Amount,Region,amount\n1,North,2\n")

    assert "'a.csv' has the duplicate column names 'Amount' and 'amount'" in str(
        info.value
    )


def test_field_size_limit_is_a_tool_failure() -> None:
    long_field = "x" * (csv.field_size_limit() + 1)

    with pytest.raises(ToolFailure) as info:
        _read_csv("a.csv", f'Name\n"{long_field}"\n'.encode())

    assert str(info.value).startswith("Could not read 'a.csv' as CSV: ")


def test_special_names_are_kept_as_given() -> None:
    data = 'Größe €;Size [cm];"a,b";"R&D \'x\' ""y"""\n1;2;3;4\n'

    _, header, _ = _read_csv("a.csv", data.encode())

    assert header == ["Größe €", "Size [cm]", "a,b", "R&D 'x' \"y\""]


def _type_of(*values: str) -> tuple[str, list[str]]:
    """The datatype of one column `c` holding these values, and the unrecognised names."""
    types, unrecognised = _column_types(["c"], [[v] for v in values])
    return types[0], unrecognised


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (("1846.50", "12", "-3"), "real"),
        (("0", "0.5"), "real"),
        (("2025-01-14", "2024-02-29"), "date"),
        # A plain integer is a number, even when it reads like a date.
        (("20250114",), "real"),
    ],
)
def test_recognised_types(values: tuple[str, ...], expected: str) -> None:
    assert _type_of(*values) == (expected, [])


@pytest.mark.parametrize(
    "value",
    [
        "01234",
        "1e5",
        "nan",
        "1_000",
        "1.846,50",
        "14.01.2025",
        "2025-01-14 10:00",
        "true",
        "2025-02-30",
        "١٢",
        "٢٠٢٥-٠١-١٤",
    ],
)
def test_other_values_stay_text(value: str) -> None:
    assert _type_of("12", value)[0] == "string"
    assert _type_of("2025-01-14", value)[0] == "string"


def test_empty_cells_are_ignored() -> None:
    types, unrecognised = _column_types(
        ["Date", "Amount", "Note"],
        [["2025-01-14", "", ""], ["", "12", " "], ["2025-01-15", "3.5"]],
    )

    assert types == ["date", "real", "string"]
    assert unrecognised == []


def test_extra_cells_are_ignored() -> None:
    assert _column_types(["Amount"], [["12", "x"], ["3"]]) == (["real"], [])


@pytest.mark.parametrize(
    ("values", "named"),
    [
        (("1.846,50", "12,00"), True),
        (("14.01.2025", "15.01.2025"), True),
        (("01234", "80331"), True),
        (("North", "South"), False),
        (("North", "12"), False),
        (("١٢",), False),
    ],
)
def test_unrecognised_formats_are_named(values: tuple[str, ...], named: bool) -> None:
    assert _type_of(*values) == ("string", ["c"] if named else [])


def test_types_of_read_csv() -> None:
    data = "Order Date;Amount;Price\n2025-01-14;1846.50;1.846,50\n2025-01-15;12;3,00\n"
    _, header, rows = _read_csv("a.csv", data.encode())

    assert _column_types(header, rows) == (["date", "real", "string"], ["Price"])


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("data/Sales 2025 (v2).csv", "Sales 2025 _v2_.csv"),
        ("Größe [cm].csv", "Größe _cm_.csv"),
        ("Umsatz €.csv", "Umsatz _.csv"),
        ("a_b-c.d.csv", "a_b-c_d.csv"),
    ],
)
def test_package_name(path: str, expected: str) -> None:
    assert _package_name(path) == expected
