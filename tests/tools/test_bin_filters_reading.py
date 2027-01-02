"""``list_filters`` and ``describe`` on a bin: they show start values, not numbers."""

from pathlib import Path

import pytest
from bin_samples import INSTANCE, NAME, REF, bin_column, binned
from group_samples import Run, Write
from lxml import etree

from tableau_local_mcp.describe.markdown import _describe_markdown
from tableau_local_mcp.tools.filters import ListFiltersInput, list_filters
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    add_worksheet_filter,
)

_DEPS_END = "          </datasource-dependencies>\n"


def _member(value: str) -> str:
    return f"<groupfilter function='member' level='{INSTANCE}' member='{value}' />"


def _range(low: str, high: str) -> str:
    return (
        f"<groupfilter function='range' level='{INSTANCE}' from='{low}' to='{high}' />"
    )


def _union(*kids: str) -> str:
    return f"<groupfilter function='union'>{''.join(kids)}</groupfilter>"


def _except(kid: str) -> str:
    return (
        "<groupfilter function='except'>"
        f"<groupfilter function='level-members' level='{INSTANCE}' />{kid}"
        "</groupfilter>"
    )


def _stored(groupfilter: str, column: str | None = None, ref: str = REF) -> str:
    """Return the binned workbook with a stored filter on ``Sheet 1``."""
    twb = binned(column)
    assert _DEPS_END in twb
    filt = f"<filter class='categorical' column='{ref}'>{groupfilter}</filter>"
    return twb.replace(_DEPS_END, f"{_DEPS_END}{filt}", 1)


def _listed(run_tool: Run, path: Path, sheet: str | None = None) -> str:
    return run_tool(
        list_filters, ListFiltersInput, file_path=str(path), worksheet_name=sheet
    )


def _described(path: Path) -> list[str]:
    """Return the filter lines ``describe`` writes, from the filter on."""
    lines = _describe_markdown(etree.parse(path).getroot(), "demo.twb").splitlines()
    return [
        line
        for line in lines
        if line.startswith(("- filter ", "  - include ", "  - exclude "))
    ]


@pytest.mark.parametrize(
    ("mode", "count", "values"),
    [
        ("include", "3 values", "include (3): 500, 1000, %null%"),
        ("exclude", "excludes 3 values", "exclude (3): 500, 1000, %null%"),
    ],
)
def test_written_start_values_are_read_back(
    run_tool: Run, write_twb: Write, mode: str, count: str, values: str
) -> None:
    path = write_twb(binned())
    run_tool(
        add_worksheet_filter,
        AddWorksheetFilterInput,
        file_path=str(path),
        worksheet_name="Sheet 1",
        field_name=NAME,
        mode=mode,
        values=["%null%", "1000", "500"],
    )

    assert count in _listed(run_tool, path)
    assert values in _listed(run_tool, path, "Sheet 1")


@pytest.mark.parametrize(
    ("groupfilter", "count", "details"),
    [
        pytest.param(
            _union(_member("%null%"), _range("2", "5"), _member("1")),
            "(categorical, 6 values)",
            "include (3): 500, 1000 to 2500, %null%",
            id="union",
        ),
        pytest.param(
            _except(_union(_range("2", "5"), _member("1"))),
            "(categorical, excludes 5 values)",
            "exclude (2): 500, 1000 to 2500",
            id="except",
        ),
        pytest.param(
            _except(_range("2", "5")),
            "(categorical, excludes 4 values)",
            "exclude (1): 1000 to 2500",
            id="except-range",
        ),
        pytest.param(
            _range("2", "5"),
            "(categorical, 4 values)",
            "include (1): 1000 to 2500",
            id="top-level",
        ),
    ],
)
def test_ranges_are_read(
    run_tool: Run, write_twb: Write, groupfilter: str, count: str, details: str
) -> None:
    path = write_twb(_stored(groupfilter))

    assert count in _listed(run_tool, path)
    reply = _listed(run_tool, path, "Sheet 1")
    assert details in reply
    assert "function range" not in reply


def test_describe_sorts_by_number_with_null_last(write_twb: Write) -> None:
    path = write_twb(_stored(_union(_member("%null%"), _range("4", "5"), _member("1"))))

    assert _described(path)[1:] == [
        "  - include 500",
        "  - include 2000 to 2500",
        "  - include %null%",
    ]


@pytest.mark.parametrize(
    "column",
    [bin_column(None, parameter=True), bin_column("abc"), bin_column(peg="100")],
    ids=["parameter", "unusable", "shifted"],
)
def test_without_start_values_the_numbers_are_named(
    run_tool: Run, write_twb: Write, column: str
) -> None:
    path = write_twb(_stored(_union(_member("2"), _member("1")), column))

    expected = "include (2): bin number 1, bin number 2"
    assert expected in _listed(run_tool, path, "Sheet 1")
    assert _described(path)[1:] == [
        "  - include bin number 1",
        "  - include bin number 2",
    ]


def test_a_missing_definition_names_the_numbers(
    run_tool: Run, write_twb: Write
) -> None:
    twb = _stored(_member("2"), "")
    path = write_twb(twb.replace(_DEPS_END, f"{bin_column()}\n{_DEPS_END}", 1))

    assert "include (1): bin number 2" in _listed(run_tool, path, "Sheet 1")


def test_a_value_that_is_no_whole_number_stays_as_stored(
    run_tool: Run, write_twb: Write
) -> None:
    long = "9" * 5000
    path = write_twb(_stored(_union(_member("1.5"), _member(long), _member("1"))))

    reply = _listed(run_tool, path, "Sheet 1")

    assert "500, 1.5, " in " ".join(reply.split())
    assert long in reply


def test_min_of_a_bin_is_shown_as_stored(run_tool: Run, write_twb: Write) -> None:
    ref = f"[federated.sales].[min:{NAME}:qk]"
    path = write_twb(_stored(_member("600"), ref=ref))

    assert "include (1): 600" in _listed(run_tool, path, "Sheet 1")


def test_a_datasource_filter_on_a_bin_is_shown_as_stored(
    run_tool: Run, write_twb: Write
) -> None:
    filt = f"<filter class='categorical' column='{INSTANCE}'>{_member('2')}</filter>"
    path = write_twb(binned(f"{bin_column()}{filt}"))

    assert "include (1): 2" in _listed(run_tool, path, "Sheet 1")
    assert _described(path) == ["  - include 2"]
