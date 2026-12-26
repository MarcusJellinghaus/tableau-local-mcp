"""Tests for the indirect uses of a field: through formulas, bins, groups and sets."""

import html

from lxml import etree

from tableau_local_mcp.field_reading import _all_fields
from tableau_local_mcp.field_uses import _find_uses


def _formula(name: str, formula: str) -> str:
    return (
        f"<column caption='{name}' datatype='real' name='[{name}]' role='measure' "
        "type='quantitative'><calculation class='tableau' "
        f"formula='{html.escape(formula)}' /></column>"
    )


def _sheet(name: str, rows: str) -> str:
    return (
        f"<worksheet name='{name}'><table><view><datasources>"
        "<datasource name='federated.x' /></datasources></view>"
        f"<rows>{rows}</rows></table></worksheet>"
    )


def _book(ds: str, sheets: str, params: str = "") -> etree._Element:
    xml = f"""
<workbook xmlns:user='http://www.tableausoftware.com/xml/user'>
  <datasources>
    <datasource name='Parameters'>{params}</datasource>
    <datasource caption='Sales' name='federated.x'>
      <column datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column datatype='string' name='[Category]' role='dimension' type='nominal' />
      {ds}
    </datasource>
  </datasources>
  <worksheets>{sheets}</worksheets>
</workbook>
"""
    return etree.fromstring(xml.encode("utf-8"))


def _uses(
    root: etree._Element, name: str = "[Amount]"
) -> list[tuple[str, str, str, bool, str]]:
    ds = root.find("./datasources/datasource[@name='federated.x']")
    assert ds is not None
    elem = next(f.elem for f in _all_fields(ds) if f.name == name)
    return [
        (u.kind, u.name, u.place, u.direct, u.via) for u in _find_uses(root, ds, elem)
    ]


def _indirect(root: etree._Element, name: str = "[Amount]") -> list[tuple[str, str]]:
    return [
        (f"{kind} {sheet}", via)
        for kind, sheet, _, direct, via in _uses(root, name)
        if not direct
    ]


def test_two_levels() -> None:
    root = _book(
        _formula("Net", "[Amount] * 0.8") + _formula("Net2", "[Net] - 1"),
        _sheet("N1", "[federated.x].[sum:Net:qk]")
        + _sheet("N2", "[federated.x].[sum:Net2:qk]"),
    )
    assert _uses(root) == [
        ("formula", "Net", "formula", True, ""),
        ("sheet", "N1", "rows", False, "Net"),
        ("sheet", "N2", "rows", False, "Net2"),
    ]


def test_cycle_ends() -> None:
    root = _book(
        _formula("A", "[Amount] + [B]") + _formula("B", "[A] * 2"),
        _sheet("S", "[federated.x].[sum:B:qk]"),
    )
    assert _indirect(root) == [("sheet S", "B")]


def test_set_and_field_with_same_name() -> None:
    root = _book(
        "<column datatype='string' name='[Region]' role='dimension' type='nominal' />"
        "<group caption='Region' name='[Region]' name-style='unqualified' "
        "user:ui-builder='filter-group'>"
        "<groupfilter expression='SUM([Amount]) &gt; 100' function='filter'>"
        "<groupfilter function='level-members' level='[Region]' /></groupfilter>"
        "</group>",
        _sheet("S", "[federated.x].[io:Region:nk]")
        + _sheet("F", "[federated.x].[none:Region:nk]"),
    )
    assert _indirect(root) == [("sheet S", "Region")]


def test_combined_field_group() -> None:
    root = _book(
        "<group caption='Combined' name='[Combined]' name-style='unqualified'>"
        "<groupfilter function='crossjoin'>"
        "<groupfilter function='level-members' level='[Category]' />"
        "</groupfilter></group>" + _formula("C2", "[federated.x].[none:Combined:nk]"),
        _sheet("K", "[federated.x].[sum:C2:qk]"),
    )
    assert ("sheet K", "C2") in _indirect(root, "[Category]")


def test_direct_and_indirect_use_kept() -> None:
    root = _book(
        _formula("Net", "[Amount] * 0.8"),
        _sheet("S", "([federated.x].[sum:Amount:qk] / [federated.x].[sum:Net:qk])")
        + _sheet("T", "[federated.x].[sum:Net:qk]"),
    )
    assert _uses(root) == [
        ("formula", "Net", "formula", True, ""),
        ("sheet", "S", "rows", True, ""),
        ("sheet", "S", "rows", False, "Net"),
        ("sheet", "T", "rows", False, "Net"),
    ]


def test_parameter_bound_to_field_is_not_followed() -> None:
    root = _book(
        _formula("Net", "[Amount] * 0.8"),
        _sheet("P", "[Parameters].[Parameter 1]")
        + _sheet("Q", "[Parameters].[Parameter 2]")
        + _sheet("N", "[federated.x].[sum:Net:qk]"),
        params=(
            "<column caption='Pick' datatype='string' name='[Parameter 1]' "
            "param-domain-type='list' role='measure' "
            "source-field='[federated.x].[Category]' type='nominal' "
            "value='&quot;A&quot;' />"
            "<column caption='Pick Net' datatype='real' name='[Parameter 2]' "
            "param-domain-type='list' role='measure' "
            "source-field='[federated.x].[Net]' type='quantitative' value='1.0' />"
        ),
    )
    assert _uses(root, "[Category]") == [
        ("parameter", "Pick", "parameter values", True, ""),
    ]
    assert _indirect(root) == [("sheet N", "Net")]
