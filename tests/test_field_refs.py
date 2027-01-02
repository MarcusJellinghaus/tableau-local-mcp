"""Tests for field references given as input: split off the datasource, check it, look up."""

from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from two_datasources import TWO_DATASOURCES_TWB

from tableau_local_mcp.field_lookup import _resolve_field_full
from tableau_local_mcp.field_refs import (
    _TABLE_CALC_PREFIXES,
    _check_prefix,
    _field_matcher,
    _month_hint,
    _resolve_any_field,
    _resolve_sheet_field,
    _split_field_input,
)


def _root() -> etree._Element:
    return etree.fromstring(TWO_DATASOURCES_TWB.encode("utf-8"))


def _ds(root: etree._Element, name: str) -> etree._Element:
    found = [
        d for d in root.findall("./datasources/datasource") if d.get("name") == name
    ]
    assert len(found) == 1, name
    return found[0]


def _key(info: dict[str, Any] | None) -> tuple[Any, ...]:
    """The info without the column element, which differs between lookups."""
    assert info is not None
    return tuple(v for k, v in sorted(info.items()) if k != "column_elem")


@pytest.mark.parametrize("text", ["Amount", "sum:Amount:qk", "Size [cm]"])
def test_split_without_datasource(text: str) -> None:
    root = _root()
    assert _split_field_input(root, text, _ds(root, "federated.a")) == (None, text)


@pytest.mark.parametrize(
    ("text", "ds_name", "part"),
    [
        ("[federated.a].[sum:Amount:qk]", "federated.a", "[sum:Amount:qk]"),
        ("[Sales].[sum:Amount:qk]", "federated.a", "[sum:Amount:qk]"),
        ("[federated.b].[Amount]", "federated.b", "[Amount]"),
        ("[federated.a].[Size [cm]]]", "federated.a", "[Size [cm]]]"),
    ],
)
def test_split_with_datasource(text: str, ds_name: str, part: str) -> None:
    root = _root()
    named, field = _split_field_input(root, text, _ds(root, "federated.a"))
    assert named is _ds(root, ds_name)
    assert field == part


def test_split_unknown_datasource() -> None:
    root = _root()
    with pytest.raises(ToolFailure) as caught:
        _split_field_input(root, "[nope].[sum:Amount:qk]", _ds(root, "federated.a"))
    assert str(caught.value) == (
        "Unknown datasource [nope] in [nope].[sum:Amount:qk]."
        " describe_workbook shows the names."
    )


@pytest.mark.parametrize(
    "text",
    [
        "[__tableau_internal_object_id__].[demo.csv_X]",
        "[__tableau_internal_object_id__].[cnt:demo.csv_X:qk]",
    ],
)
def test_split_keeps_field_whose_name_is_a_chain(text: str) -> None:
    root = _root()
    ds = _ds(root, "federated.a")
    ds.append(
        etree.fromstring(
            "<column caption='demo.csv' datatype='table' "
            "name='[__tableau_internal_object_id__].[demo.csv_X]' role='measure' "
            "type='quantitative'/>"
        )
    )
    assert _split_field_input(root, text, ds) == (None, text)


@pytest.mark.parametrize(
    ("text", "short"),
    [
        ("[federated.a].[sum:Amount:qk]", "sum:Amount:qk"),
        ("[Sales].[sum:Amount:qk]", "sum:Amount:qk"),
        ("[Sales].[Amount]", "Amount"),
        ("[federated.a].[Size [cm]]]", "Size [cm]"),
    ],
)
def test_sheet_field_of_own_datasource(text: str, short: str) -> None:
    root = _root()
    ds = _ds(root, "federated.a")
    info = _resolve_sheet_field(root, text, ds, data_source_parameter=True)
    assert _key(info) == _key(_resolve_field_full(short, ds, "federated.a"))


