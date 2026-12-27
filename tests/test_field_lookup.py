"""Tests for the field lookup in one datasource: _resolve_field_full and _field_info."""

from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.field_lookup import _field_info, _resolve_field_full
from tableau_local_mcp.xml_helpers import _ds_label, _ref_datasource

_TABLE = "[__tableau_internal_object_id__].[demo.csv_X]"

_DS = f"""
<datasource caption='Sales' name='federated.a'>
  <column datatype='real' name='[Amount]' role='measure' type='quantitative'/>
  <column datatype='real' name='[Size [cm]]]' role='measure' type='quantitative'/>
  <column datatype='real' name='[Cost]' role='measure' type='quantitative'/>
  <column caption='Cost' datatype='real' name='[Calculation_9]' role='measure'
          type='quantitative'><calculation class='tableau' formula='1'/></column>
  <column datatype='real' name='[Ratio: A.B]' role='measure' type='quantitative'/>
  <column caption='[cm] Size [x]' datatype='string' name='[Calc_cm]'
          role='dimension' type='nominal'/>
  <column caption='cm] Size [x' datatype='string' name='[Calc_stripped]'
          role='dimension' type='nominal'/>
  <column caption='a:b:c' datatype='string' name='[Calc_abc]' role='dimension'
          type='nominal'/>
  <column datatype='string' name='[b]' role='dimension' type='nominal'/>
  <column caption='demo.csv' datatype='table' name='{_TABLE}' role='measure'
          type='quantitative'/>
</datasource>
"""


def _ds() -> etree._Element:
    return etree.fromstring(_DS)


def _lookup(text: str) -> dict[str, Any]:
    info = _resolve_field_full(text, _ds(), "federated.a")
    assert info is not None, text
    return info


def _key(info: dict[str, Any]) -> tuple[Any, ...]:
    """The info without the column element, which differs between lookups."""
    return tuple(v for k, v in sorted(info.items()) if k != "column_elem")


@pytest.mark.parametrize(
    ("text", "qualified_name"),
    [
        ("Size [cm]", "[sum:Size [cm]]:qk]"),
        ("[Size [cm]]]", "[sum:Size [cm]]:qk]"),
        ("sum:Size [cm]:qk", "[sum:Size [cm]]:qk]"),
        ("[sum:Size [cm]]:qk]", "[sum:Size [cm]]:qk]"),
    ],
)
def test_name_with_bracket(text: str, qualified_name: str) -> None:
    info = _lookup(text)
    assert info["qualified_name"] == qualified_name
    assert info["qualified_ref"] == f"[federated.a].{qualified_name}"
    assert info["internal_name"] == "Size [cm]"


def test_caption_with_outer_brackets_keeps_them() -> None:
    assert _lookup("[cm] Size [x]")["qualified_name"] == "[none:Calc_cm:nk]"


def test_qualifier_takes_internal_name_before_caption() -> None:
    info = _lookup("sum:Cost:qk")
    assert info["qualified_name"] == "[sum:Cost:qk]"
    assert info["column_elem"].get("name") == "[Cost]"


@pytest.mark.parametrize("text", ["Cost", "[Cost]"])
def test_plain_name_takes_caption_before_internal_name(text: str) -> None:
    info = _lookup(text)
    assert info["qualified_name"] == "[usr:Calculation_9:qk]"
    assert info["explicit"] is False


def test_bracketed_qualifier_reads_like_plain_qualifier() -> None:
    info = _lookup("[sum:Amount:qk]")
    assert info["prefix"] == "sum"
    assert info["qualified_name"] == "[sum:Amount:qk]"
    assert _key(info) == _key(_lookup("sum:Amount:qk"))


@pytest.mark.parametrize("text", ["Ratio: A.B", "sum:Ratio: A.B:qk"])
def test_name_with_colon_and_dot(text: str) -> None:
    assert _lookup(text)["qualified_name"] == "[sum:Ratio: A.B:qk]"


