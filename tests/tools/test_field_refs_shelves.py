"""Modify shelves and set axis take a field of any datasource of the workbook.

A sheet may blend two datasources, so ``[federated.b].[sum:Amount:qk]`` on ``Blend``
(a sheet of Sales) is written as given. Modify shelves also keeps table-calc forms; an unknown
datasource or prefix is an error that changes nothing.
"""

import asyncio
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from two_datasources import TWO_DATASOURCES_TWB

from tableau_local_mcp import state
from tableau_local_mcp.field_refs import _TABLE_CALC_PREFIXES
from tableau_local_mcp.tools.formatting import ModifyAxisInput, modify_axis
from tableau_local_mcp.tools.worksheet_shelves import (
    ModifyShelvesInput,
    modify_shelves,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook


def _workbook(tmp_path: Path) -> Path:
    path = tmp_path / "wb.twb"
    path.write_text(TWO_DATASOURCES_TWB, encoding="utf-8")
    return path


def _cached(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _sheet(root: etree._Element, name: str) -> etree._Element:
    return next(w for w in root.iter("worksheet") if w.get("name") == name)


def _reorder(path: Path, rows: list[str], sheet: str = "Blend") -> etree._Element:
    """Put ``rows`` on the Rows shelf of ``sheet``.

    Returns:
        The worksheet after the change.
    """
    params = ModifyShelvesInput.model_validate(
        {"file_path": str(path), "worksheet_name": sheet, "rows": rows}
    )
    asyncio.run(modify_shelves(params))
    return _sheet(_cached(path), sheet)


def _instances(ws: etree._Element, ds_name: str) -> dict[str, etree._Element]:
    """The column-instances the sheet depends on in ``ds_name``, by name."""
    deps = ws.findall(f".//datasource-dependencies[@datasource='{ds_name}']")
    return {
        str(ci.get("name")): ci for d in deps for ci in d.findall("column-instance")
    }


def test_reorder_fields_of_both_datasources(tmp_path: Path) -> None:
    ws = _reorder(
        _workbook(tmp_path),
        ["[federated.a].[none:Region:nk]", "[federated.b].[sum:Amount:qk]"],
    )
    assert ws.findtext("table/rows") == (
        "([federated.a].[none:Region:nk] / [federated.b].[sum:Amount:qk])"
    )
    assert "[none:Region:nk]" in _instances(ws, "federated.a")
    assert "[sum:Amount:qk]" in _instances(ws, "federated.b")


def test_reorder_writes_internal_name_for_caption(tmp_path: Path) -> None:
    ws = _reorder(_workbook(tmp_path), ["[Plan].[sum:Amount:qk]"])
    assert ws.findtext("table/rows") == "[federated.b].[sum:Amount:qk]"
    assert "[sum:Amount:qk]" in _instances(ws, "federated.b")


@pytest.mark.parametrize(
    ("text", "ds_name", "instance"),
    [
        ("pcto:sum:Amount:qk", "federated.a", "[pcto:sum:Amount:qk]"),
        ("[federated.b].[pcto:sum:Amount:qk]", "federated.b", "[pcto:sum:Amount:qk]"),
        (
            "[federated.a].[pcto:sum:Amount:qk:2]",
            "federated.a",
            "[pcto:sum:Amount:qk:2]",
        ),
    ],
)
def test_reorder_keeps_table_calc_form(
    tmp_path: Path, text: str, ds_name: str, instance: str
) -> None:
    ws = _reorder(_workbook(tmp_path), [text])
    assert ws.findtext("table/rows") == f"[{ds_name}].{instance}"
    ci = _instances(ws, ds_name)[instance]
    assert ci.get("derivation") == "Sum"
    assert ci.get("column") == "[Amount]"


@pytest.mark.parametrize("prefix", sorted(_TABLE_CALC_PREFIXES))
def test_reorder_accepts_every_table_calc_prefix(tmp_path: Path, prefix: str) -> None:
    text = f"[federated.a].[{prefix}:sum:Amount:qk]"
    ws = _reorder(_workbook(tmp_path), [text])
    assert ws.findtext("table/rows") == text
    ci = _instances(ws, "federated.a")[f"[{prefix}:sum:Amount:qk]"]
    assert ci.get("derivation") == "Sum"


def test_reorder_name_with_colon_and_dot(tmp_path: Path) -> None:
    text = "[federated.a].[sum:Ratio: A.B:qk]"
    ws = _reorder(_workbook(tmp_path), [text])
    assert ws.findtext("table/rows") == text
    assert "[sum:Ratio: A.B:qk]" in _instances(ws, "federated.a")


def test_reorder_keeps_parameter_ref(tmp_path: Path) -> None:
    ws = _reorder(_workbook(tmp_path), ["[Parameters].[Parameter 1]"])
    assert ws.findtext("table/rows") == "[Parameters].[Parameter 1]"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (
            "[nope].[Amount]",
            r"^Unknown datasource \[nope\] in \[nope\]\.\[Amount\]\. "
            r"describe_workbook shows the names\.$",
        ),
        ("foo:Amount:qk", r"^Field 'foo:Amount:qk' has the unknown prefix 'foo'\."),
        (
            "foo:sum:Amount:qk",
            r"^Field 'foo:sum:Amount:qk' has the unknown prefix 'foo'\.",
        ),
        (
            "[federated.b].[foo:sum:Amount:qk]",
            r"^Field '\[federated\.b\]\.\[foo:sum:Amount:qk\]' has the unknown "
            r"prefix 'foo'\.",
        ),
        (
            "[federated.a].[:Measure Names]",
            r"^Field '\[federated\.a\]\.\[:Measure Names\]' not found",
        ),
    ],
)
def test_reorder_refused_changes_nothing(
    tmp_path: Path, text: str, message: str
) -> None:
    path = _workbook(tmp_path)
    before = etree.tostring(_parse_workbook(str(path)))
    with pytest.raises(ToolFailure, match=message):
        _reorder(path, [text])
    assert etree.tostring(_cached(path)) == before


