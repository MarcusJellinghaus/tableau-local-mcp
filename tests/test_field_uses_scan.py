"""Tests for the scan of a workbook and the direct uses of one field."""

import html
import shutil
from pathlib import Path

import pytest
from llm_test_setups import SAMPLE, _edit
from lxml import etree

from tableau_local_mcp.checks.read import read_twb
from tableau_local_mcp.field_reading import (
    _all_fields,
    _instance_columns,
    _instance_label,
)
from tableau_local_mcp.field_uses import _find_uses, _measure_values


def _ds(root: etree._Element, name: str) -> etree._Element:
    found = root.find(f"./datasources/datasource[@name='{name}']")
    assert found is not None, name
    return found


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
    sheets: str = "",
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
    {sheets}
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
    return [
        (u.role, u.kind, u.name, u.place)
        for u in _find_uses(root, ds, elem)
        if u.direct
    ]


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
    assert _uses(root) == [("use", "action", "Open", "URL action")]
    assert _uses(root, "[Region]") == [("use", "action", "Search", "URL action")]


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


_REGION_SET = (
    "<group caption='Top Regions' name='[Region]' name-style='unqualified' "
    "user:ui-builder='filter-group'><groupfilter function='member' level='[Region]' "
    "member='&quot;East&quot;' /></group>"
)


def _sheet(name: str, *, view: str = "", table: str = "") -> str:
    return (
        f"<worksheet name='{name}'><table><view><datasources>"
        f"<datasource name='federated.x' /></datasources>{view}</view>{table}"
        "</table></worksheet>"
    )


def test_field_and_set_with_same_name() -> None:
    root = _book(
        ds=(
            "<column caption='InRegion' datatype='boolean' name='[InRegion]' "
            "role='dimension' type='nominal'><calculation class='tableau' "
            "formula='[Region] = &quot;East&quot;' /></column>" + _REGION_SET
        ),
        table="<rows>[federated.x].[none:Region:nk]</rows>",
        sheets=(
            _sheet("Sheet 2", table="<rows>[federated.x].[io:Region:nk]</rows>")
            + _sheet(
                "Sheet 3",
                view=(
                    "<filter class='categorical' column='[federated.x].[Region]'>"
                    "<groupfilter function='member' level='[Region]' "
                    "member='&quot;East&quot;' /></filter>"
                ),
            )
        ),
    )
    assert _uses(root, "[Region]", tag="column") == [
        ("use", "formula", "InRegion", "formula"),
        ("use", "set", "Top Regions", "set definition"),
        ("use", "sheet", "Sheet 1", "rows"),
        ("use", "sheet", "Sheet 3", "filter"),
    ]
    assert _uses(root, "[Region]", tag="group") == [
        ("use", "formula", "InRegion", "formula"),
        ("use", "sheet", "Sheet 2", "rows"),
        ("use", "sheet", "Sheet 3", "filter"),
    ]


def test_set_action_target_group_is_set_use() -> None:
    root = _book(
        ds=_REGION_SET,
        top=(
            "<actions><edit-group-action caption='SetS' name='[Action4]'><params>"
            "<param name='target-group' value='[federated.x].[Region]' />"
            "</params></edit-group-action></actions>"
        ),
    )
    assert _uses(root, "[Region]", tag="group") == [
        ("use", "action", "SetS", "set action")
    ]
    assert _uses(root, "[Region]", tag="column") == [
        ("use", "set", "Top Regions", "set definition")
    ]


def test_combined_field_group_instance() -> None:
    root = _book(
        ds=(
            "<group caption='Combined' name='[Combined]' name-style='unqualified'>"
            "<groupfilter function='crossjoin'>"
            "<groupfilter function='level-members' level='[Region]' />"
            "</groupfilter></group>"
        ),
        table="<rows>[federated.x].[none:Combined:nk]</rows>",
    )
    assert _uses(root, "[Combined]") == [("use", "sheet", "Sheet 1", "rows")]


def test_caption_references_in_actions() -> None:
    root = _book(
        top=(
            "<actions>"
            "<action caption='Open' name='[Action1]'><activation type='on-select' />"
            "<link expression='https://example.com/?r=&lt;Region&gt;' /></action>"
            "<action caption='Mark' name='[Action2]'><activation type='on-select' />"
            "<command command='tsc:brush'>"
            "<param name='field-captions' value='Amount,Region' /></command></action>"
            "<action caption='Enc' name='[Action3]'><activation type='on-select' />"
            "<link expression='https://example.com/?r=%3CRegion%3E' /></action>"
            "</actions>"
        )
    )
    assert _uses(root, "[Region]") == [
        ("use", "action", "Open", "URL action"),
        ("use", "action", "Mark", "highlight action"),
        ("use", "action", "Enc", "URL action"),
    ]
    assert _uses(root) == [("use", "action", "Mark", "highlight action")]


_SQL = (
    "name='Custom SQL Query' type='text'>SELECT [Amount] FROM "
    "[dbo].[Orders] WHERE [Region] = &lt;[Parameters].[Parameter 1]&gt;"
)
_PREFIXED = "_.fcp.ObjectModelEncapsulateLegacy.true...relation"


