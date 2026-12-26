"""Tests for reading the references a workbook stores and the fields they name."""

import html

import pytest
from lxml import etree

from tableau_local_mcp.field_uses import (
    _all_fields,
    _chains,
    _field_names,
    _find_uses,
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


def _net(formula: str) -> str:
    return (
        "<column caption='Net' datatype='real' name='[Net]' role='measure' "
        "type='quantitative'><calculation class='tableau' "
        f"formula='{html.escape(formula)}' /></column>"
    )


def _book(
    *,
    ds: str = "",
    view: str = "",
    table: str = "",
    top: str = "",
    sheet_ds: tuple[str, ...] = ("federated.x",),
) -> etree._Element:
    listed = "".join(f"<datasource name='{name}' />" for name in sheet_ds)
    xml = f"""
<workbook xmlns:user='http://www.tableausoftware.com/xml/user'>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters'>
      <column caption='Rate' datatype='real' name='[Parameter 1]' role='measure'
              type='quantitative' value='0.19' />
    </datasource>
    <datasource caption='Sales' name='federated.x'>
      <column datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column datatype='string' name='[Region]' role='dimension' type='nominal' />
      {ds}
    </datasource>
    <datasource caption='Plan' name='federated.y'>
      <column datatype='real' name='[Amount]' role='measure' type='quantitative' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view><datasources>{listed}</datasources>{view}</view>
        {table}
      </table>
    </worksheet>
  </worksheets>
  {top}
</workbook>
"""
    return etree.fromstring(xml.encode("utf-8"))


def _uses(
    root: etree._Element,
    name: str = "[Amount]",
    ds_name: str = "federated.x",
    tag: str | None = None,
) -> list[tuple[str, str, str, str]]:
    ds = _ds(root, ds_name)
    elem = next(
        f.elem
        for f in _all_fields(ds)
        if f.name == name and (tag is None or f.elem.tag == tag)
    )
    return [(u.role, u.kind, u.name, u.place) for u in _find_uses(root, ds, elem)]


def test_direct_places_with_owner() -> None:
    root = _book(
        ds=_net("[Amount] * 0.8"),
        view=(
            "<filter class='quantitative' column='[federated.x].[sum:Amount:qk]' "
            "included-values='in-range' />"
            "<computed-sort column='[federated.x].[none:Region:nk]' direction='DESC' "
            "using='[federated.x].[sum:Amount:qk]' />"
        ),
        table="<rows>[federated.x].[sum:Amount:qk]</rows>",
    )
    assert _uses(root) == [
        ("use", "formula", "Net", "formula"),
        ("use", "sheet", "Sheet 1", "filter"),
        ("use", "sheet", "Sheet 1", "sort"),
        ("use", "sheet", "Sheet 1", "rows"),
    ]


def test_field_known_only_from_metadata_record() -> None:
    root = _book(
        ds=(
            "<connection class='federated'><metadata-records>"
            "<metadata-record class='column'><remote-name>Profit</remote-name>"
            "<local-name>[Profit]</local-name></metadata-record>"
            "</metadata-records></connection>"
        ),
        table="<rows>[federated.x].[sum:Profit:qk]</rows>",
    )
    assert _uses(root, "[Profit]") == [("use", "sheet", "Sheet 1", "rows")]


def test_raw_connection_column() -> None:
    root = _book(
        ds=(
            "<connection class='federated'><relation name='Orders' type='table'>"
            "<columns><column datatype='string' name='Ship Mode' ordinal='0' />"
            "</columns></relation></connection>"
        ),
        table="<rows>[federated.x].[none:Ship Mode:nk]</rows>",
    )
    assert _uses(root, "[Ship Mode]") == [("use", "sheet", "Sheet 1", "rows")]


def test_own_column_is_no_use() -> None:
    root = _book(
        ds=(
            "<column caption='Status' datatype='string' name='[Status]' "
            "role='dimension' type='nominal'>"
            "<calculation class='tableau' formula='IF [Status] = \"\" THEN 1 END' />"
            "<aliases><alias key='&quot;[Status]&quot;' value='S' /></aliases>"
            "</column>"
        )
    )
    assert _uses(root, "[Status]") == []


def test_false_matches() -> None:
    root = _book(
        ds=(
            _net("'[Amount]' + [Region] // [Amount]")
            + "<column caption='Share of [Amount]' datatype='real' name='[Share]' "
            "role='measure' type='quantitative'>"
            "<calculation class='tableau' formula='[Parameters].[Parameter 10]' />"
            "</column>"
        ),
        top=(
            "<actions><action caption='Show [federated.x].[sum:Amount:qk]' "
            "name='[Action1]'><activation type='on-select' /></action></actions>"
        ),
    )
    assert _uses(root) == []
    assert _uses(root, "[Parameter 1]", "Parameters") == []
    assert _uses(root, "[Region]") == [("use", "formula", "Net", "formula")]


def test_broken_formula_still_read() -> None:
    root = _book(ds=_net("'open [Amount]"))
    assert _uses(root) == [("use", "formula", "Net", "formula")]


def test_action_links() -> None:
    encoded = "%3C%5Bfederated.x%5D.%5Bsum%3AAmount%3Aqk%5D%3E"
    root = _book(
        top=(
            "<actions>"
            f"<action caption='Open' name='[Action1]'><link expression="
            f"'https://example.com/?r={encoded}' /></action>"
            "<action caption='Search' name='[Action2]'><link expression="
            "'https://example.com/?q=&lt;[federated.x].[none:Region:nk]&gt;' />"
            "</action></actions>"
        )
    )
    assert _uses(root) == [("use", "action", "Open", "other: link")]
    assert _uses(root, "[Region]") == [("use", "action", "Search", "other: link")]


def test_roles() -> None:
    root = _book(
        ds=(
            "<default-sorts><computed-sort column='[Region]' direction='DESC' "
            "using='[Amount]' /></default-sorts>"
            "<folder name='Money' role='measures'>"
            "<folder-item name='[Amount]' type='field' /></folder>"
            "<drill-paths><drill-path name='Geo'><field>[Region]</field>"
            "</drill-path></drill-paths>"
        ),
        table=(
            "<style><style-rule element='mark'><encoding attr='color' "
            "field='[federated.x].[none:Region:nk]' type='palette' /></style-rule>"
            "<style-rule element='cell'><format attr='text-format' "
            "field='[federated.x].[sum:Amount:qk]' value='n#,##0' /></style-rule>"
            "</style>"
        ),
    )
    assert _uses(root) == [
        ("use", "datasource", "Sales", "default sort"),
        ("organised in", "folder", "Money", "folder"),
        ("describes", "sheet", "Sheet 1", "number format"),
    ]
    assert _uses(root, "[Region]") == [
        ("describes", "datasource", "Sales", "default sort"),
        ("organised in", "hierarchy", "Geo", "hierarchy"),
        ("describes", "sheet", "Sheet 1", "colours"),
    ]


def test_same_name_in_two_datasources() -> None:
    root = _book(
        table=(
            "<rows>[federated.y].[sum:Amount:qk]</rows>"
            "<cols>[federated.x].[sum:Amount:qk]</cols>"
        )
    )
    assert _uses(root) == [("use", "sheet", "Sheet 1", "columns")]
    assert _uses(root, ds_name="federated.y") == [("use", "sheet", "Sheet 1", "rows")]


def test_datasource_dependencies_only_table_calc() -> None:
    root = _book(
        view=(
            "<datasource-dependencies datasource='federated.x'>"
            "<column datatype='real' name='[Amount]' role='measure' "
            "type='quantitative' />"
            "<column-instance column='[Region]' derivation='None' "
            "name='[none:Region:nk]' pivot='key' type='nominal'>"
            "<table-calc ordering-field='[Amount]' ordering-type='Field' />"
            "</column-instance></datasource-dependencies>"
        )
    )
    assert _uses(root) == [("use", "sheet", "Sheet 1", "table calculation")]
    assert _uses(root, "[Region]") == []


def test_datasource_filter_bare_reference() -> None:
    root = _book(
        ds=(
            "<filter class='categorical' column='[Region]'>"
            "<groupfilter function='member' level='[Region]' "
            "member='&quot;East&quot;' /></filter>"
        )
    )
    assert _uses(root, "[Region]") == [("use", "datasource", "Sales", "filter")]


def test_sheet_lists_parameters_first() -> None:
    root = _book(sheet_ds=("Parameters", "federated.x"), table="<rows>[Amount]</rows>")
    assert _uses(root) == [("use", "sheet", "Sheet 1", "rows")]


def test_top_n_and_condition_filters() -> None:
    top_n = _book(
        view=(
            "<filter class='categorical' column='[federated.x].[none:Region:nk]'>"
            "<groupfilter count='10' end='top' function='end' units='records'>"
            "<groupfilter direction='DESC' expression='SUM([Amount])' "
            "function='order'><groupfilter function='level-members' "
            "level='[none:Region:nk]' /></groupfilter></groupfilter></filter>"
        )
    )
    condition = _book(
        view=(
            "<filter class='categorical' column='[federated.x].[none:Region:nk]'>"
            "<groupfilter expression='SUM([Amount]) &gt; 100' function='filter'>"
            "<groupfilter function='level-members' level='[none:Region:nk]' />"
            "</groupfilter></filter>"
        )
    )
    assert _uses(top_n) == [("use", "sheet", "Sheet 1", "Top N")]
    assert _uses(top_n, "[Region]") == [("use", "sheet", "Sheet 1", "filter")]
    assert _uses(condition) == [("use", "sheet", "Sheet 1", "condition")]


def test_skipped_subtrees() -> None:
    chain = "[federated.x].[sum:Amount:qk]"
    root = _book(
        ds=(
            "<connection class='federated'><cols>"
            "<map key='[Amount]' value='[Orders].[Amount]' /></cols></connection>"
            "<metadata-records><metadata-record class='column'>"
            "<local-name>[Amount]</local-name></metadata-record></metadata-records>"
        ),
        top=(
            "<windows><window class='worksheet' name='Sheet 1'><cards>"
            f"<card param='{chain}' type='filter' /></cards></window></windows>"
            f"<thumbnails><thumbnail name='Sheet 1'>{chain}</thumbnail></thumbnails>"
        ),
    )
    assert _uses(root) == []


def test_datasource_field_places() -> None:
    root = _book(
        ds=(
            _net("[Amount] * 0.8")
            + "<column caption='Amount (bin)' datatype='integer' "
            "name='[Amount (bin)]' role='dimension' type='ordinal'>"
            "<calculation class='bin' decimals='0' formula='[Amount]' peg='0' "
            "size-parameter='[Parameters].[Parameter 1]' /></column>"
            "<column caption='Region (group)' datatype='string' "
            "name='[Region (group)]' role='dimension' type='nominal'>"
            "<calculation class='categorical-bin' column='[Region]' new-bin='true'>"
            "<bin default-name='false' value='&quot;East&quot;'>"
            "<value>&quot;East&quot;</value></bin></calculation></column>"
            "<group caption='Top Regions' name='[Top Regions]' "
            "name-style='unqualified' user:ui-builder='filter-group'>"
            "<groupfilter function='member' level='[Region]' "
            "member='&quot;East&quot;' /></group>"
        )
    )
    assert _uses(root) == [
        ("use", "formula", "Net", "formula"),
        ("use", "bin", "Amount (bin)", "bin"),
    ]
    assert _uses(root, "[Region]") == [
        ("use", "group", "Region (group)", "group"),
        ("use", "set", "Top Regions", "set definition"),
    ]
    assert _uses(root, "[Parameter 1]", "Parameters") == [
        ("use", "bin", "Amount (bin)", "bin")
    ]


def test_measure_names_filter_member() -> None:
    root = _book(
        view=(
            "<filter class='categorical' column='[federated.x].[:Measure Names]'>"
            "<groupfilter function='member' level='[:Measure Names]' "
            "member='&quot;[federated.x].[sum:Amount:qk]&quot;' /></filter>"
        )
    )
    assert _uses(root) == [("use", "sheet", "Sheet 1", "filter")]


def test_unknown_tag_is_other() -> None:
    root = _book(view="<mystery field='[federated.x].[sum:Amount:qk]' />")
    assert _uses(root) == [("use", "sheet", "Sheet 1", "other: mystery")]
