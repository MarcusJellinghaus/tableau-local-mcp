"""XML snippets and edits on BASE_TWB for the tests of removing what may still be used.

Each edit takes the workbook text and returns it changed with ``_replace_once``, so a
change to BASE_TWB can't leave an edit silently unapplied. ``book`` applies edits and
parses the result.
"""

from collections.abc import Callable

from lxml import etree
from schema_cases.schema_case import BASE_TWB, _replace_once

from tableau_local_mcp.field_reading import _all_fields

Edit = Callable[[str], str]

SALES = "federated.sales"
PARAMETERS = "Parameters"
PARAMETER = "[Parameters].[Parameter 1]"

SUM_NET = f"[{SALES}].[sum:Net:qk]"
REGION_KEY = f"[{SALES}].[none:Region:nk]"
DATE_KEY = f"[{SALES}].[none:Order Date:ok]"

# Anchors in BASE_TWB
SALES_END = "    </datasource>\n  </datasources>"
PARAMETERS_END = "    </datasource>\n    <datasource caption='Sales'"
DATASOURCES_END = "  </datasources>\n  <worksheets>"
WORKSHEETS_END = "  </worksheets>"
DASHBOARDS_END = "  </dashboards>"
SHEET_1_COLS = f"<cols>[{SALES}].[sum:Amount:qk]</cols>"
SHEET_1_ROWS = f"<rows>{REGION_KEY}</rows>"
DEPS_END = "          </datasource-dependencies>"
PHONE_SIZE = "<size sizing-mode='vscroll' />"
PANE_OPEN = "<pane selection-relaxation-option='selection-relaxation-disallow'>"


def edits(*steps: Edit) -> Edit:
    """Return an edit that applies ``steps`` in order."""

    def edit(text: str) -> str:
        for step in steps:
            text = step(text)
        return text

    return edit


def replace_once(old: str, new: str) -> Edit:
    """Return an edit that replaces ``old``, which must occur once, by ``new``."""
    return lambda text: _replace_once(text, old, new)


def in_sheet_1(old: str, new: str) -> Edit:
    """Return an edit that replaces ``old`` once inside worksheet "Sheet 1"."""

    def edit(text: str) -> str:
        sheet_1, sep, rest = text.partition("<worksheet name='Sheet 2'>")
        return _replace_once(sheet_1, old, new) + sep + rest

    return edit


def in_sales(xml: str) -> Edit:
    """Return an edit that adds elements at the end of the Sales datasource."""
    return replace_once(SALES_END, xml + SALES_END)


def in_parameters(xml: str) -> Edit:
    """Return an edit that adds elements at the end of the Parameters datasource."""
    return replace_once(PARAMETERS_END, xml + PARAMETERS_END)


def in_sheet_1_deps(xml: str) -> Edit:
    """Return an edit that adds elements to the Sales dependencies of "Sheet 1"."""
    return in_sheet_1(DEPS_END, xml + DEPS_END)


def after_cols(xml: str) -> Edit:
    """Return an edit that adds table elements after the columns of "Sheet 1"."""
    return in_sheet_1(SHEET_1_COLS, SHEET_1_COLS + xml)


def workbook_actions(xml: str) -> Edit:
    """Return an edit that adds the workbook's own <actions>."""
    return replace_once(
        DATASOURCES_END, f"  </datasources>\n  <actions>{xml}</actions>\n  <worksheets>"
    )


def on_phone(xml: str) -> Edit:
    """Return an edit that adds zones to the Phone device layout of the dashboard Dash."""
    return replace_once(PHONE_SIZE, f"{PHONE_SIZE}<zones>{xml}</zones>")


def calc(caption: str, name: str, formula: str, *, attrs: str = "") -> str:
    """Return a calculated field of Sales; ``formula`` is written as XML attribute text."""
    return (
        f"<column caption='{caption}' datatype='real' name='{name}' role='measure' "
        f"type='quantitative' {attrs}><calculation class='tableau' "
        f"formula='{formula}' /></column>"
    )


# A calculated field Net of Sales that uses Amount and the parameter Threshold
NET = calc("Net", "[Net]", f"[Amount] * {PARAMETER}")
HIDDEN_NET = calc("Net", "[Net]", f"[Amount] * {PARAMETER}", attrs="hidden='true'")
NET_INSTANCE = (
    "<column-instance column='[Net]' derivation='Sum' name='[sum:Net:qk]' "
    "pivot='key' type='quantitative' />"
)
with_net = in_sales(NET)

