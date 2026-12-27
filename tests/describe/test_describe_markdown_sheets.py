"""The worksheet, dashboard and action sections of the command describe."""

import io
from collections.abc import Callable
from pathlib import Path

from describe_samples import build_dashboard_sample
from lxml import etree

from tableau_local_mcp.describe.markdown import _describe_markdown
from tableau_local_mcp.tools.actions import AddActionInput, tableau_add_action
from tableau_local_mcp.twb_writer import xml_parser
from tableau_local_mcp.workbook_io import _parse_workbook

_DS = "federated.a"
_SALES = f"[{_DS}].[sum:Sales:qk]"
_REGION = f"[{_DS}].[none:Region:nk]"
_CATEGORY = f"[{_DS}].[none:Category:nk]"

_DEPS = f"""
<datasource-dependencies datasource='{_DS}'>
  <column-instance column='[Sales]' derivation='Sum' name='[sum:Sales:qk]' pivot='key' type='quantitative' />
  <column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal' />
  <column-instance column='[Category]' derivation='None' name='[none:Category:nk]' pivot='key' type='nominal' />
</datasource-dependencies>"""

_ORDERS = f"""
<datasource caption='Orders' name='{_DS}'>
  <column caption='Sales' datatype='real' name='[Sales]' role='measure' type='quantitative' />
  <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
  <column caption='Category' datatype='string' name='[Category]' role='dimension' type='nominal' />
</datasource>"""

_PLAN = """
<datasource caption='Plan' name='federated.b'>
  <column caption='Target' datatype='real' name='[Target]' role='measure' type='quantitative' />
</datasource>"""

_PANE = (
    "<panes><pane><mark class='Bar' /><encodings>"
    f"<color column='{_CATEGORY}' /><size column='{_SALES}' />"
    "</encodings></pane></panes>"
)


def _member(value: str) -> str:
    return f"<groupfilter function='member' level='[none:Region:nk]' member='&quot;{value}&quot;' />"


def _region_filter(group: str = "", values: tuple[str, ...] = ()) -> str:
    grouped = f" filter-group='{group}'" if group else ""
    members = "".join(_member(v) for v in values)
    inner = f"<groupfilter function='union'>{members}</groupfilter>" if values else ""
    return f"<filter class='categorical' column='{_REGION}'{grouped}>{inner}</filter>"


def _sheet(name: str, view: str = "", table: str = "", head: str = "") -> str:
    return f"""
<worksheet name='{name}'>{head}
  <table>
    <view>
      <datasources><datasource caption='Orders' name='{_DS}' /></datasources>{_DEPS}{view}
    </view>
    {table}
    <rows>{_REGION}</rows>
    <cols>{_SALES}</cols>
  </table>
</worksheet>"""


def _workbook(
    sheets: str,
    *,
    datasources: str = _ORDERS,
    dashboards: str = "",
    actions: str = "",
    windows: str = "",
) -> str:
    return f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>{datasources}</datasources>
  <actions>{actions}</actions>
  <worksheets>{sheets}</worksheets>
  <dashboards>{dashboards}</dashboards>
  <windows>{windows}</windows>
</workbook>
"""


def _markdown(xml: str) -> str:
    root = etree.parse(io.BytesIO(xml.encode("utf-8")), xml_parser()).getroot()
    return _describe_markdown(root, "wb.twb")


def _section(text: str, heading: str) -> list[str]:
    """Return the lines of one ``##`` section, without its heading."""
    rest = text.split(f"\n{heading}\n", 1)[1]
    return rest.split("\n\n", 1)[0].splitlines()


def _headings(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("## ")]


