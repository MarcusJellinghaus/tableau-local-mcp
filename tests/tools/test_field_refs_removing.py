"""Removing filters and sorts and the dashboard filter match the datasource the input names.

``Sheet 1`` (a sheet of Sales) filters and sorts on ``Amount`` of both datasources, so
``[federated.b].[sum:Amount:qk]`` must hit only Plan's, ``sum:Amount:qk`` only Sales's
and plain ``Amount`` both. An unknown datasource is an error that changes nothing.
"""

import asyncio
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from two_datasources import TWO_DATASOURCES_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    tableau_add_dashboard_item,
)
from tableau_local_mcp.tools.filters_datasource import (
    RemoveDatasourceFilterInput,
    tableau_remove_datasource_filter,
)
from tableau_local_mcp.tools.filters_worksheet import (
    RemoveWorksheetFilterInput,
    tableau_remove_worksheet_filter,
)
from tableau_local_mcp.tools.sorts import RemoveSortInput, tableau_remove_sort
from tableau_local_mcp.workbook_io import _check_path

_SALES_AMOUNT = "[federated.a].[sum:Amount:qk]"
_PLAN_AMOUNT = "[federated.b].[sum:Amount:qk]"
_PLAN_TARGET = "[federated.b].[usr:Calculation_7:qk]"
_SALES_SIZE = "[federated.a].[sum:Size [cm]]:qk]"
_SHEET_COLUMNS = [_SALES_AMOUNT, _PLAN_AMOUNT, _PLAN_TARGET, _SALES_SIZE]
_DS_COLUMNS = ["[Amount]", "[Size [cm]]]"]


def _workbook(tmp_path: Path) -> Path:
    """Write the workbook with filters and sorts on ``Sheet 1`` and filters on Sales.

    Returns:
        The path of the workbook.
    """
    root = etree.fromstring(TWO_DATASOURCES_TWB.encode("utf-8"))
    view = _sheet(root, "Sheet 1").find("table/view")
    assert view is not None
    aggregation = view.find("aggregation")
    assert aggregation is not None
    for column in _SHEET_COLUMNS:
        aggregation.addprevious(_quantitative_filter(column))
    for column in _SHEET_COLUMNS:
        sort = etree.Element("natural-sort", column=column, direction="ASC")
        aggregation.addprevious(sort)
    sales = _datasource(root, "federated.a")
    for column in _DS_COLUMNS:
        sales.append(_quantitative_filter(column))
    path = tmp_path / "wb.twb"
    path.write_bytes(etree.tostring(root, xml_declaration=True, encoding="utf-8"))
    return path


def _quantitative_filter(column: str) -> etree._Element:
    attrib = {"class": "quantitative", "column": column, "included-values": "all"}
    return etree.Element("filter", attrib)


def _cached(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _sheet(root: etree._Element, name: str) -> etree._Element:
    return next(w for w in root.iter("worksheet") if w.get("name") == name)


def _datasource(root: etree._Element, name: str) -> etree._Element:
    return next(
        d for d in root.findall("./datasources/datasource") if d.get("name") == name
    )


def _sheet_filters(path: Path) -> list[str]:
    ws = _sheet(_cached(path), "Sheet 1")
    return [str(f.get("column")) for f in ws.findall(".//filter")]


def _sheet_sorts(path: Path) -> list[str]:
    ws = _sheet(_cached(path), "Sheet 1")
    return [str(s.get("column")) for s in ws.findall("table/view/natural-sort")]


def _ds_filters(path: Path) -> list[str]:
    sales = _datasource(_cached(path), "federated.a")
    return [str(f.get("column")) for f in sales.findall("filter")]


def _remove_filter(path: Path, field: str) -> None:
    params = RemoveWorksheetFilterInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1", "field_name": field}
    )
    asyncio.run(tableau_remove_worksheet_filter(params))


def _remove_sort(path: Path, field: str) -> None:
    params = RemoveSortInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1", "field_name": field}
    )
    asyncio.run(tableau_remove_sort(params))


def _remove_ds_filter(path: Path, field: str) -> None:
    params = RemoveDatasourceFilterInput.model_validate(
        {"filepath": str(path), "datasource_name": "Sales", "field_name": field}
    )
    asyncio.run(tableau_remove_datasource_filter(params))