# Net on the rows of Sheet 1
net_on_rows = edits(
    with_net,
    in_sheet_1_deps(NET_INSTANCE),
    in_sheet_1(SHEET_1_ROWS, f"<rows>{SUM_NET}</rows>"),
)

# A sheet that shows Net on its pages
net_on_pages = edits(
    with_net,
    in_sheet_1_deps(NET_INSTANCE),
    after_cols(f"<pages><column>{SUM_NET}</column></pages>"),
)

# The measure a combo chart leaves on its pane, found as ``other: pane``
net_left_on_pane = edits(
    with_net,
    in_sheet_1_deps(NET_INSTANCE),
    in_sheet_1(PANE_OPEN, PANE_OPEN.replace(">", f" y-axis-name='{SUM_NET}'>")),
)

NET_BIN = (
    "<column caption='Net (bin)' datatype='integer' name='[Net (bin)]' "
    "role='dimension' type='ordinal'><calculation class='bin' decimals='0' "
    "formula='[Net]' peg='0' size='10' /></column>"
)

NET_FILTER = (
    "<filter class='quantitative' column='[Net]' included-values='in-range'>"
    "<min>0</min></filter>"
)

# A datasource filter on Region with a condition on Net
NET_CONDITION = (
    "<filter class='categorical' column='[Region]'>"
    "<groupfilter expression='SUM([Net]) &gt; 100' function='filter'>"
    "<groupfilter function='level-members' level='[Region]' /></groupfilter></filter>"
)

# A datasource filter on Region that keeps the top 10 by Net
NET_TOP_N = (
    "<filter class='categorical' column='[Region]'>"
    "<groupfilter count='10' end='top' function='end' units='records'>"
    "<groupfilter direction='DESC' expression='SUM([Net])' function='order'>"
    "<groupfilter function='level-members' level='[Region]' /></groupfilter>"
    "</groupfilter></filter>"
)


def net_on_sheets(count: int) -> Edit:
    """Return an edit that adds ``count`` sheets S1, S2, ... with Net on their rows."""
    sheets = "".join(
        f"<worksheet name='S{i}'><table><view><datasources>"
        f"<datasource caption='Sales' name='{SALES}' /></datasources>"
        f"<datasource-dependencies datasource='{SALES}'>{NET}{NET_INSTANCE}"
        "</datasource-dependencies><aggregation value='true' /></view>"
        f"<style /><panes /><rows>{SUM_NET}</rows><cols /></table></worksheet>"
        for i in range(1, count + 1)
    )
    return edits(with_net, replace_once(WORKSHEETS_END, sheets + WORKSHEETS_END))


SHEET_2_OPEN = "    <worksheet name='Sheet 2'>"
SHEET_END = "    </worksheet>\n"


def without_sheet_2(text: str) -> str:
    """Return the workbook text without worksheet "Sheet 2"; its window stays."""
    head, sep, rest = text.partition(SHEET_2_OPEN)
    _, end, tail = rest.partition(SHEET_END)
    assert sep and end, "BASE_TWB holds no worksheet 'Sheet 2'"
    return head + tail


def region_set(groupfilter: str) -> str:
    """Return a set Region Set of Sales with the given groupfilter tree."""
    return (
        "<group caption='Region Set' name='[Region Set]' name-style='unqualified' "
        f"user:ui-builder='filter-group'>{groupfilter}</group>"
    )


MANUAL_SET = region_set(
    "<groupfilter function='member' level='[Region]' member='&quot;East&quot;' />"
)
CONDITION_SET = region_set(
    "<groupfilter expression='SUM([Amount]) &gt; 100' function='filter'>"
    "<groupfilter function='level-members' level='[Region]' /></groupfilter>"
)
IN_SET = calc("In Set", "[In Set]", "IF [Region Set] THEN 1 END")
REGION_SET_INSTANCE = (
    "<column-instance column='[Region Set]' derivation='InOut' "
    "name='[io:Region Set:nk]' pivot='key' type='nominal' />"
)

REGION_GROUP = (
    "<column caption='Region (group)' datatype='string' name='[Region (group)]' "
    "role='dimension' type='nominal'><calculation class='categorical-bin' "
    "column='[Region]' new-bin='true'><bin value='&quot;East&quot;'>"
    "<value>&quot;East&quot;</value></bin></calculation></column>"
)
AMOUNT_BIN = (
    "<column caption='Amount (bin)' datatype='integer' name='[Amount (bin)]' "
    "role='dimension' type='ordinal'><calculation class='bin' decimals='0' "
    "formula='[Amount]' peg='0' size='10' /></column>"
)

