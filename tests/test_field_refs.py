"""Tests for field references given as input: split off the datasource, check it, look up."""

from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from two_datasources import TWO_DATASOURCES_TWB

from tableau_local_mcp.field_refs import (
    _TABLE_CALC_PREFIXES,
    _check_prefix,
    _resolve_any_field,
    _resolve_sheet_field,
    _split_field_input,
)
from tableau_local_mcp.xml_helpers import _resolve_field_full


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
    assert str(caught.value) == "Unknown datasource [nope] in [nope].[sum:Amount:qk]."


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
    info = _resolve_sheet_field(root, text, ds, ds_param=True)
    assert _key(info) == _key(_resolve_field_full(short, ds, "federated.a"))


@pytest.mark.parametrize(
    ("ds_param", "message"),
    [
        (True, "[Plan].[Amount] belongs to 'Plan', not 'Sales'. Set datasource_name."),
        (False, "[Plan].[Amount] belongs to 'Plan', not 'Sales'."),
    ],
)
def test_sheet_field_of_other_datasource(ds_param: bool, message: str) -> None:
    """Sales has an ``Amount`` too, but ``[Plan].[Amount]`` names Plan's."""
    root = _root()
    with pytest.raises(ToolFailure) as caught:
        _resolve_sheet_field(
            root, "[Plan].[Amount]", _ds(root, "federated.a"), ds_param=ds_param
        )
    assert str(caught.value) == message


def test_sheet_field_of_parameters_gives_no_datasource_advice() -> None:
    root = _root()
    with pytest.raises(ToolFailure) as caught:
        _resolve_sheet_field(
            root, "[Parameters].[Parameter 1]", _ds(root, "federated.a"), ds_param=True
        )
    assert (
        str(caught.value)
        == "[Parameters].[Parameter 1] belongs to 'Parameters', not 'Sales'."
    )


def test_sheet_field_of_unknown_datasource() -> None:
    root = _root()
    with pytest.raises(ToolFailure, match=r"^Unknown datasource \[nope\] in "):
        _resolve_sheet_field(
            root, "[nope].[Amount]", _ds(root, "federated.a"), ds_param=True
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
        _resolve_sheet_field(root, text, _ds(root, "federated.a"), ds_param=False)
    assert str(caught.value).startswith(
        f"Field '{text}' has the unknown prefix '{prefix}'. Use: none, sum,"
    )


@pytest.mark.parametrize("text", ["Nope", "sum:Nope:qk", "[federated.a].[Target]"])
def test_sheet_field_unknown_gives_none(text: str) -> None:
    root = _root()
    assert (
        _resolve_sheet_field(root, text, _ds(root, "federated.a"), ds_param=True)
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
    assert info["qualified_ref"] == "[federated.b].[usr:Calculation_7:qk]"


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
