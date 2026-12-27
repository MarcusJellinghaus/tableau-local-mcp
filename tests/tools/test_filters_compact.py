"""tableau_list_filters: one line per filter, every value with worksheet_name."""

import re
from collections.abc import Callable
from pathlib import Path

from two_datasources import TWO_DATASOURCES_TWB

from tableau_local_mcp.tools.filters import ListFiltersInput, tableau_list_filters

_DS = "federated.a"

_DEPS = f"""
          <datasource-dependencies datasource='{_DS}'>
            <column-instance column='[Amount]' derivation='Sum' name='[sum:Amount:qk]' pivot='key' type='quantitative' />
            <column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal' />
            <column-instance column='[Category]' derivation='None' name='[none:Category:nk]' pivot='key' type='nominal' />
          </datasource-dependencies>"""


def _member(value: str, level: str) -> str:
    return (
        f"<groupfilter function='member' level='[{level}]' "
        f"member='&quot;{value}&quot;' />"
    )


def _include(level: str, count: int) -> str:
    members = "".join(_member(f"R{i}", level) for i in range(count))
    return (
        f"<filter class='categorical' column='[{_DS}].[none:{level}:nk]'>"
        f"<groupfilter function='union'>{members}</groupfilter></filter>"
    )


def _exclude(level: str, count: int) -> str:
    members = "".join(_member(f"C{i}", level) for i in range(count))
    return (
        f"<filter class='categorical' column='[{_DS}].[none:{level}:nk]'>"
        f"<groupfilter function='except'>"
        f"<groupfilter function='level-members' level='[{level}]' />"
        f"<groupfilter function='union'>{members}</groupfilter>"
        f"</groupfilter></filter>"
    )


_RANGE = (
    f"<filter class='quantitative' column='[{_DS}].[sum:Amount:qk]' "
    "included-values='in-range'><min>0</min><max>100</max></filter>"
)


def _sheet(name: str, filters: str = "") -> str:
    return f"""
    <worksheet name='{name}'>
      <table>
        <view>
          <datasources><datasource caption='Orders' name='{_DS}' /></datasources>{_DEPS}{filters}
        </view>
        <rows>[{_DS}].[none:Region:nk]</rows>
        <cols>[{_DS}].[sum:Amount:qk]</cols>
      </table>
    </worksheet>"""


_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Category' datatype='string' name='[Category]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets>{
    _sheet("Sheet 1", _include("Region", 12) + _exclude("Category", 11) + _RANGE)
}{_sheet("Sheet 2")}{_sheet("Sheet 3", _include("Region", 2))}
  </worksheets>
  <dashboards>
    <dashboard name='Story 1' type='storyboard'>
      <zones>
        <zone h='100000' id='1' type-v2='flipboard' w='100000' x='0' y='0'>
          <flipboard active-id='1'>
            <story-points>
              <story-point captured-sheet='Sheet 1' id='1'>
                <worksheet name='Story Sheet'>
                  <table><view>{_include("Region", 1)}</view></table>
                </worksheet>
              </story-point>
            </story-points>
          </flipboard>
        </zone>
      </zones>
    </dashboard>
  </dashboards>