def _dashboard_filter(path: Path, field: str) -> None:
    params = AddDashboardItemInput.model_validate(
        {
            "filepath": str(path),
            "dashboard_name": "Dash",
            "item_type": "filter",
            "worksheet_name": "Sheet 1",
            "field_name": field,
        }
    )
    asyncio.run(tableau_add_dashboard_item(params))


def _filter_cards(path: Path) -> list[str]:
    root = _cached(path)
    return [
        str(z.get("param")) for z in root.iter("zone") if z.get("type-v2") == "filter"
    ]


_REMOVED = [
    (_PLAN_AMOUNT, [_PLAN_AMOUNT]),
    ("sum:Amount:qk", [_SALES_AMOUNT]),
    ("Amount", [_SALES_AMOUNT, _PLAN_AMOUNT]),
    ("[Plan].[Target]", [_PLAN_TARGET]),
    ("Size [cm]", [_SALES_SIZE]),
]


@pytest.mark.parametrize(("field", "removed"), _REMOVED)
def test_remove_worksheet_filter(
    tmp_path: Path, field: str, removed: list[str]
) -> None:
    path = _workbook(tmp_path)
    _remove_filter(path, field)
    assert _sheet_filters(path) == [c for c in _SHEET_COLUMNS if c not in removed]


@pytest.mark.parametrize(("field", "removed"), _REMOVED)
def test_remove_sort(tmp_path: Path, field: str, removed: list[str]) -> None:
    path = _workbook(tmp_path)
    _remove_sort(path, field)
    assert _sheet_sorts(path) == [c for c in _SHEET_COLUMNS if c not in removed]


def test_remove_worksheet_filter_unknown_datasource(tmp_path: Path) -> None:
    path = _workbook(tmp_path)
    with pytest.raises(ToolFailure) as caught:
        _remove_filter(path, "[nope].[Amount]")
    assert str(caught.value) == "Unknown datasource [nope] in [nope].[Amount]."
    assert _sheet_filters(path) == _SHEET_COLUMNS


def test_remove_sort_unknown_datasource(tmp_path: Path) -> None:
    path = _workbook(tmp_path)
    with pytest.raises(ToolFailure) as caught:
        _remove_sort(path, "[nope].[Amount]")
    assert str(caught.value) == "Unknown datasource [nope] in [nope].[Amount]."
    assert _sheet_sorts(path) == _SHEET_COLUMNS


@pytest.mark.parametrize(
    ("field", "removed"),
    [("[federated.a].[Amount]", "[Amount]"), ("Size [cm]", "[Size [cm]]]")],
)
def test_remove_datasource_filter(tmp_path: Path, field: str, removed: str) -> None:
    path = _workbook(tmp_path)
    _remove_ds_filter(path, field)
    assert _ds_filters(path) == [c for c in _DS_COLUMNS if c != removed]


@pytest.mark.parametrize(
    ("field", "message"),
    [
        (
            "[federated.b].[Amount]",
            "[federated.b].[Amount] belongs to 'Plan', not 'Sales'. "
            "Set datasource_name.",
        ),
        ("[nope].[Amount]", "Unknown datasource [nope] in [nope].[Amount]."),
    ],
)
def test_remove_datasource_filter_refuses_datasource(
    tmp_path: Path, field: str, message: str
) -> None:
    path = _workbook(tmp_path)
    with pytest.raises(ToolFailure) as caught:
        _remove_ds_filter(path, field)
    assert str(caught.value) == message
    assert _ds_filters(path) == _DS_COLUMNS


@pytest.mark.parametrize("field", [_SALES_AMOUNT, _PLAN_AMOUNT])
def test_dashboard_filter_takes_card_of_named_datasource(
    tmp_path: Path, field: str
) -> None:
    path = _workbook(tmp_path)
    _dashboard_filter(path, field)
    assert _filter_cards(path) == [field]


def test_dashboard_filter_unknown_datasource(tmp_path: Path) -> None:
    path = _workbook(tmp_path)
    with pytest.raises(ToolFailure) as caught:
        _dashboard_filter(path, "[nope].[Amount]")
    assert str(caught.value) == "Unknown datasource [nope] in [nope].[Amount]."
    assert _filter_cards(path) == []
