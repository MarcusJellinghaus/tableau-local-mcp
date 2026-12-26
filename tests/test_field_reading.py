"""Tests for reading the references a workbook stores and the fields they name."""

import pytest
from lxml import etree

from tableau_local_mcp.field_reading import (
    _all_fields,
    _chains,
    _field_names,
    _instance_columns,
    _resolve_chain,
)
from tableau_local_mcp.formula_fields import _known_fields

_TABLE = "[__tableau_internal_object_id__].[demo.csv_X]"

_WORKBOOK = f"""
<workbook>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters'>
      <column caption='Rate' datatype='real' name='[Parameter 1]' role='measure'
              type='quantitative' value='0.19' />
    </datasource>
    <datasource caption='Sales' name='federated.sales'>
      <column datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
      <column caption='demo.csv' datatype='table' name='{_TABLE}' role='measure'
              type='quantitative' />
      <column-instance column='[Amount]' derivation='Sum' name='[usr:Amount:qk]'
                       pivot='key' type='quantitative' />
      <group caption='Top Regions' name='[Region]' name-style='unqualified'>
        <groupfilter function='member' level='[Region]' member='&quot;East&quot;' />
      </group>
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table><view>
        <datasources><datasource name='federated.sales' /></datasources>
        <datasource-dependencies datasource='federated.sales'>
          <column-instance column='[Region]' derivation='InOut' name='[set:Region:nk]'
                           pivot='key' type='nominal' />
          <column-instance column='[Amount]' derivation='Sum' name='[agg:Amount:qk]'
                           pivot='key' type='quantitative' />
        </datasource-dependencies>
      </view></table>
    </worksheet>
  </worksheets>
</workbook>
"""


def _root() -> etree._Element:
    return etree.fromstring(_WORKBOOK.encode("utf-8"))


def _ds(root: etree._Element, name: str) -> etree._Element:
    found = root.find(f"./datasources/datasource[@name='{name}']")
    assert found is not None, name
    return found


def _resolve(chain: str, own: str | None = "federated.sales") -> object:
    root = _root()
    return _resolve_chain(
        root,
        chain,
        None if own is None else _ds(root, own),
        _field_names(root),
        _instance_columns(root),
    )


def test_chains_keep_whole_names() -> None:
    assert _chains("DATENAME('weekday', [Order Date])", formula=True) == [
        "[Order Date]"
    ]


def test_chains_skip_formula_strings_and_comments() -> None:
    text = "'[Region]' + [Amount] // [Order Date]"
    assert _chains(text, formula=True) == ["[Amount]"]


def test_chains_of_plain_text_ignore_quotes() -> None:
    text = "Sales' total: <[federated.sales].[sum:Amount:qk]>"
    assert _chains(text, formula=False) == ["[federated.sales].[sum:Amount:qk]"]


def test_chains_of_broken_formula_fall_back() -> None:
    assert _chains("'open [Amount] + [Region]", formula=True) == [
        "[Amount]",
        "[Region]",
    ]


def test_chains_read_percent_encoded_text() -> None:
    url = "https://example.com/?d=%5BOrder%20Date%5D"
    assert _chains(url, formula=False) == ["[Order Date]"]


def test_chains_find_quoted_measure_names_member() -> None:
    member = '"[federated.sales].[sum:Amount:qk]"'
    assert _chains(member, formula=False) == ["[federated.sales].[sum:Amount:qk]"]


def test_chains_once_each() -> None:
    assert _chains("[Amount] + [Amount]", formula=True) == ["[Amount]"]


def test_parameter_name_is_matched_whole() -> None:
    assert _resolve("[Parameters].[Parameter 10]") is None
    assert _resolve("[Parameters].[Parameter 1]") == (
        "Parameters",
        "[Parameter 1]",
        "both",
    )


@pytest.mark.parametrize(
    ("chain", "expected"),
    [
        ("[federated.sales].[usr:Amount:qk]", ("federated.sales", "[Amount]", "field")),
        ("[federated.sales].[set:Region:nk]", ("federated.sales", "[Region]", "set")),
        ("[agg:Amount:qk]", ("federated.sales", "[Amount]", "field")),
    ],
)
def test_resolve_through_column_instance(
    chain: str, expected: tuple[str, str, str]
) -> None:
    assert _resolve(chain) == expected


@pytest.mark.parametrize(
    ("chain", "name"),
    [
        ("[federated.sales].[cum:sum:Amount:qk]", "[Amount]"),
        ("[federated.sales].[pcto:sum:Amount:qk]", "[Amount]"),
        ("[federated.sales].[sum:Amount:qk:2]", "[Amount]"),
        (
            "[federated.sales].[__tableau_internal_object_id__].[cnt:demo.csv_X:qk]",
            _TABLE,
        ),
    ],
)
def test_resolve_through_readings(chain: str, name: str) -> None:
    assert _resolve(chain) == ("federated.sales", name, "field")


@pytest.mark.parametrize(
    ("chain", "owner"),
    [
        ("[federated.sales].[io:Region:nk]", "set"),
        ("[federated.sales].[none:Region:nk]", "field"),
        ("[federated.sales].[Region]", "both"),
        ("[Region]", "both"),
    ],
)
def test_resolve_owner(chain: str, owner: str) -> None:
    assert _resolve(chain) == ("federated.sales", "[Region]", owner)


def test_resolve_bare_chain_without_datasource() -> None:
    assert _resolve("[Amount]", own=None) is None


def test_resolve_unknown_field() -> None:
    assert _resolve("[federated.sales].[sum:Nope:qk]") is None


def test_all_fields_add_set_named_like_field() -> None:
    ds = _ds(_root(), "federated.sales")
    elems = [f.elem for f in _all_fields(ds) if f.name == "[Region]"]
    assert [e.tag for e in elems] == ["column", "group"]
    assert _all_fields(ds)[-1].caption == "Top Regions"


def test_all_fields_equal_known_fields_without_shared_name() -> None:
    ds = _ds(_root(), "Parameters")
    assert _all_fields(ds) == _known_fields(ds)