# An unused calculated field, kept in a folder and with a default sort
SPARE = calc("Spare", "[Spare]", "1")
SPARE_FOLDER = (
    "<folders-common><folder name='Extra'>"
    "<folder-item name='[Spare]' type='field' /></folder></folders-common>"
)
SPARE_DEFAULT_SORT = (
    "<default-sorts><computed-sort column='[Spare]' direction='DESC' /></default-sorts>"
)

# A parameter Region Pick whose list of values comes from Region
REGION_PICK = (
    "<column caption='Region Pick' datatype='string' name='[Parameter 2]' "
    "param-domain-type='list' role='measure' "
    f"source-field='[{SALES}].[Region]' type='nominal' "
    "value='&quot;East&quot;'><calculation class='tableau' "
    "formula='&quot;East&quot;' /><members>"
    "<member value='&quot;East&quot;' /></members></column>"
)

# A table calculation on Sheet 1 that addresses Order Date
DATE_TABLE_CALC = (
    "<column-instance column='[Amount]' derivation='Sum' "
    "name='[pcto:sum:Amount:qk]' pivot='key' type='quantitative'>"
    f"<table-calc ordering-field='{DATE_KEY}' ordering-type='Field' "
    "type='PctTotal' /></column-instance>"
)

PARAMETER_CONTROL = (
    "<zone h='10000' id='6' param='[Parameters].[Parameter 1]' type-v2='paramctrl' "
    "w='20000' x='80000' y='0' />"
)

SOURCE = "<source dashboard='Dash' type='sheet' worksheet='Sheet 1' />"


def highlight(caption: str, field_captions: str) -> str:
    """Return a highlight action that names fields by caption."""
    return (
        f"<action caption='{caption}' name='[Action1]'>"
        f"<activation auto-clear='true' type='on-hover' />{SOURCE}"
        "<command command='tsc:brush'>"
        f"<param name='field-captions' value='{field_captions}' />"
        "<param name='target' value='Dash' /></command></action>"
    )


def datasource_actions(xml: str) -> Edit:
    """Return an edit that adds <actions> to the Sales datasource."""
    return in_sales(f"<actions>{xml}</actions>")


# A datasource-level URL action on Net, found as ``other: action``
NET_SEARCH = (
    "<action caption='Search' expression='https://example.com/?q=&lt;[Net]&gt;' "
    "name='[Action2]' />"
)

# The parameter Threshold kept in the values of a story point
STORY_VALUES = """    <dashboard name='Story' type-v2='storyboard'>
      <story-points>
        <story-point captured-sheet='Sheet 1' id='1'>
          <currentDeltas>
            <worksheet name='Sheet 1'>
              <datasource-dependencies datasource='Parameters'>
                <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='10'>
                  <calculation class='tableau' formula='10' />
                  <range granularity='1' max='100' min='0' />
                </column>
              </datasource-dependencies>
            </worksheet>
            <datasource name='Parameters'>
              <column name='[Parameters].[Parameter 1]' value='10' />
            </datasource>
          </currentDeltas>
        </story-point>
      </story-points>
    </dashboard>
  </dashboards>"""
threshold_in_story = replace_once(DASHBOARDS_END, STORY_VALUES)

# A second datasource Targets with its own field captioned Net
TARGETS = (
    "    <datasource caption='Targets' inline='true' name='federated.targets' "
    "version='26.3'>\n"
    "      <column caption='Net' datatype='real' name='[Net]' role='measure' "
    "type='quantitative' />\n"
    "    </datasource>\n"
)
with_targets = replace_once(DATASOURCES_END, TARGETS + DATASOURCES_END)


NET_KEY = f"[{SALES}].[none:Net:nk]"
SUM_AMOUNT = f"[{SALES}].[sum:Amount:qk]"

# Net's copy and instance in the Sales dependencies of Sheet 1, and its instance in Sales
net_off_its_sheet = edits(
    with_net, in_sales(NET_INSTANCE), in_sheet_1_deps(NET + NET_INSTANCE)
)

WINDOW_2 = "<window class='worksheet' hidden='true' name='Sheet 2'>"
MARKS_CARD = "<card type='marks' />"
WINDOW_1_CARDS_END = "      </cards>"


def in_window_1(old: str, new: str) -> Edit:
    """Return an edit that replaces ``old`` once inside the window of "Sheet 1"."""

    def edit(text: str) -> str:
        head, sep, rest = text.partition(WINDOW_2)
        start = head.index("<windows>")
        return head[:start] + _replace_once(head[start:], old, new) + sep + rest

    return edit


