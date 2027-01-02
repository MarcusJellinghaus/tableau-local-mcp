"""Workbook XML of the sheets, filters, sets and parameters the LLM test setups add.

Written by hand, not by the server under test. All of it refers to the sample
`basic/demo.twbx`.
"""

DS = "federated.07fu49913oy1311csguh715cu05l"

REGION = f"[{DS}].[none:Region:nk]"
PRODUCT = f"[{DS}].[none:Product:nk]"
AMOUNT = f"[{DS}].[sum:Amount:qk]"

_USED_AMOUNT = """
<column datatype='real' name='[Amount]' role='measure' type='quantitative' />
<column-instance column='[Amount]' derivation='Sum' name='[sum:Amount:qk]' pivot='key' type='quantitative' />"""


def _used(field: str) -> str:
    """Write what a sheet holds for a text dimension it uses."""
    return f"""
<column datatype='string' name='[{field}]' role='dimension' type='nominal' />
<column-instance column='[{field}]' derivation='None' name='[none:{field}:nk]' pivot='key' type='nominal' />"""


def bar_sheet(
    name: str, digit: int, *, coloured: bool = False, lines: str = ""
) -> list[tuple[str, str]]:
    """Return the replacements that add a bar chart of sales per region.

    coloured puts Product on colour, with its legend; lines are reference lines.
    """
    used = _USED_AMOUNT + _used("Region")
    encodings = "<encodings />"
    legend = ""
    if coloured:
        used += _used("Product")
        encodings = f"<encodings><color column='{PRODUCT}' /></encodings>"
        legend = f"""
    <edge name='right'><strip size='160'>
      <card pane-specification-id='0' param='{PRODUCT}' type='color' />
    </strip></edge>"""
    sheet = f"""
<worksheet name='{name}'>
  <table>
    <view>
      <datasources><datasource caption='demo' name='{DS}' /></datasources>
      <datasource-dependencies datasource='{DS}'>{used}
      </datasource-dependencies>
      <aggregation value='true' />
    </view>
    <style />
    <panes>
      <pane selection-relaxation-option='selection-relaxation-allow'>
        <view><breakdown value='auto' /></view>
        <mark class='Bar' />
        {encodings}{lines}
      </pane>
    </panes>
    <rows>{AMOUNT}</rows>
    <cols>{REGION}</cols>
  </table>
  <simple-id uuid='{{{digit}3333333-3333-4333-8333-333333333333}}' />
</worksheet>"""
    window = f"""
<window class='worksheet' name='{name}'>
  <cards>
    <edge name='left'><strip size='160'>
      <card type='pages' /><card type='filters' /><card type='marks' />
    </strip></edge>
    <edge name='top'>
      <strip size='2147483647'><card type='columns' /></strip>
      <strip size='2147483647'><card type='rows' /></strip>
      <strip size='31'><card type='title' /></strip>
    </edge>{legend}
  </cards>
  <simple-id uuid='{{{digit}4444444-4444-4444-8444-444444444444}}' />
</window>"""
    return [
        ("</worksheets>", f"{sheet}</worksheets>"),
        ("</windows>", f"{window}</windows>"),
    ]


def _line(number: int, z_order: int, rest: str) -> str:
    return (
        f"<reference-line axis-column='{AMOUNT}' enable-instant-analytics='true' "
        f"id='refline{number}' scope='per-table' value-column='{AMOUNT}' "
        f"z-order='{z_order}' {rest} />"
    )


AVERAGE_LINE = _line(0, 1, "formula='average' label='Average' label-type='custom'")
TARGET_LINE = _line(1, 2, "formula='constant' label-type='value' value='10000'")


def filters_on_sheet(**members: list[str]) -> tuple[str, str]:
    """Return the replacement that filters Sheet 1: field name to the values it keeps."""
    end = "</datasource-dependencies>"
    # Sheet 1 already shows Product.
    used = "".join(_used(field) for field in members if field != "Product")
    filters = "".join(
        f"<filter class='categorical' column='[{DS}].[none:{field}:nk]'>"
        f"{_keep(f'[none:{field}:nk]', values)}</filter>"
        for field, values in members.items()
    )
    return end, used + end + filters


def datasource_filter(field: str, values: list[str]) -> tuple[str, str]:
    """Return the replacement that filters the whole datasource."""
    new = f"<filter class='categorical' column='[{field}]'>{_keep(f'[{field}]', values)}</filter>"
    return "<object-graph>", f"{new}<object-graph>"


def _keep(level: str, values: list[str]) -> str:
    members = "".join(
        f"<groupfilter function='member' level='{level}' member='&quot;{value}&quot;' />"
        for value in values
    )
    return (
        "<groupfilter function='union' user:ui-domain='database' "
        f"user:ui-enumeration='inclusive' user:ui-marker='enumerate'>{members}</groupfilter>"
    )


def region_set(name: str, values: list[str]) -> str:
    """Write a set with fixed members of Region."""
    members = "".join(
        f"<groupfilter function='member' level='[Region]' member='&quot;{value}&quot;' />"
        for value in values
    )
    return (
        f"\n<group caption='{name}' name='[{name}]' name-style='unqualified' "
        "user:ui-builder='filter-group'>"
        f"<groupfilter function='union' user:ui-marker='filter-group'>{members}"
        "</groupfilter></group>"
    )


TOP_PRODUCTS = (
    "\n<group caption='Top 3 Products' name='[Top 3 Products]' name-style='unqualified' "
    "user:ui-builder='filter-group'>"
    "<groupfilter count='3' end='top' function='end' units='records'>"
    "<groupfilter direction='DESC' expression='SUM([Amount])' function='order'>"
    "<groupfilter function='level-members' level='[Product]' />"
    "</groupfilter></groupfilter></group>"
)

PRODUCT_GROUP = (
    "\n<column caption='Product Group' datatype='string' name='[Product (group)]' "
    "role='dimension' type='nominal'>"
    "<calculation class='categorical-bin' column='[Product]' new-bin='true'>"
    "<bin default-name='false' value='&quot;Devices&quot;'><value>&quot;Gadget&quot;</value>"
    "<value>&quot;Gizmo&quot;</value><value>&quot;Widget&quot;</value></bin>"
    "</calculation></column>"
)

# Only the datasource itself is inline, not what a sheet says about it.
_DATASOURCE = "<datasource caption='demo' inline"


def _parameter(column: str) -> tuple[str, str]:
    """Return the replacement that adds the Parameters datasource with one column."""
    return (
        _DATASOURCE,
        f"""<datasource hasconnection='false' inline='true' name='Parameters'>
{column}
</datasource>
{_DATASOURCE}""",
    )


THRESHOLD = _parameter(
    """  <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='500'>
    <calculation class='tableau' formula='500' />
    <range granularity='100' max='2000' min='0' />
  </column>"""
)
TEXT_PARAMETER = _parameter(
    """  <column caption='p Region' datatype='string' name='[Parameter 1]' param-domain-type='any' role='dimension' type='nominal' value='&quot;West&quot;'>
    <calculation class='tableau' formula='&quot;West&quot;' />
  </column>"""
)
