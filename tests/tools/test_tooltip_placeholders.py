"""modify_tooltip: a dimension's placeholder uses the field's reference on Tooltip.

Tableau draws nothing for ``<[ds].[none:X:nk]>`` when X is on Tooltip only aggregated;
the placeholder takes the field's ``attr:`` there, else its only ``usr:`` / ``min:`` /
``max:``. It stays ``none:`` when that reference is on another shelf, or when the field
has no aggregated reference on Tooltip.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.mark_properties import (
    AddMarkPropertyInput,
    add_mark_property,
)
from tableau_local_mcp.tools.tooltips import ModifyTooltipInput, modify_tooltip
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]

_NONE_REGION = "[federated.sales].[none:Region:nk]"
_ATTR_REGION = "[federated.sales].[attr:Region:nk]"
_MIN_REGION = "[federated.sales].[min:Region:nk]"
_MAX_REGION = "[federated.sales].[max:Region:nk]"

# The empty encodings of Sheet 2's one pane in BASE_TWB
_SHEET_2_ENCODINGS = "            <encodings />\n"


def _with_tooltips(*columns: str) -> str:
    """Return BASE_TWB whose Sheet 2 has these fields on Tooltip."""
    assert BASE_TWB.count(_SHEET_2_ENCODINGS) == 1
    encs = "".join(f"<tooltip column='{c}' />" for c in columns)
    return BASE_TWB.replace(_SHEET_2_ENCODINGS, f"<encodings>{encs}</encodings>\n")


def _add_tooltip(run_tool: RunTool, path: Path, field_name: str, sheet: str) -> None:
    run_tool(
        add_mark_property,
        AddMarkPropertyInput,
        file_path=str(path),
        worksheet_name=sheet,
        mark_property="tooltip",
        field_name=field_name,
    )


def _modify_tooltip(
    run_tool: RunTool, path: Path, text: str, sheet: str = "Sheet 2"
) -> list[str | None]:
    """Set a tooltip of one run; return the runs of the sheet."""
    run_tool(
        modify_tooltip,
        ModifyTooltipInput,
        file_path=str(path),
        worksheet_name=sheet,
        tooltip_lines=[{"segments": [{"text": text}]}],
    )
    root = state.context.workbooks[_check_path(str(path))].getroot()
    ws = next(w for w in root.iter("worksheet") if w.get("name") == sheet)
    return [r.text for r in ws.iter("run")]


@pytest.mark.parametrize("text", ["<Region>", "<none:Region:nk>", f"<{_NONE_REGION}>"])
def test_placeholder_uses_attr_on_tooltip(
    write_twb: Callable[[str], Path], run_tool: RunTool, text: str
) -> None:
    path = write_twb(BASE_TWB)
    _add_tooltip(run_tool, path, "Region", "Sheet 2")

    assert _modify_tooltip(run_tool, path, text) == [f"<{_ATTR_REGION}>"]


def test_field_on_rows_keeps_none(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_tooltip(run_tool, path, "Region", "Sheet 1")

    runs = _modify_tooltip(run_tool, path, "<Region>", sheet="Sheet 1")

    assert runs == [f"<{_NONE_REGION}>"]


def test_only_min_on_tooltip_is_used(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_with_tooltips(_MIN_REGION))

    assert _modify_tooltip(run_tool, path, "<Region>") == [f"<{_MIN_REGION}>"]


def test_min_and_max_without_attr_keep_none(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_with_tooltips(_MIN_REGION, _MAX_REGION))

    assert _modify_tooltip(run_tool, path, "<Region>") == [f"<{_NONE_REGION}>"]


def test_attr_wins_over_min(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_with_tooltips(_MIN_REGION, _ATTR_REGION))

    assert _modify_tooltip(run_tool, path, "<Region>") == [f"<{_ATTR_REGION}>"]


def test_nothing_on_tooltip_keeps_none(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    assert _modify_tooltip(run_tool, path, "<Region>") == [f"<{_NONE_REGION}>"]


def test_typed_suffix_finds_the_field_on_tooltip(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_tooltip(run_tool, path, "Order Date", "Sheet 1")

    runs = _modify_tooltip(run_tool, path, "<none:Order Date:qk>", sheet="Sheet 1")

    assert runs == ["<[federated.sales].[attr:Order Date:ok]>"]


@pytest.mark.parametrize(
    ("text", "run"),
    [
        ("<Amount>", "<[federated.sales].[sum:Amount:qk]>"),
        ("<yr:Order Date:ok>", "<[federated.sales].[yr:Order Date:ok]>"),
    ],
    ids=["measure", "date_part"],
)
def test_measure_and_date_part_stay(
    write_twb: Callable[[str], Path], run_tool: RunTool, text: str, run: str
) -> None:
    path = write_twb(BASE_TWB)
    _add_tooltip(run_tool, path, "Order Date", "Sheet 1")
    _add_tooltip(run_tool, path, "Amount", "Sheet 1")

    assert _modify_tooltip(run_tool, path, text, sheet="Sheet 1") == [run]


def test_typed_attr_stays(write_twb: Callable[[str], Path], run_tool: RunTool) -> None:
    path = write_twb(_with_tooltips(_MIN_REGION))

    assert _modify_tooltip(run_tool, path, "<attr:Region:nk>") == [f"<{_ATTR_REGION}>"]