@pytest.mark.parametrize(
    "ds",
    [
        f"<connection class='federated'><relation {_SQL}</relation></connection>",
        f"<connection class='federated'><{_PREFIXED} {_SQL}</{_PREFIXED}></connection>",
        "<object-graph><objects><object caption='Q' id='Q_1'><properties context=''>"
        f"<relation {_SQL}</relation></properties></object></objects></object-graph>",
    ],
    ids=["connection", "prefixed_tag", "object_graph"],
)
def test_custom_sql_keeps_only_parameters(ds: str) -> None:
    root = _book(ds=ds)
    assert _uses(root, "[Parameter 1]", "Parameters") == [
        ("use", "datasource", "Sales", "custom SQL")
    ]
    assert _uses(root) == []
    assert _uses(root, "[Region]") == []


def test_slices_and_filter_give_one_use() -> None:
    root = _book(
        view=(
            "<filter class='categorical' column='[federated.x].[none:Region:nk]'>"
            "<groupfilter function='level-members' level='[none:Region:nk]' />"
            "</filter><slices><column>[federated.x].[none:Region:nk]</column></slices>"
        )
    )
    assert _uses(root, "[Region]") == [("use", "sheet", "Sheet 1", "filter")]


def test_worksheet_nested_in_story_is_skipped() -> None:
    root = _book(
        top=(
            "<dashboards><dashboard name='Story 1' type='storyboard'>"
            "<worksheet name='Nested'><table>"
            "<rows>[federated.x].[sum:Amount:qk]</rows></table></worksheet>"
            "</dashboard></dashboards>"
        )
    )
    assert _uses(root) == []


def _instance(derivation: str, column: str = "Amount") -> str:
    return (
        f"<column-instance column='[{column}]' derivation='{derivation}' "
        f"name='[{derivation.lower()}:{column}:qk]' pivot='key' type='quantitative' />"
    )


def _deps(*instances: str) -> str:
    return (
        "<datasource-dependencies datasource='federated.x'>"
        + "".join(instances)
        + "</datasource-dependencies>"
    )


def _panes(*encodings: str) -> str:
    return f"<panes><pane><encodings>{''.join(encodings)}</encodings></pane></panes>"


_MULTIPLE_TEXT = "<text column='[federated.x].[Multiple Values]' />"


def _sheet_1(root: etree._Element) -> etree._Element:
    found = root.find("./worksheets/worksheet[@name='Sheet 1']")
    assert found is not None
    return found


def test_measure_values_listed_by_measure_names_filter() -> None:
    root = _book(
        view=(
            _deps(_instance("Sum"), _instance("Avg"))
            + "<filter class='categorical' column='[federated.x].[:Measure Names]'>"
            "<groupfilter function='member' level='[:Measure Names]' "
            "member='&quot;[federated.x].[sum:Amount:qk]&quot;' /></filter>"
        ),
        table=_panes(_MULTIPLE_TEXT),
    )
    assert _measure_values(root, _sheet_1(root)) == [("federated.x", "[sum:Amount:qk]")]
    label = _instance_label(
        root, "federated.x", "[sum:Amount:qk]", _instance_columns(root)
    )
    assert label == "SUM(Amount)"
    assert _uses(root) == [("use", "sheet", "Sheet 1", "Measure Values (sum)")]


def test_measure_values_without_filter_are_the_unused_measures() -> None:
    root = _book(
        view=(
            _deps(
                *(_instance(d) for d in ("Sum", "Avg", "Min", "Max", "Median", "Cnt")),
                "<column-instance column='[Region]' derivation='None' "
                "name='[none:Region:nk]' pivot='key' type='nominal' />",
            )
            + "<filter class='quantitative' column='[federated.x].[min:Amount:qk]' "
            "included-values='in-range' />"
            "<computed-sort column='[federated.x].[none:Region:nk]' direction='DESC' "
            "using='[federated.x].[max:Amount:qk]' />"
        ),
        table=(
            _panes(
                _MULTIPLE_TEXT, "<color column='[federated.x].[median:Amount:qk]' />"
            )
            + "<rows>[federated.x].[avg:Amount:qk]</rows>"
        ),
    )
    assert _measure_values(root, _sheet_1(root)) == [
        ("federated.x", "[sum:Amount:qk]"),
        ("federated.x", "[cnt:Amount:qk]"),
    ]


def test_measure_values_of_the_sample(tmp_path: Path) -> None:
    path = tmp_path / "demo.twbx"
    shutil.copyfile(SAMPLE, path)
    _edit(path, ("version='18.1'", "version='26.3'"))
    root = etree.fromstring(read_twb(path))
    labels = [
        _instance_label(root, ds_name, instance, _instance_columns(root))
        for ds_name, instance in _measure_values(root, _sheet_1(root))
    ]
    assert labels == ["row count", "SUM(Amount)"]
    ds = _ds(root, "federated.07fu49913oy1311csguh715cu05l")
    amount = next(f.elem for f in _all_fields(ds) if f.name == "[Amount]")
    assert _find_uses(root, ds, amount) != []


def test_sheet_without_multiple_values_has_no_measure_values() -> None:
    root = _book(
        view=_deps(_instance("Sum")), table="<rows>[federated.x].[Amount]</rows>"
    )
    assert _measure_values(root, _sheet_1(root)) == []
