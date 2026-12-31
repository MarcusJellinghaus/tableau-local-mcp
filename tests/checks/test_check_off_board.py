"""The checker reports a legend or filter card whose sheet isn't on the dashboard.

Tableau never shows such a zone and reports no error. Any worksheet zone among the
dashboard's own zones counts, hidden ones too; device layouts are not checked.
"""

from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.run import check_root

_SHEET_ZONE = "<zone h='94000' id='5' name='Sheet 1' w='100000' x='0' y='6000' />"
_PHONE = "<devicelayout name='Phone'>\n          <size sizing-mode='vscroll' />"


def _control(zone_id: int, sheet: str, kind: str, param: str) -> str:
    return (
        f"<zone h='10000' id='{zone_id}' name='{sheet}' pane-specification-id='0' "
        f"param='{param}' type-v2='{kind}' w='20000' x='80000' y='0' />"
    )


_SHEET_2_COLOR = _control(
    6, "Sheet 2", "color", "[federated.sales].[none:Order Date:ok]"
)
_SHEET_2_FILTER = _control(
    7, "Sheet 2", "filter", "[federated.sales].[none:Order Date:ok]"
)


def _replace_once(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


def _root(text: str) -> etree._Element:
    return etree.fromstring(text.encode("utf-8"))


def _on_dash(*zones: str) -> etree._Element:
    return _root(_replace_once(BASE_TWB, _SHEET_ZONE, _SHEET_ZONE + "".join(zones)))


def _zone_findings(root: etree._Element) -> list[Finding]:
    return [f for f in check_root(root) if f.kind == "zone"]


def test_legend_and_filter_card_of_an_off_board_sheet_are_problems() -> None:
    found = _zone_findings(_on_dash(_SHEET_2_COLOR, _SHEET_2_FILTER))
    assert [(f.severity, f.owner) for f in found] == [
        ("problem", "dashboard 'Dash'"),
        ("problem", "dashboard 'Dash'"),
    ]
    assert found[0].message.startswith("item 6 (color): "), found[0].message
    assert found[1].message.startswith("item 7 (filter): "), found[1].message
    for finding in found:
        assert "'Sheet 2' isn't on the dashboard" in finding.message
        assert "place the sheet on the dashboard or remove the item" in finding.message


def test_legend_of_a_sheet_on_the_dashboard_gives_no_finding() -> None:
    legend = _control(6, "Sheet 1", "color", "[federated.sales].[none:Region:nk]")
    assert _zone_findings(_on_dash(legend)) == []


def test_a_hidden_zone_of_the_sheet_counts() -> None:
    hidden = "<zone h='10000' hidden='true' id='8' name='Sheet 2' w='100000' x='0' y='90000' />"
    assert _zone_findings(_on_dash(_SHEET_2_COLOR, hidden)) == []


def test_off_board_legend_in_a_device_layout_gives_no_finding() -> None:
    phone_zones = (
        "<zones><zone h='100000' id='2' type-v2='layout-basic' w='100000' x='0' y='0'>"
        f"{_SHEET_2_COLOR}</zone></zones>"
    )
    text = _replace_once(BASE_TWB, _PHONE, _PHONE + phone_zones)
    assert _zone_findings(_root(text)) == []
