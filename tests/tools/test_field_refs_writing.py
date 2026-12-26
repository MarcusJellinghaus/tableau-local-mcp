"""Writing tools that work on one datasource take a field in the long form a reply shows.

``[federated.a].[sum:Amount:qk]`` writes what ``sum:Amount:qk`` writes when it names the
tool's datasource; another or an unknown datasource is an error that changes nothing.
An action's field mappings follow the same rule, with one datasource per side.
"""

import asyncio
import shutil
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel
from two_datasources import TWO_DATASOURCES_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.actions import AddActionInput, tableau_add_action
from tableau_local_mcp.tools.annotations import (
    AddReferenceLineInput,
    tableau_add_reference_line,
)
from tableau_local_mcp.tools.encodings import AddEncodingInput, tableau_add_encoding
from tableau_local_mcp.tools.filters_datasource import (
    AddDatasourceFilterInput,
    tableau_add_datasource_filter,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddRelativeDateFilterInput,
    AddWorksheetFilterInput,
    tableau_add_relative_date_filter,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.tools.sorts import AddSortInput, tableau_add_sort
from tableau_local_mcp.tools.worksheets_combo import (
    CreateComboChartInput,
    tableau_create_combo_chart,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.tools.worksheets_modify import (
    ModifyWorksheetInput,
    tableau_modify_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

_SAMPLE = Path(__file__).parents[1] / "sample_workbooks" / "basic" / "demo.twbx"
_OBJECT_ID = "[__tableau_internal_object_id__]."


@dataclass(frozen=True)
class _Case:
    """One tool with the arguments that place a field, and where it writes the field."""

    tool: Callable[[Any], Coroutine[Any, Any, str]]
    model: type[BaseModel]
    fields: Callable[[str], dict[str, Any]]
    sheet: str
    written: Callable[[etree._Element], str]
    dependencies: bool = True


def _rows(ws: etree._Element) -> str:
    return ws.findtext("table/rows") or ""


def _color(ws: etree._Element) -> str:
    return str(ws.find(".//encodings/color").get("column"))  # type: ignore[union-attr]


def _measure_member(ws: etree._Element) -> str:
    member = ws.find(".//groupfilter[@function='member']")
    return str(member.get("member")).strip('"')  # type: ignore[union-attr]


def _combo_axis(ws: etree._Element) -> str:
    return str(ws.find(".//pane[@id='1']").get("y-axis-name"))  # type: ignore[union-attr]


def _filter_column(ws: etree._Element) -> str:
    return str(ws.find("table/view/filter").get("column"))  # type: ignore[union-attr]


def _reference_line(ws: etree._Element) -> str:
    return str(ws.find(".//reference-line").get("axis-column"))  # type: ignore[union-attr]


_NEW_SHEET = {"worksheet_name": "New", "datasource_name": "federated.a"}

_CASES = {
    "create-rows": _Case(
        tableau_create_worksheet,
        CreateWorksheetInput,
        lambda f: {**_NEW_SHEET, "rows": [f]},
        "New",
        _rows,
    ),
    "create-color": _Case(
        tableau_create_worksheet,
        CreateWorksheetInput,
        lambda f: {**_NEW_SHEET, "color": f},
        "New",
        _color,
    ),
    "create-measure-filter": _Case(
        tableau_create_worksheet,
        CreateWorksheetInput,
        lambda f: {**_NEW_SHEET, "measure_filter": [f]},
        "New",
        _measure_member,
    ),
    "combo": _Case(
        tableau_create_combo_chart,
        CreateComboChartInput,
        lambda f: {
            **_NEW_SHEET,
            "dimensions": ["Region"],
            "measure_1": f,
            "measure_2": "Amount",
        },
        "New",
        _combo_axis,
    ),
    "filter": _Case(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        lambda f: {
            "worksheet_name": "Sheet 1",
            "datasource_name": "federated.a",
            "field_name": f,
            "filter_type": "quantitative",
            "mode": "min",
            "min_value": "1",
        },
        "Sheet 1",
        _filter_column,
    ),
    "reference-line": _Case(
        tableau_add_reference_line,
        AddReferenceLineInput,
        lambda f: {"worksheet_name": "Sheet 1", "axis_field": f},
        "Sheet 1",
        _reference_line,
        dependencies=False,
    ),
    "encoding": _Case(
        tableau_add_encoding,
        AddEncodingInput,
        lambda f: {
            "worksheet_name": "Sheet 1",
            "encoding_type": "color",
            "field_name": f,
        },
        "Sheet 1",
        _color,
    ),
    "modify": _Case(
        tableau_modify_worksheet,
        ModifyWorksheetInput,
        lambda f: {"worksheet_name": "Sheet 1", "add_rows": [f], "clear_rows": True},
        "Sheet 1",
        _rows,
    ),
}


@pytest.fixture(params=list(_CASES))
def case(request: pytest.FixtureRequest) -> _Case:
    return _CASES[request.param]


def _cached(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _workbook(tmp_path: Path, name: str) -> Path:
    """A fresh copy of the two-datasource workbook, under its own name and cache key."""
    path = tmp_path / f"{name}.twb"
    path.write_text(TWO_DATASOURCES_TWB, encoding="utf-8")
    return path


def _run(case: _Case, path: Path, text: str, **extra: Any) -> None:
    params = case.model.model_validate(
        {"filepath": str(path), **case.fields(text), **extra}
    )
    asyncio.run(case.tool(params))


def _sheet(root: etree._Element, name: str) -> etree._Element:
    return next(w for w in root.iter("worksheet") if w.get("name") == name)


def _instances(ws: etree._Element) -> set[str]:
    """Names of the column-instances the sheet depends on in Sales."""
    deps = ws.findall(".//datasource-dependencies[@datasource='federated.a']")
    return {str(ci.get("name")) for d in deps for ci in d.findall("column-instance")}


def _write(case: _Case, tmp_path: Path, name: str, text: str) -> tuple[str, set[str]]:
    """Run the tool with ``text`` on a fresh workbook.

    Returns:
        (the reference written, the column-instance names of the sheet in Sales).
    """
    path = _workbook(tmp_path, name)
    _run(case, path, text)
    ws = _sheet(_cached(path), case.sheet)
    return case.written(ws), _instances(ws)


@pytest.mark.parametrize(
    "text", ["[federated.a].[sum:Amount:qk]", "[Sales].[sum:Amount:qk]"]
)
def test_long_form_of_own_datasource(case: _Case, tmp_path: Path, text: str) -> None:
    ref, instances = _write(case, tmp_path, "wb", text)
    assert ref == "[federated.a].[sum:Amount:qk]"
    if case.dependencies:
        assert "[sum:Amount:qk]" in instances


@pytest.mark.parametrize(
    ("long", "short", "expected"),
    [
        ("[federated.a].[Amount]", "Amount", "[federated.a].[sum:Amount:qk]"),
        ("[federated.a].[Cost]", "Cost", "[federated.a].[usr:Calculation_9:qk]"),
    ],
)
def test_long_form_finds_the_field_the_short_form_finds(
    case: _Case, tmp_path: Path, long: str, short: str, expected: str
) -> None:
    """The bracketed part is read like a plain name: caption before internal name."""
    written_long = _write(case, tmp_path, "long", long)
    written_short = _write(case, tmp_path, "short", short)
    assert written_long == written_short
    assert written_long[0] == expected
    if case.dependencies:
        assert expected.removeprefix("[federated.a].") in written_long[1]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (
            "[federated.b].[sum:Amount:qk]",
            r"^\[federated\.b\]\.\[sum:Amount:qk\] belongs to 'Plan', not 'Sales'\. "
            r"Set datasource_name\.$",
        ),
        (
            "[nope].[sum:Amount:qk]",
            r"^Unknown datasource \[nope\] in \[nope\]\.\[sum:Amount:qk\]\.$",
        ),
        ("foo:Amount:qk", r"^Field 'foo:Amount:qk' has the unknown prefix 'foo'\."),
        (
            "pcto:sum:Amount:qk",
            r"^Field 'pcto:sum:Amount:qk' has the unknown prefix 'pcto'\.",
        ),
        ("[federated.a].[:Measure Names]", r"\[federated\.a\]\.\[:Measure Names\]"),
    ],
)
def test_refused_field_changes_nothing(
    case: _Case, tmp_path: Path, text: str, message: str
) -> None:
    path = _workbook(tmp_path, "wb")
    before = etree.tostring(_parse_workbook(str(path)))
    with pytest.raises(ToolFailure, match=message):
        _run(case, path, text)
    assert etree.tostring(_cached(path)) == before


def test_measure_not_found_is_the_tools_own_error(case: _Case, tmp_path: Path) -> None:
    """``[:Measure Names]`` is no field: the tool's not-found error, not another one."""
    path = _workbook(tmp_path, "wb")
    with pytest.raises(ToolFailure) as caught:
        _run(case, path, "[federated.a].[:Measure Names]")
    assert "belongs to" not in str(caught.value)
    assert "Unknown datasource" not in str(caught.value)


def test_encoding_aggregation_on_long_form(tmp_path: Path) -> None:
    case = _CASES["encoding"]
    path = _workbook(tmp_path, "wb")
    _run(case, path, "[federated.a].[sum:Amount:qk]", aggregation="avg")
    ws = _sheet(_cached(path), "Sheet 1")
    assert _color(ws) == "[federated.a].[avg:Amount:qk]"
    assert "[avg:Amount:qk]" in _instances(ws)


def test_encoding_aggregation_on_other_datasource(tmp_path: Path) -> None:
    path = _workbook(tmp_path, "wb")
    before = etree.tostring(_parse_workbook(str(path)))
    with pytest.raises(ToolFailure, match="belongs to 'Plan', not 'Sales'"):
        _run(
            _CASES["encoding"], path, "[federated.b].[sum:Amount:qk]", aggregation="avg"
        )
    assert etree.tostring(_cached(path)) == before


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Size [cm]", "[federated.a].[sum:Size [cm]]:qk]"),
        ("sum:Cost:qk", "[federated.a].[sum:Cost:qk]"),
    ],
)
def test_create_worksheet_writes_the_column_name(
    tmp_path: Path, text: str, expected: str
) -> None:
    """A qualifier reading looks the name up as internal name first, so ``Cost`` is [Cost]."""
    ref, instances = _write(_CASES["create-rows"], tmp_path, "wb", text)
    assert ref == expected
    assert expected.removeprefix("[federated.a].") in instances