def test_table_calc_form_keeps_all_prefixes_and_number() -> None:
    info = _lookup("pcto:sum:Amount:qk:2")
    assert info["prefixes"] == ("pcto", "sum")
    assert info["prefix"] == "pcto"
    assert info["base_prefix"] == "sum"
    assert info["derivation"] == "Sum"
    assert info["qualified_name"] == "[pcto:sum:Amount:qk]"
    assert info["number"] == ":2"
    assert info["explicit"] is True


@pytest.mark.parametrize(
    "text", [_TABLE, "[__tableau_internal_object_id__].[cnt:demo.csv_X:qk]"]
)
def test_object_id_column_gets_qualifier_in_last_part(text: str) -> None:
    info = _lookup(text)
    expected = "[__tableau_internal_object_id__].[cnt:demo.csv_X:qk]"
    assert info["qualified_name"] == expected
    assert info["qualified_ref"] == f"[federated.a].{expected}"
    assert info["prefix"] == "cnt"
    assert info["derivation"] == "Count"


def test_exact_name_wins_over_qualifier_reading() -> None:
    info = _lookup("a:b:c")
    assert info["qualified_name"] == "[none:Calc_abc:nk]"
    assert info["explicit"] is False


def test_unknown_prefix_is_found() -> None:
    info = _lookup("foo:Amount:qk")
    assert info["prefix"] == "foo"
    assert info["qualified_name"] == "[foo:Amount:qk]"
    assert info["derivation"] == "None"


@pytest.mark.parametrize("text", ["", "  ", "Nope", "sum:Nope:qk", "[ds].[Amount]"])
def test_no_match_gives_none(text: str) -> None:
    assert _resolve_field_full(text, _ds(), "federated.a") is None


def test_field_info_defaults() -> None:
    col = etree.fromstring(
        "<column datatype='date' name='[Order Date]' role='dimension' type='ordinal'/>"
    )
    info = _field_info(col, "federated.a")
    assert info["qualified_ref"] == "[federated.a].[none:Order Date:ok]"
    assert info["prefixes"] == ("none",)
    assert (info["prefix"], info["base_prefix"]) == ("none", "none")
    assert (info["suffix"], info["ci_type"], info["derivation"]) == (
        "ok",
        "ordinal",
        "None",
    )
    assert (info["number"], info["explicit"]) == ("", False)
    assert info["column_elem"] is col


def test_field_info_explicit_qualifier() -> None:
    col = etree.fromstring(
        "<column datatype='date' name='[Order Date]' role='dimension' type='ordinal'/>"
    )
    info = _field_info(col, "federated.a", ("qr",), "nk", ":3")
    assert info["qualified_name"] == "[qr:Order Date:nk]"
    assert (info["derivation"], info["ci_type"]) == ("Quarter", "nominal")
    assert (info["number"], info["explicit"]) == (":3", True)


def test_field_info_raw_column_gets_new_column() -> None:
    raw = etree.fromstring("<column datatype='real' name='Size [cm]'/>")
    info = _field_info(raw, "federated.a")
    assert info["qualified_name"] == "[sum:Size [cm]]:qk]"
    assert info["column_elem"] is not raw
    assert info["column_elem"].get("name") == "[Size [cm]]]"


_WORKBOOK = """
<workbook><datasources>
  <datasource caption='Sales' name='federated.a'/>
  <datasource name='federated.b'/>
</datasources></workbook>
"""


def test_ref_datasource_by_name_and_caption() -> None:
    root = etree.fromstring(_WORKBOOK)
    assert _ref_datasource(root, "[federated.b]", "x").get("name") == "federated.b"
    assert _ref_datasource(root, "[Sales]", "x").get("name") == "federated.a"
    with pytest.raises(ToolFailure, match=r"Unknown datasource \[nope\] in x\."):
        _ref_datasource(root, "[nope]", "x")


def test_ds_label_is_caption_else_name() -> None:
    root = etree.fromstring(_WORKBOOK)
    labels = [_ds_label(ds) for ds in root.iter("datasource")]
    assert labels == ["Sales", "federated.b"]