def in_sheet_1_style(xml: str) -> Edit:
    """Return an edit that fills the table style of "Sheet 1" with style rules."""
    return in_sheet_1("<style />", f"<style>{xml}</style>")


def window_highlight(fields: str) -> Edit:
    """Return an edit that adds a highlight of ``fields`` to the window of "Sheet 1"."""
    return in_window_1(
        WINDOW_1_CARDS_END,
        f"{WINDOW_1_CARDS_END}<viewpoint><highlight><color-one-way>{fields}"
        "</color-one-way></highlight></viewpoint>",
    )


def colours(field: str) -> str:
    """Return the colour encoding of a style rule for ``field``."""
    return (
        f"<encoding attr='color' field='{field}' type='palette'><map to='#4e79a7'>"
        "<bucket>&quot;East&quot;</bucket></map></encoding>"
    )


def number_format(field: str) -> str:
    """Return a number format of a style rule for ``field``."""
    return f"<format attr='text-format' field='{field}' value='n#,##0' />"


REGION_DEFAULT_SORT = (
    "<computed-sort column='[Region]' direction='DESC' using='[Amount]' />"
)


def geo_and_money(name: str) -> str:
    """Return a hierarchy Geo and a folder Money of Sales that hold the field ``name``."""
    return (
        "<drill-paths><drill-path name='Geo'><field>[Region]</field>"
        f"<field>{name}</field></drill-path></drill-paths>"
        "<folders-common><folder name='Money'>"
        f"<folder-item name='{name}' type='field' /></folder></folders-common>"
    )


# A field Name and a set over Region that shares its stored name [Name]
NAME_FIELD = (
    "<column caption='Name' datatype='string' name='[Name]' role='dimension' "
    "type='nominal' />"
)
NAME_SET = (
    "<group caption='Name Set' name='[Name]' name-style='unqualified' "
    "user:ui-builder='filter-group'><groupfilter function='member' level='[Region]' "
    "member='&quot;East&quot;' /></group>"
)
NAME_FIELD_INSTANCE = (
    "<column-instance column='[Name]' derivation='None' name='[none:Name:nk]' "
    "pivot='key' type='nominal' />"
)
NAME_SET_INSTANCE = (
    "<column-instance column='[Name]' derivation='InOut' name='[io:Name:nk]' "
    "pivot='key' type='nominal' />"
)
NAME_FOLDER = (
    "<folders-common><folder name='People'>"
    "<folder-item name='[Name]' type='field' /></folder></folders-common>"
)
NAME_DEFAULT_SORT = (
    "<default-sorts><computed-sort column='[Name]' direction='DESC' using='[Amount]' />"
    "</default-sorts>"
)

# The parameter Threshold left as a copy in the dependencies of Sheet 1
THRESHOLD_COPY = (
    "<column caption='Threshold' datatype='integer' name='[Parameter 1]' "
    "param-domain-type='range' role='measure' type='quantitative' value='10'>"
    "<calculation class='tableau' formula='10' />"
    "<range granularity='1' max='100' min='0' /></column>"
)


# BASE_TWB without its only parameter, Threshold; the Parameters datasource stays
THRESHOLD_COLUMN = """      <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='10'>
        <calculation class='tableau' formula='10' />
        <range granularity='1' max='100' min='0' />
      </column>
"""
without_threshold = replace_once(THRESHOLD_COLUMN, "")


def sheet_1_parameter_deps(xml: str) -> Edit:
    """Return an edit that adds Parameters dependencies holding ``xml`` to "Sheet 1"."""
    return in_sheet_1(
        DEPS_END,
        f"{DEPS_END}<datasource-dependencies datasource='{PARAMETERS}'>{xml}"
        "</datasource-dependencies>",
    )


def book(*steps: Edit) -> etree._Element:
    """Return the root of BASE_TWB changed by ``steps``."""
    return etree.fromstring(edits(*steps)(BASE_TWB).encode("utf-8"))


def datasource(root: etree._Element, name: str = SALES) -> etree._Element:
    """Return the top-level datasource with this internal name."""
    found = root.find(f"./datasources/datasource[@name='{name}']")
    assert found is not None, name
    return found


def field(root: etree._Element, name: str, ds_name: str = SALES) -> etree._Element:
    """Return the element of the field, parameter or set stored as ``name``."""
    ds = datasource(root, ds_name)
    return next(f.elem for f in _all_fields(ds) if f.name == name)