def _object_id_sample(tmp_path: Path) -> tuple[Path, str, str]:
    """Copy the sample.

    Returns:
        (its path, its datasource name, the object-id column's last name without brackets).
    """
    path = tmp_path / "demo.twbx"
    shutil.copy(_SAMPLE, path)
    root = _parse_workbook(str(path)).getroot()
    ds = root.find("./datasources/datasource")
    assert ds is not None
    column = next(
        c for c in ds.iter("column") if c.get("name", "").startswith(_OBJECT_ID)
    )
    last = column.get("name", "").removeprefix(_OBJECT_ID)
    return path, ds.get("name", ""), last[1:-1]


@pytest.mark.parametrize("form", ["internal", "long"])
def test_create_worksheet_with_object_id_column(tmp_path: Path, form: str) -> None:
    path, ds_name, table = _object_id_sample(tmp_path)
    instance = f"{_OBJECT_ID}[cnt:{table}:qk]"
    text = f"{_OBJECT_ID}[{table}]" if form == "internal" else f"[{ds_name}].{instance}"
    asyncio.run(
        tableau_create_worksheet(
            CreateWorksheetInput.model_validate(
                {"filepath": str(path), "worksheet_name": "New", "rows": [text]}
            )
        )
    )
    ws = _sheet(_cached(path), "New")
    assert _rows(ws) == f"[{ds_name}].{instance}"
    names = {str(ci.get("name")) for ci in ws.iter("column-instance")}
    assert instance in names


