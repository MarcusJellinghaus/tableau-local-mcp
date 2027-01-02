"""``add_worksheet_filter`` on a bin: it takes start values and writes bin numbers."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from bin_samples import INSTANCE, REF, bin_column, binned, filters
from group_samples import Errors, Run, Write, assert_valid
from mcp_coder_utils.tool_wrapper import ToolFailure
from set_samples import cached

from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    add_worksheet_filter,
)

Add = Callable[..., str]


@pytest.fixture
def add(run_tool: Run) -> Add:
    def call(path: Path, **fields: Any) -> str:
        return run_tool(
            add_worksheet_filter,
            AddWorksheetFilterInput,
            file_path=str(path),
            **{"worksheet_name": "Sheet 1", "field_name": "Size", **fields},
        )

    return call


@pytest.mark.parametrize("mode", ["include", "exclude"])
def test_start_values_are_written_as_numbers(
    add: Add, write_twb: Write, schema_errors: Errors, mode: str
) -> None:
    path = write_twb(binned())

    add(path, mode=mode, values=["500", "1000", "%null%"])

    assert filters(path) == ["1", "2", "%null%"]
    assert_valid(path, schema_errors)


@pytest.mark.parametrize("mode", ["include", "exclude"])
def test_equal_values_become_one_member(add: Add, write_twb: Write, mode: str) -> None:
    path = write_twb(binned())

    add(path, mode=mode, values=["500", "500.0"])

    assert filters(path) == ["1"]
    groupfilters = cached(path).getroot().iterfind(".//filter//groupfilter")
    assert "union" not in [g.get("function") for g in groupfilters]


def test_numbers_of_a_string_bin_are_not_quoted(add: Add, write_twb: Write) -> None:
    path = write_twb(binned(bin_column(datatype="string")))

    add(path, values=["500", "%null%"])

    assert filters(path) == ["1", "%null%"]


def test_a_shared_filter_is_translated_once_and_joined_as_stored(
    add: Add, write_twb: Write, schema_errors: Errors
) -> None:
    path = write_twb(binned())

    add(path, values=["500", "1000"], shared_worksheet_names=["Sheet 2"])

    assert filters(path) == filters(path, "Sheet 2") == ["1", "2"]
    assert_valid(path, schema_errors)


@pytest.mark.parametrize(
    "column",
    [
        bin_column(),
        bin_column(None, parameter=True),
        bin_column("abc"),
        bin_column(peg="100"),
    ],
    ids=["sized", "parameter", "unusable", "shifted"],
)
def test_joining_without_values_copies_the_numbers(
    add: Add, write_twb: Write, column: str
) -> None:
    stored = (
        f"<filter class='categorical' column='{REF}'>"
        f"<groupfilter function='member' level='{INSTANCE}' member='1' />"
        "</filter>"
    )
    marker = "          </datasource-dependencies>\n"
    twb = binned(column)
    assert marker in twb
    path = write_twb(twb.replace(marker, f"{marker}{stored}", 1))

    add(path, shared_worksheet_names=["Sheet 2"])

    assert filters(path) == filters(path, "Sheet 2") == ["1"]


_PARAMETER_ERROR = (
    "'Size' is sized by the parameter 'Step', so listed values would show other"
    " bins when it changes. Use mode 'all', or a range filter on 'Amount' with"
    " filter_type='quantitative' and apply_to='rows'."
)
_RANGE_ERROR = (
    "'Size' is a bin, which takes no range filter. Give the start values of its"
    " bins with filter_type='categorical', or filter the range of 'Amount' itself"
    " with apply_to='rows'."
)
_RANGE = {"filter_type": "quantitative", "min_value": "500", "max_value": "1000"}


@pytest.mark.parametrize(
    ("column", "fields", "error"),
    [
        pytest.param(
            bin_column(),
            {"values": ["600"]},
            "'600' is no start of a bin of 'Size' (size 500). Nearest: 500, 1000.",
            id="no-start",
        ),
        pytest.param(
            bin_column(),
            {"values": ["1,000"]},
            "'1,000' is not a number. A filter on the bin 'Size' (size 500) takes"
            " the start values of its bins, e.g. 0, 500.",
            id="no-number",
        ),
        pytest.param(
            bin_column(None, parameter=True),
            {"values": ["500"]},
            _PARAMETER_ERROR,
            id="parameter",
        ),
        pytest.param(
            bin_column("0"),
            {"values": ["500"], "mode": "exclude"},
            "'Size' has no usable bin size, so its bins have no start values. Set"
            " one with modify_field(bin_size=…).",
            id="unusable-size",
        ),
        pytest.param(
            bin_column(peg="100"),
            {"values": ["600"]},
            "The bins of 'Size' are shifted (peg 100), which Tableau's charts ignore,"
            " so listed values could show other bins. Use mode 'all', or filter a bin"
            " without a shift, made with add_bin.",
            id="shifted",
        ),
        pytest.param(
            bin_column(), {**_RANGE, "mode": "range"}, _RANGE_ERROR, id="range"
        ),
        pytest.param(
            bin_column(),
            {"filter_type": "quantitative", "mode": "min", "min_value": "500"},
            _RANGE_ERROR,
            id="min",
        ),
        pytest.param(
            bin_column(),
            {"filter_type": "quantitative", "mode": "max", "max_value": "500"},
            _RANGE_ERROR,
            id="max",
        ),
        pytest.param(
            bin_column(),
            {**_RANGE, "mode": "range", "apply_to": "rows"},
            _RANGE_ERROR,
            id="rows",
        ),
    ],
)
def test_refusals_change_nothing(
    add: Add,
    write_twb: Write,
    column: str,
    fields: dict[str, Any],
    error: str,
) -> None:
    path = write_twb(binned(column))
    before = path.read_bytes()

    with pytest.raises(ToolFailure) as failure:
        add(path, **fields)

    assert str(failure.value) == error
    assert path.read_bytes() == before
    assert cached(path).getroot().find(".//filter") is None


@pytest.mark.parametrize(
    "column",
    [bin_column(None, parameter=True), bin_column("abc"), bin_column(peg="100")],
    ids=["parameter", "unusable", "shifted"],
)
def test_mode_all_needs_no_start_values(
    add: Add, write_twb: Write, column: str
) -> None:
    path = write_twb(binned(column))

    reply = add(path, mode="all")

    assert reply.startswith("Added filter none:Size:ok on 'Sheet 1'.")


def test_min_of_a_bin_is_not_translated(add: Add, write_twb: Write) -> None:
    path = write_twb(binned())

    add(path, field_name="min:Size:qk", values=["600"])

    assert filters(path) == ["600"]