</workbook>
"""


def _filters(run_tool: Callable[..., str], path: Path, **names: str) -> str:
    return run_tool(tableau_list_filters, ListFiltersInput, filepath=str(path), **names)


def test_overview_names_every_filter_with_its_count(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _filters(run_tool, write_twb(_TWB))

    assert reply.splitlines() == [
        "4 filters",
        "Sheet 1: Region (categorical, 12 values)",
        "Sheet 1: Category (categorical, excludes 11 values)",
        "Sheet 1: SUM(Amount) (quantitative, range 0 to 100)",
        "Sheet 3: Region (categorical, 2 values)",
    ], reply


def test_overview_leaves_out_the_copies_nested_in_a_story(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _filters(run_tool, write_twb(_TWB))

    assert "Story Sheet" not in reply, reply
    assert "1 value)" not in reply


def test_worksheet_name_shows_every_value(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _filters(run_tool, write_twb(_TWB), worksheet_name="sheet 1")

    included = ", ".join(f'"R{i}"' for i in range(12))
    excluded = ", ".join(f'"C{i}"' for i in range(11))
    assert reply.split("\n\n") == [
        f"Sheet 1: none:Region:nk (categorical)\ninclude (12): {included}",
        f"Sheet 1: none:Category:nk (categorical)\nexclude (11): {excluded}",
        "Sheet 1: sum:Amount:qk (quantitative)\nrange 0 to 100",
    ], reply


def test_sheet_without_filters_says_so_about_the_sheet(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _filters(run_tool, write_twb(_TWB), worksheet_name="Sheet 2")

    assert reply == "Sheet 2 has no filters.", reply


def test_worksheet_name_leaves_out_the_other_sheets_filters(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _filters(run_tool, write_twb(_TWB), worksheet_name="Sheet 3")

    assert reply.startswith("Sheet 3: none:Region:nk (categorical)\n"), reply
    assert "Sheet 1" not in reply
    assert "Category" not in reply
    assert "Amount" not in reply


def _with_datasource_filters() -> str:
    sales_filter = (
        "<filter class='categorical' column='[Region]'><groupfilter function='union'>"
        f"{_member('East', 'Region')}{_member('West', 'Region')}"
        "</groupfilter></filter>"
    )
    plan_filter = (
        "<filter class='quantitative' column='[Amount]' included-values='in-range'>"
        "<min>1</min><max>5</max></filter>"
    )
    sales_end = (
        "<column datatype='date' name='[Due [x]]]' role='dimension' type='ordinal' />"
    )
    plan_end = "formula='[Amount] * 3' />\n      </column>"
    assert sales_end in TWO_DATASOURCES_TWB and plan_end in TWO_DATASOURCES_TWB
    return TWO_DATASOURCES_TWB.replace(sales_end, sales_end + sales_filter).replace(
        plan_end, plan_end + plan_filter
    )


def test_worksheet_name_shows_only_the_filters_of_its_datasources(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _filters(
        run_tool, write_twb(_with_datasource_filters()), worksheet_name="Sheet 2"
    )

    assert reply.split("\n\n") == [
        "datasource Plan: [Amount] (quantitative)\nrange 1 to 5",
        "Sheet 2 has no filters.",
    ], reply


def test_overview_shows_the_filters_of_every_datasource(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _filters(run_tool, write_twb(_with_datasource_filters()))

    assert reply.splitlines() == [
        "2 filters",
        "datasource Sales: Region (categorical, 2 values)",
        "datasource Plan: Amount (quantitative, range 1 to 5)",
    ], reply


def test_overview_names_a_datasource_filter_by_its_caption(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    calc = (
        "<column caption='Profit Ratio' datatype='real' name='[Calculation_1]' "
        "role='measure' type='quantitative'>"
        "<calculation class='tableau' formula='[Amount] / 2' /></column>"
        "<filter class='quantitative' column='[Calculation_1]' "
        "included-values='in-range'><min>0</min><max>1</max></filter>"
    )
    anchor = "<column caption='Category' datatype='string' name='[Category]' role='dimension' type='nominal' />"
    assert anchor in _TWB
    twb = _TWB.replace(anchor, anchor + calc, 1)

    reply = _filters(run_tool, write_twb(twb))

    assert "datasource Orders: Profit Ratio (quantitative, range 0 to 1)" in (
        reply.splitlines()
    ), reply
    assert "Calculation_1" not in reply, reply


def test_many_filters_stop_after_a_complete_line(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    sheets = "".join(
        f"<worksheet name='Sheet {i}'><table><view>"
        "<filter class='categorical' column='[Region]' /></view></table></worksheet>"
        for i in range(950)
    )
    twb = (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'>"
        f"<worksheets>{sheets}</worksheets></workbook>\n"
    )

    lines = _filters(run_tool, write_twb(twb)).splitlines()

    assert lines[0] == "950 filters", lines[0]
    assert re.fullmatch(r"\d+ of 950 shown, filter by worksheet_name", lines[-1]), (
        lines[-1]
    )
    shown = int(lines[-1].split()[0])
    assert lines[1:-1] == [f"Sheet {i}: Region (categorical)" for i in range(shown)]


def test_cut_details_of_one_worksheet_give_no_hint(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    big = _include("Region", 1_500) + _include("Category", 1_500)
    twb = _TWB.replace(_sheet("Sheet 2"), _sheet("Sheet 2", big), 1)

    reply = _filters(run_tool, write_twb(twb), worksheet_name="Sheet 2")

    blocks = reply.split("\n\n")
    assert blocks[-1] == "1 of 2 shown", blocks[-1]
    assert blocks[0].startswith("Sheet 2: none:Region:nk (categorical)\n"), blocks[0]
    assert len(blocks) == 2