def _modify_axis(path: Path, field: str, sheet: str = "Blend", **extra: Any) -> None:
    params = ModifyAxisInput.model_validate(
        {
            "file_path": str(path),
            "worksheet_name": sheet,
            "field_name": field,
            "fixed_range_min": 0,
            **extra,
        }
    )
    asyncio.run(modify_axis(params))


def _space_fields(ws: etree._Element) -> list[tuple[str | None, str | None]]:
    return [
        (enc.get("field"), enc.get("scope"))
        for enc in ws.iterfind("table/style/style-rule/encoding[@attr='space']")
    ]


def test_modify_axis_on_field_of_second_datasource(tmp_path: Path) -> None:
    path = _workbook(tmp_path)
    _modify_axis(path, "[federated.b].[sum:Amount:qk]")
    ws = _sheet(_cached(path), "Blend")
    assert _space_fields(ws) == [("[federated.b].[sum:Amount:qk]", "rows")]


def test_modify_axis_plain_name_on_own_sheet(tmp_path: Path) -> None:
    path = _workbook(tmp_path)
    _modify_axis(path, "Amount", sheet="Sheet 1")
    ws = _sheet(_cached(path), "Sheet 1")
    assert _space_fields(ws) == [("[federated.a].[sum:Amount:qk]", "rows")]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (
            "[nope].[sum:Amount:qk]",
            r"^Unknown datasource \[nope\] in \[nope\]\.\[sum:Amount:qk\]\. "
            r"describe_workbook shows the names\.$",
        ),
        (
            "[Parameters].[Parameter 1]",
            r"^\[Parameters\]\.\[Parameter 1\] is a parameter, not a field of the "
            r"sheet\.$",
        ),
        (
            "pcto:sum:Amount:qk",
            r"^Field 'pcto:sum:Amount:qk' has the unknown prefix 'pcto'\.",
        ),
    ],
)
def test_modify_axis_refused_changes_nothing(
    tmp_path: Path, text: str, message: str
) -> None:
    path = _workbook(tmp_path)
    before = etree.tostring(_parse_workbook(str(path)))
    with pytest.raises(ToolFailure, match=message):
        _modify_axis(path, text)
    assert etree.tostring(_cached(path)) == before