@pytest.mark.parametrize(
    ("data_source_parameter", "message"),
    [
        (True, "[Plan].[Amount] belongs to 'Plan', not 'Sales'. Set data_source_name."),
        (False, "[Plan].[Amount] belongs to 'Plan', not 'Sales'."),
    ],
)
def test_sheet_field_of_other_datasource(
    data_source_parameter: bool, message: str
) -> None:
    """Sales has an ``Amount`` too, but ``[Plan].[Amount]`` names Plan's."""
    root = _root()
    with pytest.raises(ToolFailure) as caught:
        _resolve_sheet_field(
            root,
            "[Plan].[Amount]",
            _ds(root, "federated.a"),
            data_source_parameter=data_source_parameter,
        )
    assert str(caught.value) == message


def test_sheet_field_of_parameters_gives_no_datasource_advice() -> None:
    root = _root()
    with pytest.raises(ToolFailure) as caught:
        _resolve_sheet_field(
            root,
            "[Parameters].[Parameter 1]",
            _ds(root, "federated.a"),
            data_source_parameter=True,
        )
    assert (
        str(caught.value)
        == "[Parameters].[Parameter 1] belongs to 'Parameters', not 'Sales'."
    )


def test_sheet_field_of_unknown_datasource() -> None:
    root = _root()
    with pytest.raises(ToolFailure, match=r"^Unknown datasource \[nope\] in "):
        _resolve_sheet_field(
            root,
            "[nope].[Amount]",
            _ds(root, "federated.a"),
            data_source_parameter=True,
        )


@pytest.mark.parametrize(
    ("text", "prefix"),
    [
        ("foo:Amount:qk", "foo"),
        ("pcto:sum:Amount:qk", "pcto"),
        ("[federated.a].[foo:Amount:qk]", "foo"),
    ],
)
def test_sheet_field_with_unknown_prefix(text: str, prefix: str) -> None:
    root = _root()
    with pytest.raises(ToolFailure) as caught:
        _resolve_sheet_field(
            root, text, _ds(root, "federated.a"), data_source_parameter=False
        )
    assert str(caught.value).startswith(
        f"Field '{text}' has the unknown prefix '{prefix}'. Use: none, sum,"
    )


@pytest.mark.parametrize("text", ["Nope", "sum:Nope:qk", "[federated.a].[Target]"])
def test_sheet_field_unknown_gives_none(text: str) -> None:
    root = _root()
    assert (
        _resolve_sheet_field(
            root, text, _ds(root, "federated.a"), data_source_parameter=True
        )
        is None
    )


def test_any_field_in_named_datasource() -> None:
    root = _root()
    target, info = _resolve_any_field(
        root, "[federated.b].[sum:Amount:qk]", _ds(root, "federated.a")
    )
    assert target is _ds(root, "federated.b")
    assert info is not None
    assert info["qualified_ref"] == "[federated.b].[sum:Amount:qk]"


def test_any_field_by_caption_in_named_datasource() -> None:
    root = _root()
    target, info = _resolve_any_field(root, "[Plan].[Target]", _ds(root, "federated.a"))
    assert target is _ds(root, "federated.b")
    assert info is not None
    assert info["qualified_ref"] == "[federated.b].[sum:Calculation_7:qk]"


def test_any_field_without_datasource_uses_given_one() -> None:
    root = _root()
    ds = _ds(root, "federated.a")
    target, info = _resolve_any_field(root, "Nope", ds)
    assert target is ds
    assert info is None


def test_check_prefix_accepts_known_prefix() -> None:
    _check_prefix("yr:Due [x]:ok", "yr")


@pytest.mark.parametrize("prefix", sorted(_TABLE_CALC_PREFIXES))
def test_check_prefix_accepts_table_calc_prefix(prefix: str) -> None:
    _check_prefix(f"{prefix}:sum:Amount:qk", prefix, _TABLE_CALC_PREFIXES)