def test_worksheet_section_in_file_order() -> None:
    view = (
        f"<computed-sort column='{_REGION}' direction='DESC' using='{_SALES}' />"
        f"<reference-line axis-column='{_SALES}' formula='average' id='refline0'"
        " label-type='automatic' />"
    )
    text = _markdown(_workbook(_sheet("Regions", view, _PANE)))

    assert _section(text, "## Worksheet Regions") == [
        "- rows: Region",
        "- columns: SUM(Sales)",
        "- marks: Bar",
        "- color: Category",
        "- size: SUM(Sales)",
        "- sort Region descending by SUM(Sales)",
        "- reference line on SUM(Sales), label automatic, value average",
        "- legends: color Category hidden, size SUM(Sales) hidden",
        "- tooltip: default",
    ]
    assert "refline0" not in text


def _bucket(value: str) -> str:
    return f"<bucket>&quot;{value}&quot;</bucket>"


def _manual_sort(*values: str) -> str:
    buckets = "".join(_bucket(v) for v in values)
    return (
        f"<manual-sort column='{_REGION}' direction='ASC'>"
        f"<dictionary>{buckets}</dictionary></manual-sort>"
    )


def test_manual_sort_and_reference_line_label_text() -> None:
    view = _manual_sort("West", "East", "North", "South") + (
        f"<reference-line axis-column='{_SALES}' id='refline0' label='Target'"
        " label-type='custom' value='100' />"
    )
    text = _markdown(_workbook(_sheet("Regions", view)))

    lines = _section(text, "## Worksheet Regions")
    assert "- sort Region (4): West, East, North, South" in lines, lines
    assert '- reference line on SUM(Sales), label "Target", value 100' in lines, lines
    assert not any("ascending" in line for line in lines), lines


def test_natural_sort_keeps_its_direction() -> None:
    view = f"<natural-sort column='{_REGION}' direction='ASC' />"
    text = _markdown(_workbook(_sheet("Regions", view)))

    assert "- sort Region ascending" in _section(text, "## Worksheet Regions")


def test_long_manual_order_wraps() -> None:
    order = [f"Region number {i:03}" for i in range(200)]
    text = _markdown(_workbook(_sheet("Regions", _manual_sort(*order))))

    lines = _section(text, "## Worksheet Regions")
    wrapped = [line for line in lines if line.startswith(("- sort ", "  "))]
    assert wrapped[0].startswith("- sort Region (200): Region number 000"), lines
    assert len(wrapped) > 1, lines
    assert all(len(line) <= 1_000 for line in wrapped), lines
    shown = " ".join(line.strip() for line in wrapped).split(": ", 1)[1]
    assert shown.split(", ") == order


def test_axis_title_and_fixed_range() -> None:
    style = (
        "<style><style-rule element='axis'>"
        f"<format attr='title' class='0' field='{_SALES}' scope='cols'"
        " value='Revenue' />"
        f"<encoding attr='space' class='0' field='{_SALES}' field-type='quantitative'"
        " max='1000.0' min='0.0' range-type='fixed' scope='cols' type='space' />"
        "<format attr='title' value='' />"
        "</style-rule></style>"
    )
    text = _markdown(_workbook(_sheet("Regions", table=_PANE + style)))

    lines = _section(text, "## Worksheet Regions")
    assert lines[-4:] == [
        '- axis SUM(Sales): title "Revenue", range 0.0 to 1000.0',
        "- axes: title hidden",
        "- legends: color Category hidden, size SUM(Sales) hidden",
        "- tooltip: default",
    ], lines


def test_legends_shown_and_hidden() -> None:
    windows = (
        "<window class='worksheet' name='Regions'><cards><edge name='right'>"
        f"<strip size='160'><card param='{_CATEGORY}' type='color' /></strip>"
        "</edge></cards></window>"
    )
    text = _markdown(_workbook(_sheet("Regions", table=_PANE), windows=windows))

    lines = _section(text, "## Worksheet Regions")
    assert "- legends: color Category shown, size SUM(Sales) hidden" in lines, lines


