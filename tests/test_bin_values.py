"""The values of a filter on a bin: start values in, bin numbers out."""

from fractions import Fraction

import pytest
from bin_samples import INSTANCE, bin_column
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.bin_values import _bin_filter_values, _shown_number

_USER = "xmlns:user='http://www.tableausoftware.com/xml/user'"


def _translate(
    values: list[str] | None, column: str, instance: str = INSTANCE
) -> list[str] | None:
    root = etree.fromstring(
        f"<workbook {_USER}><datasources><datasource name='federated.sales'>"
        "<column caption='Amount' datatype='real' name='[Amount]' role='measure' />"
        f"{column}</datasource></datasources></workbook>"
    )
    [ds] = root.findall("./datasources/datasource")
    return _bin_filter_values(root, ds, instance, "categorical", values)


@pytest.mark.parametrize(
    ("value", "number"),
    [("500", "1"), ("500.0", "1"), ("5e2", "1"), ("-500", "-1"), ("0", "0")],
)
def test_a_start_value_becomes_its_number(value: str, number: str) -> None:
    assert _translate([value], bin_column()) == [number]


@pytest.mark.parametrize(
    "value",
    ["1,000", "1_000", "1/2", "abc", "nan", "inf", "1e5000000", "５００", "", " 500"],
)
def test_text_that_is_no_number_is_refused(value: str) -> None:
    with pytest.raises(ToolFailure) as failure:
        _translate([value], bin_column())
    assert str(failure.value) == (
        f"'{value}' is not a number. A filter on the bin 'Size' (size 500) takes"
        " the start values of its bins, e.g. 0, 500."
    )


def test_a_number_between_two_starts_names_the_nearest() -> None:
    with pytest.raises(ToolFailure) as failure:
        _translate(["600"], bin_column())
    assert str(failure.value) == (
        "'600' is no start of a bin of 'Size' (size 500). Nearest: 500, 1000."
    )


@pytest.mark.parametrize(
    ("size", "value", "number"),
    [
        ("0.1", "0.3", "3"),
        ("0.10000000000000001", "0.3", "3"),
        ("0.25", "0.75", "3"),
        ("0.25", "-0.25", "-1"),
    ],
)
def test_decimal_sizes_are_exact(size: str, value: str, number: str) -> None:
    assert _translate([value], bin_column(size)) == [number]


@pytest.mark.parametrize("peg", ["100", "-0.5", "abc"])
@pytest.mark.parametrize("value", ["100", "500", "%null%"])
def test_listed_values_of_a_shifted_bin_are_refused(peg: str, value: str) -> None:
    with pytest.raises(ToolFailure) as failure:
        _translate([value], bin_column(peg=peg))
    assert str(failure.value) == (
        f"The bins of 'Size' are shifted (peg {peg}), which Tableau's charts ignore,"
        " so listed values could show other bins. Use mode 'all', or filter a bin"
        " without a shift, made with add_bin."
    )


@pytest.mark.parametrize("peg", [None, "0", "0.0", "-0"])
def test_a_peg_of_zero_or_none_is_no_shift(peg: str | None) -> None:
    assert _translate(["500"], bin_column(peg=peg)) == ["1"]


def test_null_is_kept_and_duplicates_are_dropped() -> None:
    values = ["500", "%null%", "500.0", "1000"]

    assert _translate(values, bin_column()) == ["1", "%null%", "2"]


@pytest.mark.parametrize(
    "column",
    [
        bin_column(None),
        bin_column("0"),
        bin_column("-500"),
        bin_column("abc"),
        bin_column("inf"),
        bin_column("nan"),
        bin_column("0", peg="100"),
    ],
)
def test_a_bin_without_usable_size_is_refused(column: str) -> None:
    with pytest.raises(ToolFailure) as failure:
        _translate(["500"], column)
    assert str(failure.value) == (
        "'Size' has no usable bin size, so its bins have no start values. Set one"
        " with modify_field(bin_size=…)."
    )


@pytest.mark.parametrize("instance", ["[min:Size:qk]", "[cnt:Size:qk]"])
def test_other_derivations_of_a_bin_stay(instance: str) -> None:
    assert _translate(["600"], bin_column(), instance) == ["600"]


def test_a_field_that_is_no_bin_stays() -> None:
    assert _translate(["600"], bin_column(), "[none:Amount:qk]") == ["600"]


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (Fraction(0), "0"),
        (-Fraction(0), "0"),
        (Fraction(1000), "1000"),
        (Fraction(2), "2"),
        (Fraction(1, 4), "0.25"),
        (Fraction(-5, 2), "-2.5"),
    ],
)
def test_numbers_are_shown_as_plain_decimals(value: Fraction, text: str) -> None:
    assert _shown_number(value) == text
