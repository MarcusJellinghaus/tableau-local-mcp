"""tableau_set_legend: the legend card needs an encoding and is added only once."""

from collections.abc import Callable
from pathlib import Path

from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.encodings import SetLegendInput, tableau_set_legend
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]


def _legend_cards(path: Path, legend_type: str) -> list[etree._Element]:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    return [
        card
        for win in root.findall("./windows/window")
        if win.get("name") == "Sheet 1"
        for card in win.iter("card")
        if card.get("type") == legend_type
    ]


def test_legend_without_encoding_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        tableau_set_legend,
        SetLegendInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        legend_type="size",
    )
    assert reply.startswith("Error"), reply
    assert "no size encoding" in reply


def test_showing_twice_adds_one_card(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    for _ in range(2):
        reply = run_tool(
            tableau_set_legend,
            SetLegendInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            legend_type="color",
        )
        assert not reply.startswith("Error"), reply
    assert len(_legend_cards(path, "color")) == 1
