"""tableau_modify_set on Top N sets: count, direction and ranking field in place."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from set_samples import (
    EAST_WEST,
    MIXED,
    TOP,
    RunTool,
    cached,
    cached_group,
    modify,
    set_group,
    top_set,
    with_sales,
)

from tableau_local_mcp.workbook_io import _parse_workbook


def _attributes(elem: etree._Element) -> dict[str, str]:
    return {str(k): str(v) for k, v in elem.attrib.items()}


def _top_attributes(path: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Return the attributes of the end and the order groupfilter of 'Top'."""
    end = cached_group(path, "Top")[0]
    return _attributes(end), _attributes(end[0])


_END = {"count": "5", "end": "top", "function": "end", "units": "records"}
_ORDER = {"direction": "DESC", "expression": "SUM([Amount])", "function": "order"}


@pytest.mark.parametrize(
    ("args", "end", "order", "line"),
    [
        ({"new_top_n": 10}, {**_END, "count": "10"}, _ORDER, "- Count: 5 → 10"),
        (
            {"new_top_direction": "bottom"},
            {**_END, "end": "bottom"},
            _ORDER,
            "- Direction: top → bottom",
        ),
        (
            {"new_top_by_field": "profit ratio"},
            _END,
            {**_ORDER, "expression": "[Calculation_1]"},
            "- Ranked by: SUM([Amount]) → [Calculation_1]",
        ),
    ],
    ids=["count", "direction", "calculated_field"],
)
def test_change_top_n(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    args: dict[str, Any],
    end: dict[str, str],
    order: dict[str, str],
    line: str,
) -> None:
    path = write_twb(with_sales(TOP))

    reply = modify(run_tool, path, set_name="Top", **args)

    assert reply == (
        f"Changed set 'Top' in 'Sales':\n{line}\n\n"
        "**Important:** Call `tableau_save_workbook` to persist."
    )
    assert _top_attributes(path) == (end, order)
    levels = cached_group(path, "Top")[0][0][0]
    assert _attributes(levels) == {"function": "level-members", "level": "[Region]"}


def test_measure_ranks_by_its_sum(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(with_sales(top_set(order="[Calculation_1]")))

    reply = modify(run_tool, path, set_name="Top", new_top_by_field="Amount")

    assert "- Ranked by: [Calculation_1] → SUM([Amount])" in reply, reply
    assert _top_attributes(path) == (_END, _ORDER)


def test_all_top_n_values_in_one_call(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(with_sales(TOP))

    reply = modify(
        run_tool,
        path,
        set_name="Top",
        new_top_n=10,
        new_top_direction="bottom",
        new_top_by_field="Profit Ratio",
    )

    assert reply.startswith(
        "Changed set 'Top' in 'Sales':\n- Count: 5 → 10\n- Direction: top → bottom\n"
        "- Ranked by: SUM([Amount]) → [Calculation_1]\n"
    ), reply


def test_bottom_set_stays_bottom(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(with_sales(top_set(end="bottom")))

    reply = modify(run_tool, path, set_name="Top", new_top_n=3)

    assert "- Count: 5 → 3" in reply, reply
    assert "Direction" not in reply
    assert _top_attributes(path) == ({**_END, "count": "3", "end": "bottom"}, _ORDER)


def test_top_n_equal_values_are_not_stored(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(with_sales(TOP))
    tree = _parse_workbook(str(path))
    before = etree.tostring(tree)

    reply = modify(
        run_tool,
        path,
        set_name="Top",
        new_top_n=5,
        new_top_direction="top",
        new_top_by_field="Amount",
    )

    assert reply == "Set 'Top' in 'Sales': nothing changed."
    assert cached(path) is tree
    assert etree.tostring(tree) == before


@pytest.mark.parametrize(
    ("groups", "args", "error"),
    [
        (
            (TOP,),
            {"set_name": "Top", "new_top_n": 3, "new_top_by_field": "Nope"},
            "Error: Field 'Nope' not found in datasource 'Sales'.",
        ),
        (
            (TOP,),
            {"set_name": "Top", "new_top_direction": "up"},
            "Error: new_top_direction must be 'top' or 'bottom', not 'up'.",
        ),
        (
            (EAST_WEST,),
            {"new_top_n": 3, "new_top_by_field": "Amount"},
            "Error: Set 'S' is a manual set. new_top_n and new_top_by_field only "
            "apply to Top N sets.",
        ),
        (
            (set_group("S", MIXED),),
            {"new_members": ["East"], "new_top_direction": "bottom"},
            "Error: Set 'S' is a manual set. new_top_direction only apply",
        ),
        (
            (TOP,),
            {"set_name": "Top", "add_members": ["A"], "new_top_n": 3},
            "Error: Set 'Top' is a Top N set. add_members only apply to manual sets.",
        ),
        (
            (top_set(order=""),),
            {"set_name": "Top", "new_top_n": 3},
            "Error: Set 'Top' is neither",
        ),
        (
            (top_set(units="percent"),),
            {"set_name": "Top", "new_top_n": 3},
            "Error: Set 'Top' is neither",
        ),
    ],
    ids=[
        "unknown_ranking_field",
        "wrong_direction",
        "manual_set_names_top_n_inputs",
        "mixed_set_with_top_n_input",
        "top_n_set_names_only_member_inputs",
        "top_n_without_order",
        "top_n_by_percent",
    ],
)
def test_top_n_error_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    groups: tuple[str, ...],
    args: dict[str, Any],
    error: str,
) -> None:
    path = write_twb(with_sales(*groups))
    tree = _parse_workbook(str(path))
    before = etree.tostring(tree)

    with pytest.raises(ToolFailure) as info:
        modify(run_tool, path, **args)
    reply = f"Error: {info.value}"

    assert reply.startswith(error), reply
    assert "new_top_n" not in reply or "manual set" in reply, reply
    assert cached(path) is tree
    assert etree.tostring(tree) == before