def test_check_prefix_table_calc_refuses_derivation_prefix() -> None:
    """``sum`` is a base prefix, not a table calculation."""
    with pytest.raises(ToolFailure) as caught:
        _check_prefix("sum:sum:Amount:qk", "sum", _TABLE_CALC_PREFIXES)
    assert str(caught.value) == (
        "Field 'sum:sum:Amount:qk' has the unknown prefix 'sum'. Use: "
        + ", ".join(sorted(_TABLE_CALC_PREFIXES))
    )


def test_check_prefix_default_refuses_table_calc_prefix() -> None:
    with pytest.raises(ToolFailure, match=r"unknown prefix 'pcto'\. Use: none, sum,"):
        _check_prefix("pcto:sum:Amount:qk", "pcto")


_MATCH_ROOT = etree.fromstring(
    "<workbook><datasources>"
    "<datasource name='federated.a'>"
    "<column name='[Sales]' role='measure' type='quantitative'/>"
    "<column name='[Sales Target]' role='measure' type='quantitative'/>"
    "<column name='[Region]' role='dimension' type='nominal'/>"
    "<column name='[Order Date]' role='dimension' type='ordinal'/>"
    "<column caption='Profit Ratio' name='[Calculation_1]' role='measure'"
    " type='quantitative'><calculation class='tableau' formula='1'/></column>"
    "</datasource>"
    "</datasources></workbook>"
)


def _matches(column_ref: str, field_name: str) -> bool:
    own = _ds(_MATCH_ROOT, "federated.a")
    return _field_matcher(_MATCH_ROOT, own, field_name)(column_ref)


def test_matcher_does_not_match_prefix_of_other_name() -> None:
    assert not _matches("[federated.a].[sum:Sales Target:qk]", "Sales")
    assert _matches("[federated.a].[sum:Sales:qk]", "Sales")


def test_matcher_ignores_datasource_name() -> None:
    assert not _matches("[federated.a].[none:Region:nk]", "federated")


def test_matcher_resolves_caption() -> None:
    assert _matches("[federated.a].[usr:Calculation_1:qk]", "Profit Ratio")


def test_matcher_plain_name_matches_any_derivation() -> None:
    assert _matches("[federated.a].[yr:Order Date:ok]", "Order Date")
    assert _matches("[federated.a].[none:Order Date:qk]", "Order Date")


def test_matcher_full_form_matches_only_itself() -> None:
    assert _matches("[federated.a].[yr:Order Date:ok]", "yr:Order Date:ok")
    assert not _matches("[federated.a].[mn:Order Date:ok]", "yr:Order Date:ok")


def test_matcher_full_form_with_number() -> None:
    assert _matches("[federated.a].[yr:Order Date:ok:2]", "yr:Order Date:ok:2")
    assert not _matches("[federated.a].[yr:Order Date:ok]", "yr:Order Date:ok:2")


def test_matcher_fully_qualified_input() -> None:
    ref = "[federated.a].[yr:Order Date:ok]"
    assert _matches(ref, ref)
    assert not _matches("[federated.a].[mn:Order Date:ok]", ref)
    assert _matches(ref, "[federated.a].[Order Date]")


def test_matcher_several_prefixes() -> None:
    assert _matches("[federated.a].[pcto:sum:Sales:qk]", "Sales")
    assert not _matches("[federated.a].[pcto:sum:Sales Target:qk]", "Sales")


def test_matcher_measure_names_form() -> None:
    assert _matches("[:Measure Names]", "Measure Names")
    assert _matches("[:Measure Names]", "[:Measure Names]")
    assert not _matches("[:Measure Names]", "Measure")


def test_matcher_unknown_name() -> None:
    """``[ds]`` is no datasource of the workbook, so its chain is the name."""
    assert not _matches("[ds].[none:Foo:nk]", "Foo")
    assert _matches("[federated.a].[none:Foo:nk]", "Foo")


def test_matcher_datasource_filter_form() -> None:
    assert _matches("[Region]", "Region")


def test_matcher_short_form_matches_only_own_datasource() -> None:
    root = _root()
    matches = _field_matcher(root, _ds(root, "federated.a"), "sum:Amount:qk")
    assert matches("[federated.a].[sum:Amount:qk]")
    assert not matches("[federated.b].[sum:Amount:qk]")


