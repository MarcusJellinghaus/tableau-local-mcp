"""The tools on the unmodified 18.1 sample write the forms its manifest declares."""

from collections.abc import Callable
from pathlib import Path

import pytest
from check_samples import Damage
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools.filters_worksheet import (
    AddRelativeDateFilterInput,
    tableau_add_relative_date_filter,
)
from tableau_local_mcp.workbook_io import _check_path

Run = Callable[..., str]
MANIFEST = "<document-format-change-manifest>"


def _cached(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _add_date_filter(run_tool: Run, path: Path) -> etree._Element:
    """Add a relative date filter on Order Date to Sheet 1; return the filter."""
    run_tool(
        tableau_add_relative_date_filter,
        AddRelativeDateFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Order Date",
        period_type="months",
        range_type="current",
    )
    filt = _cached(path).find(
        "worksheets/worksheet[@name='Sheet 1']/table/view/filter[@class='relative-date']"
    )
    assert filt is not None
    return filt


def test_date_filter_without_entry_writes_period_type(
    damage: Damage, run_tool: Run
) -> None:
    path = damage()
    filt = _add_date_filter(run_tool, path)

    assert filt.get("period-type") == "month"
    assert filt.get("period-type-v2") is None
    kinds = {f.kind for f in check_root(_cached(path))}
    assert not kinds & {"schema", "date-filter"}


@pytest.mark.parametrize("entry", ["ISO8601PeriodTypes", "ManifestByVersion"])
def test_date_filter_with_entry_writes_period_type_v2(
    damage: Damage, run_tool: Run, entry: str
) -> None:
    path = damage((MANIFEST, f"{MANIFEST}<{entry} />"))
    filt = _add_date_filter(run_tool, path)

    assert filt.get("period-type-v2") == "month"
    assert filt.get("period-type") is None