def _add_action(path: Path, mappings: dict[str, str]) -> etree._Element:
    """Add a filter action from Sheet 1 (Sales) to Sheet 2 (Plan) on ``Dash``.

    Returns:
        The new ``<action>``.
    """
    params = AddActionInput.model_validate(
        {
            "filepath": str(path),
            "dashboard_name": "Dash",
            "action_name": "A",
            "action_type": "filter",
            "source_worksheets": ["Sheet 1"],
            "target_worksheets": ["Sheet 2"],
            "field_mappings": mappings,
        }
    )
    asyncio.run(tableau_add_action(params))
    action = _cached(path).find("actions/action")
    assert action is not None
    return action


def _field_captions(action: etree._Element) -> str:
    param = action.find("command/param[@name='field-captions']")
    assert param is not None
    return str(param.get("value"))


def test_action_mapping_writes_each_side_with_its_datasource(tmp_path: Path) -> None:
    path = _workbook(tmp_path, "wb")
    action = _add_action(
        path, {"[federated.a].[none:Region:nk]": "[federated.b].[Amount]"}
    )
    link = action.find("link")
    assert link is not None
    target = quote("[federated.b].[sum:Amount:qk]", safe="")
    assert link.get("expression") == (
        f"tsl:Dash?{target}~s0=<[federated.a].[none:Region:nk]~na>"
    )


