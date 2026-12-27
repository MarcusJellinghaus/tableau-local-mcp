"""tableau_list_tooltips: one summary line, the tooltip text with worksheet_name."""

import re
from collections.abc import Callable
from pathlib import Path

from tableau_local_mcp.tools.tooltips import ListTooltipsInput, tableau_list_tooltips

_CUSTOM = (
    "<customized-tooltip><formatted-text>"
    "<run bold='true'>Sales: </run><run>&lt;[federated.a].[sum:Amount:qk]&gt;</run>"
    "<run vizref='Sheet 3'>&lt;Sheet name=&quot;Sheet 3&quot;&gt;</run>"
    "</formatted-text></customized-tooltip>"
)
_ENCODING = (
    "<encodings><tooltip column='[federated.a].[sum:Amount:qk]'>"
    "<formatted-text><run>From the encoding</run></formatted-text>"
    "</tooltip></encodings>"
)
_EMPTY = "<customized-tooltip />"


def _sheet(name: str, pane: str = "", view: bool = True) -> str:
    if not view:
        return f"<worksheet name='{name}' />"
    return (
        f"<worksheet name='{name}'><table><view /><style />"
        f"<panes><pane><mark class='Automatic' />{pane}</pane></panes>"
        "<rows /><cols /></table></worksheet>"
    )


def _workbook(sheets: str, story: str = "") -> str:
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'>"
        f"<worksheets>{sheets}</worksheets>"
        f"<dashboards>{story}</dashboards></workbook>\n"
    )


_STORY = (
    "<dashboard name='Story 1' type='storyboard'><zones><zone id='1' type-v2='flipboard'>"
    "<flipboard><story-points><story-point captured-sheet='Sheet 1' id='1'>"
    f"{_sheet('Story Copy', _CUSTOM)}"
    "</story-point></story-points></flipboard></zone></zones></dashboard>"
)


def _tooltips(run_tool: Callable[..., str], path: Path, **names: str) -> str:
    return run_tool(
        tableau_list_tooltips, ListTooltipsInput, filepath=str(path), **names
    )


def test_all_default_is_one_line(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    twb = _workbook("".join(_sheet(f"Sheet {i}") for i in range(10)))

    reply = _tooltips(run_tool, write_twb(twb))

    assert reply == "10 worksheets, all with the default tooltip", reply


def test_custom_sheets_are_named_and_nothing_else(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    twb = _workbook(
        _sheet("Sheet 1", _CUSTOM) + _sheet("Sheet 2") + _sheet("Sheet 3", _EMPTY)
    )

    reply = _tooltips(run_tool, write_twb(twb))

    assert reply.splitlines() == [
        "3 worksheets, 1 with the default tooltip",
        "custom tooltip (2): Sheet 1, Sheet 3",
    ], reply


def test_sheet_without_a_view_is_not_counted_as_default(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    twb = _workbook(
        _sheet("Sheet 1", _CUSTOM)
        + _sheet("Sheet 2")
        + _sheet("Sheet 3")
        + _sheet("Sheet 4", view=False)
    )

    reply = _tooltips(run_tool, write_twb(twb))

    assert reply.splitlines() == [
        "4 worksheets, 2 with the default tooltip",
        "custom tooltip (1): Sheet 1",
        "no view (1): Sheet 4",
    ], reply


def test_tooltip_encoding_counts_as_custom_and_shows_its_text(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_workbook(_sheet("Sheet 1", _ENCODING) + _sheet("Sheet 2")))

    overview = _tooltips(run_tool, path)
    details = _tooltips(run_tool, path, worksheet_name="Sheet 1")

    assert overview.splitlines() == [
        "2 worksheets, 1 with the default tooltip",
        "custom tooltip (1): Sheet 1",
    ], overview
    assert details == "Sheet 1: custom tooltip\nFrom the encoding", details


def test_worksheet_name_shows_the_text_and_the_viz_in_tooltip(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_workbook(_sheet("Sheet 1", _CUSTOM) + _sheet("Sheet 3")))

    reply = _tooltips(run_tool, path, worksheet_name="sheet 1")

    assert reply == (
        "Sheet 1: custom tooltip\n"
        'Sales: <[federated.a].[sum:Amount:qk]><Sheet name="Sheet 3">\n'
        "Viz in Tooltip: Sheet 3"
    ), reply


def test_worksheet_name_of_other_kinds(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _workbook(
            _sheet("Sheet 2")
            + _sheet("Sheet 3", _EMPTY)
            + _sheet("Sheet 4", view=False)
        )
    )

    replies = [
        _tooltips(run_tool, path, worksheet_name=name)
        for name in ("Sheet 2", "Sheet 3", "Sheet 4")
    ]

    assert replies == [
        "Sheet 2: default tooltip",
        "Sheet 3: custom tooltip\n(empty)",
        "Sheet 4: no view",
    ], replies


def test_copies_nested_in_a_story_are_not_counted(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    twb = _workbook(_sheet("Sheet 1") + _sheet("Sheet 2"), story=_STORY)

    reply = _tooltips(run_tool, write_twb(twb))

    assert reply == "2 worksheets, all with the default tooltip", reply


def test_many_custom_sheets_stop_after_a_complete_name(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    names = [f"Custom Sheet With A Long Name {i:04d}" for i in range(1_000)]
    twb = _workbook("".join(_sheet(name, _EMPTY) for name in names))

    reply = _tooltips(run_tool, write_twb(twb))

    lines = reply.splitlines()
    assert lines[0] == "1000 worksheets, 0 with the default tooltip", lines[0]
    assert re.fullmatch(r"\d+ of 1000 shown, filter by worksheet_name", lines[-1]), (
        lines[-1]
    )
    shown = int(lines[-1].split()[0])
    listed = " ".join(lines[1:-1]).removeprefix("custom tooltip (1000): ")
    assert [name.strip() for name in listed.split(",")] == names[:shown]


def test_cut_details_give_no_hint(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    text = "x" * 15_000
    long_tip = (
        f"<customized-tooltip><formatted-text><run>{text}</run>"
        "</formatted-text></customized-tooltip>"
    )
    # Both names match worksheet_name, which compares ignoring case
    twb = _workbook(_sheet("Sheet 1", long_tip) + _sheet("SHEET 1", long_tip))

    reply = _tooltips(run_tool, write_twb(twb), worksheet_name="sheet 1")

    assert reply == f"Sheet 1: custom tooltip\n{text}\n\n1 of 2 shown", reply[-80:]
