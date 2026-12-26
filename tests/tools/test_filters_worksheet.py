"""Tests for the tools that add and remove worksheet filters."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools import filters_worksheet as fw
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

_DS = "federated.region_data"

_COLUMNS = """
      <column caption='Sales' datatype='real' name='[Sales]' role='measure' type='quantitative' />
      <column caption='Sales Target' datatype='real' name='[Sales Target]' role='measure' type='quantitative' />
      <column caption='Profit Ratio' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='SUM([Sales]) / SUM([Sales Target])' />
      </column>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
      <column caption='Year' datatype='integer' name='[Year]' role='dimension' type='ordinal' />
"""


def _twb(view_children: str) -> str:
    return f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>{_COLUMNS}    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
          <datasource-dependencies datasource='{_DS}' />
{view_children}
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def _filter(column: str) -> str:
    return f"          <filter class='categorical' column='[{_DS}].[{column}]' />"


_TWO_DS_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='First' name='federated.a'>
      <column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
    <datasource caption='Second' name='federated.b'>
      <column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasource-dependencies datasource='federated.a' />
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def _view(path: Path) -> etree._Element:
    view = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find(".//worksheet//view")
    )
    assert view is not None
    return view


def _columns(path: Path) -> list[str]:
    return [f.get("column", "") for f in _view(path).findall("filter")]


def _remove(run_tool: Callable[..., str], path: Path, field: str) -> str:
    return run_tool(
        fw.tableau_remove_worksheet_filter,
        fw.RemoveWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name=field,
    )


def _add_relative(run_tool: Callable[..., str], path: Path, **fields: object) -> str:
    args: dict[str, object] = {
        "filepath": str(path),
        "worksheet_name": "Sheet 1",
        "field_name": "Order Date",
        "period_type": "months",
        "range_type": "last",
        "range_n": 3,
    }
    args.update(fields)
    return run_tool(
        fw.tableau_add_relative_date_filter, fw.AddRelativeDateFilterInput, **args
    )


# --- tableau_remove_worksheet_filter ---------------------------------------


def test_remove_does_not_touch_similar_names(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(_filter("sum:Sales:qk") + "\n" + _filter("sum:Sales Target:qk"))
    )
    reply = _remove(run_tool, path, "Sales")

    assert not reply.startswith("Error"), reply
    assert _columns(path) == [f"[{_DS}].[sum:Sales Target:qk]"]


def test_remove_does_not_match_the_datasource_name(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(_filter("sum:Sales:qk")))
    reply = _remove(run_tool, path, "Region")

    assert reply == "No matching filters found."
    assert (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .findall(".//view/filter")
    )


def test_remove_by_caption_of_calculated_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(_filter("sum:Sales:qk") + "\n" + _filter("usr:Calculation_1:qk"))
    )
    reply = _remove(run_tool, path, "Profit Ratio")

    assert not reply.startswith("Error"), reply
    assert _columns(path) == [f"[{_DS}].[sum:Sales:qk]"]


def test_remove_by_name_removes_all_date_parts(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(
            _filter("yr:Order Date:ok")
            + "\n"
            + _filter("mn:Order Date:ok")
            + "\n"
            + _filter("none:Region:nk")
        )
    )
    reply = _remove(run_tool, path, "Order Date")

    assert not reply.startswith("Error"), reply
    assert _columns(path) == [f"[{_DS}].[none:Region:nk]"]


def test_remove_by_full_form_removes_only_that_one(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(_filter("yr:Order Date:ok") + "\n" + _filter("mn:Order Date:ok"))
    )
    reply = _remove(run_tool, path, "yr:Order Date:ok")

    assert not reply.startswith("Error"), reply
    assert _columns(path) == [f"[{_DS}].[mn:Order Date:ok]"]


def test_remove_by_fully_qualified_reference(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(_filter("yr:Order Date:ok") + "\n" + _filter("mn:Order Date:ok"))
    )
    reply = _remove(run_tool, path, f"[{_DS}].[yr:Order Date:ok]")

    assert not reply.startswith("Error"), reply
    assert _columns(path) == [f"[{_DS}].[mn:Order Date:ok]"]


def test_remove_by_name_removes_quick_table_calc_filter(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(_filter("pcto:sum:Sales:qk") + "\n" + _filter("pcto:sum:Sales Target:qk"))
    )
    reply = _remove(run_tool, path, "Sales")

    assert not reply.startswith("Error"), reply
    assert _columns(path) == [f"[{_DS}].[pcto:sum:Sales Target:qk]"]


def test_remove_measure_names_filter(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(
            "          <filter class='categorical' column='[:Measure Names]' />\n"
            + _filter("none:Region:nk")
        )
    )
    reply = _remove(run_tool, path, "Measure Names")

    assert not reply.startswith("Error"), reply
    assert _columns(path) == [f"[{_DS}].[none:Region:nk]"]


# --- tableau_add_relative_date_filter ---------------------------------------


@pytest.mark.parametrize(
    ("range_type", "range_n", "first", "last", "future", "text"),
    [
        ("last", 3, "-2", "0", "true", "last 3 months"),
        ("lastn", 3, "-2", "0", "true", "last 3 months"),
        ("next", 3, "1", "3", "true", "next 3 months"),
        ("nextn", 3, "1", "3", "true", "next 3 months"),
        ("current", None, "0", "0", "true", "current month"),
        ("todate", None, "0", "0", "false", "month to date"),
    ],
)
def test_relative_date_writes_offsets(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    range_type: str,
    range_n: int | None,
    first: str,
    last: str,
    future: str,
    text: str,
) -> None:
    path = write_twb(_twb(""))
    reply = _add_relative(run_tool, path, range_type=range_type, range_n=range_n)

    assert reply.startswith(
        f"✅ Added relative date filter on **Order Date**: **{text}**"
    ), reply
    (filt,) = _view(path).findall("filter")
    assert filt.get("class") == "relative-date"
    assert filt.get("column") == f"[{_DS}].[none:Order Date:qk]"
    assert filt.get("first-period") == first
    assert filt.get("last-period") == last
    assert filt.get("include-future") == future
    assert filt.get("include-null") == "false"
    assert filt.get("period-type-v2") == "month"
    for absent in ("period-type", "range-type", "range-n"):
        assert filt.get(absent) is None


@pytest.mark.parametrize(
    "fields",
    [
        {"range_type": "foo"},
        {"range_type": "last", "range_n": None},
        {"range_type": "next", "range_n": 0},
        {"range_type": "current", "range_n": 2},
        {"range_type": "todate", "range_n": 2},
        {"field_name": "Region"},
    ],
    ids=["unknown-range", "last-no-n", "next-zero", "current-n", "todate-n", "string"],
)
def test_relative_date_invalid_input_is_an_error(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    fields: dict[str, object],
) -> None:
    path = write_twb(_twb(_filter("none:Order Date:nk")))
    reply = _add_relative(run_tool, path, **fields)

    assert reply.startswith("Error"), reply
    assert _columns(path) == [f"[{_DS}].[none:Order Date:nk]"]


def test_relative_date_string_field_error_text(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(""))
    reply = _add_relative(run_tool, path, field_name="Region")

    assert reply == "Error: Field 'Region' is not a date or datetime field."


def test_relative_date_honours_datasource_name(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWO_DS_TWB)
    reply = _add_relative(run_tool, path, datasource_name="Second")

    assert not reply.startswith("Error"), reply
    assert _columns(path) == ["[federated.b].[none:Order Date:qk]"]


def test_relative_date_replaces_none_filter_and_keeps_date_parts(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(_filter("none:Order Date:nk") + "\n" + _filter("yr:Order Date:ok"))
    )
    for _ in range(2):
        reply = _add_relative(run_tool, path)
        assert not reply.startswith("Error"), reply

    columns = _columns(path)
    assert columns.count(f"[{_DS}].[yr:Order Date:ok]") == 1
    none_filters = [c for c in columns if ".[none:" in c]
    assert none_filters == [f"[{_DS}].[none:Order Date:qk]"]


def test_relative_date_goes_before_aggregation(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb("          <aggregation value='true' />"))
    reply = _add_relative(run_tool, path)

    assert not reply.startswith("Error"), reply
    assert [child.tag for child in _view(path)] == [
        "datasources",
        "datasource-dependencies",
        "filter",
        "aggregation",
    ]


# --- tableau_add_worksheet_filter -------------------------------------------


def _add_region(run_tool: Callable[..., str], path: Path) -> str:
    return run_tool(
        fw.tableau_add_worksheet_filter,
        fw.AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        values=["East"],
    )


def test_add_replaces_filter_with_other_suffix(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(_filter("none:Region:ok")))
    reply = _add_region(run_tool, path)

    assert not reply.startswith("Error"), reply
    assert _columns(path) == [f"[{_DS}].[none:Region:nk]"]


def test_add_goes_before_aggregation(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb("          <aggregation value='true' />"))
    reply = _add_region(run_tool, path)

    assert not reply.startswith("Error"), reply
    assert [child.tag for child in _view(path)] == [
        "datasources",
        "datasource-dependencies",
        "filter",
        "aggregation",
    ]


@pytest.mark.parametrize(
    ("add", "column", "instance"),
    [
        (_add_region, "[Region]", "[none:Region:nk]"),
        (_add_relative, "[Order Date]", "[none:Order Date:qk]"),
    ],
    ids=["worksheet_filter", "relative_date"],
)
def test_add_adds_the_dependency_once(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    add: Callable[[Callable[..., str], Path], str],
    column: str,
    instance: str,
) -> None:
    path = write_twb(_twb(""))
    for _ in range(2):
        reply = add(run_tool, path)
        assert not reply.startswith("Error"), reply

    (deps,) = _view(path).findall("datasource-dependencies")
    assert [(e.tag, e.get("name")) for e in deps] == [
        ("column", column),
        ("column-instance", instance),
    ]


def test_add_invalid_mode_leaves_view_unchanged(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(_filter("none:Region:ok")))
    reply = run_tool(
        fw.tableau_add_worksheet_filter,
        fw.AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        mode="foo",
    )

    assert reply.startswith("Error"), reply
    assert _columns(path) == [f"[{_DS}].[none:Region:ok]"]


@pytest.mark.parametrize(
    ("field", "mode", "values", "members"),
    [
        ("Region", "include", ["East"], ['"East"']),
        ("Region", "include", ["East", '"West"'], ['"East"', '"West"']),
        ("Region", "exclude", ["East", "West"], ['"East"', '"West"']),
        ("Year", "include", ["2024"], ["2024"]),
        ("Year", "exclude", ["2023", "2024"], ["2023", "2024"]),
    ],
    ids=[
        "string_one",
        "string_already_quoted",
        "string_exclude",
        "integer",
        "integer_exclude",
    ],
)
def test_add_quotes_string_members_only(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    field: str,
    mode: str,
    values: list[str],
    members: list[str],
) -> None:
    path = write_twb(_twb(""))
    reply = run_tool(
        fw.tableau_add_worksheet_filter,
        fw.AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name=field,
        mode=mode,
        values=values,
    )

    assert not reply.startswith("Error"), reply
    written = [gf.get("member") for gf in _view(path).iter("groupfilter")]
    assert [m for m in written if m is not None] == members


_VALUES: dict[str, Any] = {"values": ["East"]}
_MIN: dict[str, Any] = {"min_value": "1"}
_MAX: dict[str, Any] = {"max_value": "9"}
_ALL_INPUTS: dict[str, Any] = {**_VALUES, **_MIN, **_MAX}
_QRANGE = {"field_name": "Sales", "filter_type": "quantitative", "mode": "range"}
_QMIN = {"field_name": "Sales", "filter_type": "quantitative", "mode": "min"}
_QMAX = {"field_name": "Sales", "filter_type": "quantitative", "mode": "max"}
_UNUSED = "Error: {} not used by {} filters with mode '{}'; omit {}."


def _add(run_tool: Callable[..., str], path: Path, **fields: Any) -> str:
    return run_tool(
        fw.tableau_add_worksheet_filter,
        fw.AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        **{"field_name": "Region", **fields},
    )


@pytest.mark.parametrize(
    ("kind", "args", "reply_start"),
    [
        (
            {},
            _ALL_INPUTS,
            _UNUSED.format(
                "min_value and max_value are", "categorical", "include", "them"
            ),
        ),
        (
            _QRANGE,
            _ALL_INPUTS,
            _UNUSED.format("values is", "quantitative", "range", "it"),
        ),
        (
            {"mode": "all"},
            _VALUES,
            _UNUSED.format("values is", "categorical", "all", "it"),
        ),
        (
            _QMIN,
            {**_MIN, **_MAX},
            _UNUSED.format("max_value is", "quantitative", "min", "it"),
        ),
        (
            _QMAX,
            {**_MIN, **_MAX},
            _UNUSED.format("min_value is", "quantitative", "max", "it"),
        ),
        (
            {"mode": "exclude"},
            _ALL_INPUTS,
            _UNUSED.format(
                "min_value and max_value are", "categorical", "exclude", "them"
            ),
        ),
        (
            {"mode": "all"},
            {**_MIN, **_MAX},
            _UNUSED.format("min_value and max_value are", "categorical", "all", "them"),
        ),
        (
            {"mode": "all"},
            _ALL_INPUTS,
            _UNUSED.format(
                "values, min_value and max_value are", "categorical", "all", "them"
            ),
        ),
        (
            {},
            _MIN,
            _UNUSED.format("min_value is", "categorical", "include", "it"),
        ),
        (
            {"field_name": "Sales", "filter_type": "Quantitative", "mode": "MIN"},
            {**_MIN, **_MAX},
            _UNUSED.format("max_value is", "quantitative", "min", "it"),
        ),
        ({"filter_type": "bogus"}, _MIN, "Error: Unknown filter_type"),
        ({"mode": "bogus"}, _MIN, "Error: Unknown mode"),
    ],
    ids=[
        "include_min_max",
        "range_values",
        "all_values",
        "min_max",
        "max_min",
        "exclude_min_max",
        "all_min_max",
        "all_everything",
        "include_min_only",
        "upper_case",
        "unknown_type",
        "unknown_mode",
    ],
)
def test_add_unused_inputs_are_an_error_and_change_nothing(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    kind: dict[str, str],
    args: dict[str, Any],
    reply_start: str,
) -> None:
    path = write_twb(_twb(_filter("none:Region:ok")))
    before = etree.tostring(_parse_workbook(str(path)))

    reply = _add(run_tool, path, **kind, **args)

    assert reply.startswith(reply_start), reply
    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


@pytest.mark.parametrize(
    "args",
    [
        {"values": ["East"], "min_value": "", "max_value": ""},
        {**_QMIN, "values": [], "min_value": "1"},
    ],
    ids=["categorical", "quantitative"],
)
def test_add_empty_inputs_count_as_not_given(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    args: dict[str, Any],
) -> None:
    path = write_twb(_twb(_filter("none:Region:ok")))
    reply = _add(run_tool, path, **args)

    assert reply.startswith("✅"), reply