def test_action_field_captions_are_the_source_captions(tmp_path: Path) -> None:
    path = _workbook(tmp_path, "wb")
    action = _add_action(
        path,
        {"[federated.a].[none:Region:nk]": "Amount", "[Calculation_9]": "Amount"},
    )
    assert _field_captions(action) == "Region,Cost"


@pytest.mark.parametrize(
    ("mappings", "message"),
    [
        (
            {"[federated.b].[Amount]": "Amount"},
            r"^\[federated\.b\]\.\[Amount\] belongs to 'Plan', not 'Sales'\.$",
        ),
        (
            {"Region": "[federated.a].[Amount]"},
            r"^\[federated\.a\]\.\[Amount\] belongs to 'Sales', not 'Plan'\.$",
        ),
        (
            {"[nope].[Region]": "Amount"},
            r"^Unknown datasource \[nope\] in \[nope\]\.\[Region\]\.$",
        ),
        (
            {"Region": "[nope].[Amount]"},
            r"^Unknown datasource \[nope\] in \[nope\]\.\[Amount\]\.$",
        ),
        (
            {"foo:Amount:qk": "Amount"},
            r"^Field 'foo:Amount:qk' has the unknown prefix 'foo'\.",
        ),
        (
            {"Region": "foo:Amount:qk"},
            r"^Field 'foo:Amount:qk' has the unknown prefix 'foo'\.",
        ),
    ],
)
def test_refused_action_mapping_changes_nothing(
    tmp_path: Path, mappings: dict[str, str], message: str
) -> None:
    path = _workbook(tmp_path, "wb")
    before = etree.tostring(_parse_workbook(str(path)))
    with pytest.raises(ToolFailure, match=message):
        _add_action(path, mappings)
    assert etree.tostring(_cached(path)) == before


def _sheet_1_view(path: Path) -> etree._Element:
    view = _sheet(_cached(path), "Sheet 1").find("table/view")
    assert view is not None
    return view


def _add_sort(path: Path, **fields: Any) -> None:
    params = AddSortInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1", **fields}
    )
    asyncio.run(tableau_add_sort(params))