def test_compute_using_of_a_table_calculation() -> None:
    calc = (
        "<column caption='Running Total' datatype='real' name='[Calculation_1]'"
        " role='measure' type='quantitative'>"
        "<calculation class='tableau' formula='RUNNING_SUM(SUM([Sales]))'>"
        "<table-calc ordering-type='Field'>"
        f"<order field='[{_DS}].[Category]' /><order field='[{_DS}].[Region]' />"
        "</table-calc></calculation></column>"
    )
    orders = _ORDERS.replace("</datasource>", f"{calc}</datasource>")
    view = (
        f"<datasource-dependencies datasource='{_DS}'>{calc}</datasource-dependencies>"
    )
    text = _markdown(_workbook(_sheet("Regions", view), datasources=orders))

    lines = _section(text, "## Worksheet Regions")
    assert "- compute using Running Total: Category, Region" in lines, lines


def test_hidden_flag_and_datasource_line() -> None:
    sheets = _sheet("Shown") + _sheet("Gone")
    windows = (
        "<window class='worksheet' name='Shown' />"
        "<window class='worksheet' hidden='true' name='Gone' />"
    )
    one = _markdown(_workbook(sheets, windows=windows))
    two = _markdown(_workbook(sheets, datasources=_ORDERS + _PLAN, windows=windows))

    assert _section(one, "## Worksheet Gone")[0] == "- hidden"
    assert "- hidden" not in _section(one, "## Worksheet Shown")
    assert "- datasource Orders" not in one
    assert _section(two, "## Worksheet Gone")[:2] == ["- hidden", "- datasource Orders"]
    assert _section(two, "## Worksheet Shown")[0] == "- datasource Orders"


def test_datasource_filter_goes_into_its_datasource() -> None:
    orders = _ORDERS.replace(
        "</datasource>",
        "<filter class='categorical' column='[Region]'>"
        "<groupfilter function='member' level='[Region]' member='&quot;East&quot;' />"
        "</filter></datasource>",
    )
    text = _markdown(_workbook(_sheet("Regions"), datasources=orders))

    own = text.split("## Datasource Orders\n")[1].split("\n## ")[0]
    assert own.split("### Filters\n")[1].splitlines() == [
        "- Region (categorical)",
        "  - include East",
    ]
    assert not any("filter" in line for line in _section(text, "## Worksheet Regions"))


def test_sheets_dashboards_and_actions_sorted_by_name() -> None:
    sheets = _sheet("b") + _sheet("A") + _sheet("c")
    dashboards = "<dashboard name='Zoom' /><dashboard name='main' />"
    actions = "".join(
        f"<action caption='{caption}' name='{name}'><activation type='on-select' />"
        f"<source dashboard='main' type='sheet' worksheet='A' />"
        "<command command='tsc:brush'><param name='target' value='main' /></command>"
        "</action>"
        for caption, name in (
            ("Zed", "[Action0]"),
            ("Alpha", "[Action2]"),
            ("Alpha", "[Action1]"),
        )
    )
    text = _markdown(_workbook(sheets, dashboards=dashboards, actions=actions))

    assert _headings(text)[1:] == [
        "## Worksheet A",
        "## Worksheet b",
        "## Worksheet c",
        "## Dashboard main",
        "## Dashboard Zoom",
        "## Actions",
    ]
    names = [line.split(":")[0] for line in _section(text, "## Actions")]
    assert names == ["- Alpha ([Action1])", "- Alpha ([Action2])", "- Zed"]