def test_matcher_long_form_matches_only_its_datasource() -> None:
    root = _root()
    matches = _field_matcher(
        root, _ds(root, "federated.a"), "[federated.b].[sum:Amount:qk]"
    )
    assert matches("[federated.b].[sum:Amount:qk]")
    assert not matches("[federated.a].[sum:Amount:qk]")


def test_matcher_name_with_bracket() -> None:
    root = _root()
    matches = _field_matcher(root, _ds(root, "federated.a"), "Size [cm]")
    assert matches("[federated.a].[sum:Size [cm]]:qk]")
    assert matches("[Size [cm]]]")


def test_matcher_unknown_datasource_raises_once() -> None:
    root = _root()
    with pytest.raises(ToolFailure) as caught:
        _field_matcher(root, _ds(root, "federated.a"), "[nope].[Amount]")
    assert str(caught.value) == (
        "Unknown datasource [nope] in [nope].[Amount]."
        " describe_workbook shows the names."
    )


def test_matcher_own_only_refuses_other_datasource() -> None:
    root = _root()
    with pytest.raises(ToolFailure) as caught:
        _field_matcher(
            root, _ds(root, "federated.a"), "[federated.b].[Amount]", own_only=True
        )
    assert str(caught.value) == (
        "[federated.b].[Amount] belongs to 'Plan', not 'Sales'. Set data_source_name."
    )


def _dated_root() -> etree._Element:
    """Two datasources, each with a date field "Day" and one with further date columns."""
    root = _root()
    for name in ("federated.a", "federated.b"):
        _ds(root, name).append(
            etree.fromstring(
                "<column caption='Day' datatype='date' name='[Day]' role='dimension' "
                "type='ordinal'/>"
            )
        )
    for column in (
        "<column caption='Stamp' datatype='datetime' name='[Stamp]' role='dimension' "
        "type='ordinal'/>",
        "<column caption='First Day' datatype='date' name='[First Day]' role='measure' "
        "type='ordinal'><calculation class='tableau' formula='MIN([Day])'/></column>",
        "<column caption='Day Group' datatype='date' name='[Day Group]' "
        "role='dimension' type='ordinal'><calculation class='categorical-bin' "
        "column='[Day]'/></column>",
    ):
        _ds(root, "federated.a").append(etree.fromstring(column))
    return root


def _month_sentence(month: str, timeline: str) -> str:
    return (
        f" For all years added together (January to December) use '{month}';"
        f" for a timeline, one point per month and year, '{timeline}'."
    )


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("MONTH(Day)", "Day"),
        ("MONTH([Day])", "Day"),
        ("MONTH-TRUNC(Day)", "Day"),
        (" month-trunc ( [Day] ) ", "Day"),
        ("Month(day)", "Day"),
        ("MONTH(Stamp)", "Stamp"),
    ],
)
def test_month_hint(text: str, name: str) -> None:
    root = _dated_root()
    assert _month_hint(root, text, _ds(root, "federated.a")) == _month_sentence(
        f"mn:{name}:ok", f"tmn:{name}:qk"
    )


def test_month_hint_for_another_datasource_uses_the_long_form() -> None:
    root = _dated_root()
    hint = _month_hint(root, "MONTH([federated.b].[Day])", _ds(root, "federated.a"))
    assert hint == _month_sentence(
        "[federated.b].[mn:Day:ok]", "[federated.b].[tmn:Day:qk]"
    )


@pytest.mark.parametrize(
    "text",
    [
        "MONTH(Amount)",
        "MONTH(First Day)",
        "MONTH(Day Group)",
        "MONTH(Nope)",
        "MONTH([nope].[Day])",
        "MONTH()",
        "YEAR(Day)",
        "Day",
        "Nope",
        "",
    ],
)
def test_month_hint_is_empty(text: str) -> None:
    root = _dated_root()
    assert _month_hint(root, text, _ds(root, "federated.a")) == ""