def _add_relative_date_filter(path: Path, field_name: str) -> None:
    params = AddRelativeDateFilterInput.model_validate(
        {
            "filepath": str(path),
            "worksheet_name": "Sheet 1",
            "field_name": field_name,
            "period_type": "months",
            "range_type": "current",
        }
    )
    asyncio.run(tableau_add_relative_date_filter(params))


def _add_datasource_filter(path: Path, field_name: str) -> None:
    params = AddDatasourceFilterInput.model_validate(
        {
            "filepath": str(path),
            "datasource_name": "federated.a",
            "field_name": field_name,
            "min_value": "1",
        }
    )
    asyncio.run(tableau_add_datasource_filter(params))


def test_natural_sort_on_name_with_bracket(tmp_path: Path) -> None:
    path = _workbook(tmp_path, "wb")
    _add_sort(path, field_name="Size [cm]", sort_type="natural")
    view = _sheet_1_view(path)
    sort = view.find("natural-sort")
    assert sort is not None
    assert sort.get("column") == "[federated.a].[sum:Size [cm]]:qk]"
    assert "[sum:Size [cm]]:qk]" in _instances(_sheet(_cached(path), "Sheet 1"))


def test_field_sort_by_name_with_bracket(tmp_path: Path) -> None:
    path = _workbook(tmp_path, "wb")
    _add_sort(path, field_name="Region", sort_type="field", sort_by_field="Size [cm]")
    sort = _sheet_1_view(path).find("computed-sort")
    assert sort is not None
    assert sort.get("using") == "[federated.a].[sum:Size [cm]]:qk]"
    assert "[sum:Size [cm]]:qk]" in _instances(_sheet(_cached(path), "Sheet 1"))


def test_sort_takes_the_caption_before_another_fields_internal_name(
    tmp_path: Path,
) -> None:
    """``Cost`` is the caption of [Calculation_9]; [Cost] listed first must not win."""
    path = _workbook(tmp_path, "wb")
    tree = etree.parse(str(path))
    ds = tree.find("datasources/datasource[@name='federated.a']")
    assert ds is not None
    cost = ds.find("column[@name='[Cost]']")
    calc = ds.find("column[@name='[Calculation_9]']")
    assert cost is not None
    assert calc is not None
    calc.addprevious(cost)
    tree.write(str(path), encoding="utf-8", xml_declaration=True)

    _add_sort(path, field_name="Cost", sort_type="natural")
    _run(_CASES["create-rows"], path, "Cost")

    sort = _sheet_1_view(path).find("natural-sort")
    assert sort is not None
    assert sort.get("column") == "[federated.a].[usr:Calculation_9:qk]"
    assert sort.get("column") == _rows(_sheet(_cached(path), "New"))
    assert "[usr:Calculation_9:qk]" in _instances(_sheet(_cached(path), "Sheet 1"))


def test_relative_date_filter_on_name_with_bracket(tmp_path: Path) -> None:
    path = _workbook(tmp_path, "wb")
    _add_relative_date_filter(path, "Due [x]")
    filt = _sheet_1_view(path).find("filter[@class='relative-date']")
    assert filt is not None
    assert filt.get("column") == "[federated.a].[none:Due [x]]:qk]"
    assert "[none:Due [x]]:qk]" in _instances(_sheet(_cached(path), "Sheet 1"))


@pytest.mark.parametrize(
    "add",
    [
        lambda path, text: _add_sort(path, field_name=text),
        _add_relative_date_filter,
        _add_datasource_filter,
    ],
    ids=["sort", "relative-date-filter", "datasource-filter"],
)
def test_long_form_is_not_found_where_refused(
    tmp_path: Path, add: Callable[[Path, str], None]
) -> None:
    """These tools look up a plain field only, so the long form is their not-found error."""
    path = _workbook(tmp_path, "wb")
    before = etree.tostring(_parse_workbook(str(path)))
    with pytest.raises(
        ToolFailure, match=r"^Field '\[federated\.a\]\.\[Amount\]' not found"
    ):
        add(path, "[federated.a].[Amount]")
    assert etree.tostring(_cached(path)) == before