def test_prepared_dashboard(tmp_path: Path, run_tool: Callable[..., str]) -> None:
    path = build_dashboard_sample(tmp_path, run_tool)
    added = run_tool(
        tableau_add_action,
        AddActionInput,
        filepath=str(path),
        dashboard_name="Overview",
        action_name="Map Region",
        action_type="filter",
        source_worksheets=["Regions"],
        target_worksheets=["Products"],
        field_mappings={"Region": "Region"},
    )
    assert added.startswith("Added action"), added

    text = _describe_markdown(_parse_workbook(str(path)).getroot(), "demo.twbx")

    assert _section(text, "## Dashboard Overview") == [
        "- size 1000×800",
        '- title: "Sales 2025"',
        "- zones (x,y w×h, 100000 = full width/height):",
        "  - vert 0,10000 100000×90000",
        "    - horz 0,10000 100000×83750 even",
        "      - worksheet Regions 0,10000 50000×83750",
        "      - worksheet Products 50000,10000 50000×83750",
        '    - text "Preliminary numbers" 0,93750 100000×6250',
        '  - title "Sales 2025" 0,0 100000×10000',
        "  - filter Region of Regions 80000,10000 20000×20000",
    ]
    assert _section(text, "## Actions") == [
        "- Filter Products: filter, on select; Regions → Products",
        "- Map Region: filter, on select; Regions → Products; fields Region → Region",
    ]
    assert "none:Region:nk" not in text


def _zone(kind: str, zone_id: str = "2", x: str = "0", attrs: str = "") -> str:
    return (
        f"<zone h='50000' id='{zone_id}' type-v2='{kind}' w='50000' x='{x}' y='0'"
        f" {attrs} />"
    )


def _dashboard(zones: str, head: str = "") -> str:
    return (
        f"<dashboard name='D'>{head}"
        "<size maxheight='800' maxwidth='1000' minheight='800' minwidth='1000' />"
        f"<zones>{zones}</zones></dashboard>"
    )


def test_links_with_a_secret_are_hidden() -> None:
    zones = _zone("web", attrs="url='https://x/?token=abc'") + _zone(
        "web", "3", attrs="url='https://x/?region=&lt;Region&gt;'"
    )
    actions = (
        "<action caption='Open' name='[Action1]'><activation type='on-select' />"
        "<source dashboard='D' type='sheet' worksheet='A' />"
        "<link expression='https://x/?password=abc' /></action>"
        "<action caption='Show' name='[Action2]'><activation type='on-select' />"
        "<source dashboard='D' type='sheet' worksheet='A' />"
        "<link expression='https://x/?region=&lt;Region&gt;' /></action>"
    )
    text = _markdown(
        _workbook(_sheet("A"), dashboards=_dashboard(zones), actions=actions)
    )

    assert _section(text, "## Dashboard D")[2:] == [
        "  - web link hidden 0,0 50000×50000",
        "  - web https://x/?region=<Region> 0,0 50000×50000",
    ]
    assert _section(text, "## Actions") == [
        "- Open: url, on select; A; url link hidden",
        "- Show: url, on select; A; url https://x/?region=<Region>",
    ]
    assert "abc" not in text


def test_shared_filters_name_the_other_sheet() -> None:
    sheets = (
        _sheet("A", _region_filter("3"))
        + _sheet("B", _region_filter("3"))
        + _sheet("C", _region_filter("4"))
    )
    text = _markdown(_workbook(sheets))

    assert "- filter Region (categorical), shared with B" in _section(
        text, "## Worksheet A"
    )
    assert "- filter Region (categorical), shared with A" in _section(
        text, "## Worksheet B"
    )
    assert "- filter Region (categorical)" in _section(text, "## Worksheet C")


def test_formatted_texts_show_only_the_run_text() -> None:
    title = (
        "<layout-options><title><formatted-text>"
        "<run hyperlink='https://secret.example/t'>Sales</run>"
        "<run>Æ&#10;by Region [draft]</run>"
        "</formatted-text></title></layout-options>"
    )
    tooltip = (
        "<panes><pane><customized-tooltip><formatted-text>"
        "<run hyperlink='https://secret.example/?token=x'>Open</run>"
        f"<run>Æ&#10;Total: &lt;{_SALES}&gt; [draft]</run>"
        "<run vizref='B'>&lt;Sheet name=&quot;B&quot;&gt;</run>"
        "</formatted-text></customized-tooltip></pane></panes>"
    )
    text = _markdown(_workbook(_sheet("A", table=tooltip, head=title) + _sheet("B")))

    lines = _section(text, "## Worksheet A")
    assert '- title: "Sales by Region [draft]"' in lines
    assert (
        '- tooltip: custom: "Open Total: SUM(Sales) [draft]<Sheet name="B">"' in lines
    )
    assert "- Viz in Tooltip: B" in lines
    assert "secret.example" not in text
    assert "Æ" not in text


def test_indented_tooltip_shows_only_the_joined_run_texts() -> None:
    # Tableau saves a tooltip with one run per indented line.
    tooltip = f"""
<panes>
  <pane>
    <customized-tooltip>
      <formatted-text>
        <run fontcolor='#787878'>Region:&#9;</run>
        <run bold='true'>&lt;{_REGION}&gt;</run>
        <run>Æ&#10;</run>
        <run>Sales: &lt;{_SALES}&gt;</run>
      </formatted-text>
    </customized-tooltip>
  </pane>
</panes>"""
    text = _markdown(_workbook(_sheet("A", table=tooltip)))

    assert '- tooltip: custom: "Region:\tRegion Sales: SUM(Sales)"' in _section(
        text, "## Worksheet A"
    )


def test_filter_values_sorted() -> None:
    text = _markdown(_workbook(_sheet("A", _region_filter(values=("West", "East")))))

    assert _section(text, "## Worksheet A")[3:6] == [
        "- filter Region (categorical)",
        "  - include East",
        "  - include West",
    ]


def test_moving_a_zone_changes_its_line_and_ids_change_nothing() -> None:
    def text(zone_id: str, x: str) -> str:
        zones = _zone("text", zone_id, x) + _zone("blank", "9")
        return _markdown(_workbook(_sheet("A"), dashboards=_dashboard(zones)))

    base = text("2", "0")

    assert text("17", "0") == base
    moved = text("2", "50000").splitlines()
    changed = [line for line in moved if line not in base.splitlines()]
    assert changed == ["  - text 50000,0 50000×50000"]


def test_dashboard_title_needs_a_title_zone() -> None:
    head = (
        "<layout-options><title><formatted-text><run>Sales 2025</run>"
        "</formatted-text></title></layout-options>"
    )
    with_zone = _dashboard(_zone("title") + _zone("blank", "3"), head)
    without = _dashboard(_zone("blank", "3"), head)

    shown = _markdown(_workbook(_sheet("A"), dashboards=with_zone))
    gone = _markdown(_workbook(_sheet("A"), dashboards=without))

    assert '- title: "Sales 2025"' in _section(shown, "## Dashboard D")
    assert not any(
        line.startswith("- title") for line in _section(gone, "## Dashboard D")
    )


def test_even_container_and_fixed_child_are_named() -> None:
    zones = (
        "<zone h='100000' id='3' layout-strategy-id='distribute-evenly'"
        " param='horz' type-v2='layout-flow' w='100000' x='0' y='0'>"
        "<zone h='100000' id='4' name='A' w='50000' x='0' y='0' />"
        "</zone>"
        "<zone h='100000' id='5' param='horz' type-v2='layout-flow' w='100000'"
        " x='0' y='0'>"
        "<zone fixed-size='200' h='100000' id='6' is-fixed='true' name='A'"
        " w='16667' x='0' y='0' />"
        "</zone>"
    )
    text = _markdown(_workbook(_sheet("A"), dashboards=_dashboard(zones)))

    lines = _section(text, "## Dashboard D")
    assert "  - horz 0,0 100000×100000 even" in lines
    assert "    - worksheet A 0,0 50000×100000" in lines
    assert "  - horz 0,0 100000×100000" in lines
    assert "    - worksheet A 0,0 16667×100000 fixed 200px" in lines
