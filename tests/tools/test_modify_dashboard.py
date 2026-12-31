"""tableau_modify_dashboard: name, title and size, left out, together and refused.

A call changes only what it names; a call that leaves the workbook as it was replies
``No change`` and stores nothing. The rename runs last, so title and size land on the
renamed dashboard.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboards import (
    ModifyDashboardInput,
    tableau_modify_dashboard,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]


@pytest.fixture
def path(write_twb: Callable[[str], Path]) -> Path:
    """BASE_TWB: dashboard Dash, fixed 1200×900, with a title zone."""
    return write_twb(BASE_TWB)


def _modify(path: Path, run_tool: RunTool, **fields: Any) -> str:
    fields.setdefault("dashboard_name", "Dash")
    return run_tool(
        tableau_modify_dashboard, ModifyDashboardInput, filepath=str(path), **fields
    )


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _dashboard(path: Path) -> etree._Element:
    db = _root(path).find("./dashboards/dashboard")
    assert db is not None
    return db


def _size(path: Path) -> dict[str, str]:
    size = _dashboard(path).find("size")
    assert size is not None
    return {str(k): str(v) for k, v in size.attrib.items()}


def _title_texts(path: Path) -> list[str]:
    runs = _dashboard(path).findall("layout-options/title/formatted-text/run")
    return [run.text or "" for run in runs]


def _set_range(path: Path, run_tool: RunTool) -> None:
    _modify(
        path,
        run_tool,
        min_width=800,
        min_height=600,
        max_width=1600,
        max_height=1200,
    )


def _refused(path: Path, run_tool: RunTool, message: str, **fields: Any) -> None:
    """Assert the call fails with ``message`` and changes nothing."""
    _modify(path, run_tool, title="Before")
    before = etree.tostring(_root(path))
    with pytest.raises(ToolFailure, match=message):
        _modify(path, run_tool, **fields)
    assert etree.tostring(_root(path)) == before


def test_rename_with_size_and_title_in_one_call(
    path: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    reply = _modify(path, run_tool, new_name="Board", title="Sales", width=800)

    assert reply == (
        "Modified dashboard 'Dash' → 'Board'. Size fixed 800×900. Also updated: window."
    )
    assert _dashboard(path).get("name") == "Board"
    assert _title_texts(path) == ["Sales"]
    assert _size(path)["maxwidth"] == "800"
    windows = _root(path).findall("windows/window[@class='dashboard']")
    assert [w.get("name") for w in windows] == ["Board"]
    assert schema_errors(path) == []


def test_rename_to_the_same_name_still_sets_the_title(
    path: Path, run_tool: RunTool
) -> None:
    reply = _modify(path, run_tool, new_name="Dash", title="Sales")

    assert reply == "Modified dashboard 'Dash'."
    assert _title_texts(path) == ["Sales"]


def test_equal_call_changes_nothing(path: Path, run_tool: RunTool) -> None:
    fields: dict[str, Any] = {"title": "Sales", "width": 800, "new_name": "Dash"}
    _modify(path, run_tool, **fields)
    before = _root(path)

    reply = _modify(path, run_tool, **fields)

    assert reply == "No change: dashboard 'Dash' already looks like this."
    assert _root(path) is before


def test_equal_range_call_changes_nothing(path: Path, run_tool: RunTool) -> None:
    _set_range(path, run_tool)

    reply = _modify(path, run_tool, max_width=1600, max_height=1200)

    assert reply == "No change: dashboard 'Dash' already looks like this."


def test_width_alone_means_fixed(path: Path, run_tool: RunTool) -> None:
    _modify(path, run_tool, size_type="automatic")

    reply = _modify(path, run_tool, width=800, height=600)

    assert reply == "Modified dashboard 'Dash'. Size fixed 800×600."
    assert _size(path)["sizing-mode"] == "fixed"


def test_bounds_alone_mean_range(
    path: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    reply = _modify(path, run_tool, min_width=800, min_height=600)

    assert reply == "Modified dashboard 'Dash'. Size range."
    # The fixed maximum is no range bound, so it is dropped
    assert _size(path) == {
        "sizing-mode": "range",
        "minwidth": "800",
        "minheight": "600",
    }
    assert schema_errors(path) == []


def test_range_keeps_the_bounds_left_out(path: Path, run_tool: RunTool) -> None:
    _set_range(path, run_tool)

    _modify(path, run_tool, min_width=900)

    assert _size(path) == {
        "sizing-mode": "range",
        "minwidth": "900",
        "minheight": "600",
        "maxwidth": "1600",
        "maxheight": "1200",
    }


@pytest.mark.parametrize(
    "fields,message",
    [
        (
            {"min_width": 800},
            "range needs min_width and min_height together; min_height is missing",
        ),
        (
            {"size_type": "range", "max_height": 800},
            "range needs max_width and max_height together; max_width is missing",
        ),
        ({"size_type": "range"}, "range needs at least one of min_width"),
        (
            {"min_width": 800, "min_height": 600, "max_width": 700, "max_height": 900},
            "minwidth must not exceed maxwidth",
        ),
        ({"size_type": "automatic", "width": 800}, "width and height are for a fixed"),
        ({"size_type": "range", "height": 800}, "width and height are for a fixed"),
        ({"size_type": "fixed", "min_width": 800}, "min_width is for a range size"),
        ({"size_type": "automatic", "max_width": 800}, "max_width is for a range"),
        ({"width": 800, "max_height": 800}, "max_height is for a range size"),
        ({"size_type": "huge"}, "size_type must be 'fixed', 'automatic' or 'range'"),
        ({"size_type": ""}, "size_type must be 'fixed', 'automatic' or 'range'"),
        ({"width": 0}, "width is 0"),
        ({"min_width": 0, "min_height": 600}, "min_width is 0"),
    ],
)
def test_refused_size(
    path: Path, run_tool: RunTool, fields: dict[str, Any], message: str
) -> None:
    _refused(path, run_tool, message, **fields)


def test_range_bound_above_the_kept_maximum_is_refused(
    path: Path, run_tool: RunTool
) -> None:
    _set_range(path, run_tool)

    _refused(path, run_tool, "minwidth must not exceed maxwidth", min_width=1700)


@pytest.mark.parametrize("title", ["", "   "])
def test_blank_title_deletes_the_own_title(
    path: Path, run_tool: RunTool, schema_errors: SchemaErrors, title: str
) -> None:
    _modify(path, run_tool, title="Sales")

    reply = _modify(path, run_tool, title=title)

    assert reply == "Modified dashboard 'Dash'."
    assert _dashboard(path).find("layout-options") is None
    assert schema_errors(path) == []


def test_name_is_found_ignoring_case(path: Path, run_tool: RunTool) -> None:
    reply = _modify(path, run_tool, dashboard_name="dASH", new_name="Board")

    assert reply.startswith("Modified dashboard 'Dash' → 'Board'."), reply


def test_wrong_name_lists_the_dashboards(path: Path, run_tool: RunTool) -> None:
    with pytest.raises(
        ToolFailure, match=r"^Dashboard 'Nope' not found\. Available: Dash$"
    ):
        _modify(path, run_tool, dashboard_name="Nope", title="T")


def test_name_of_a_worksheet_is_refused(path: Path, run_tool: RunTool) -> None:
    _refused(path, run_tool, "already exists", new_name="sheet 1", width=800)


@pytest.mark.parametrize("name", ["old_name", "new_width"])
def test_unknown_input_is_refused(name: str) -> None:
    with pytest.raises(ValidationError, match=name):
        ModifyDashboardInput.model_validate(
            {"filepath": "a.twb", "dashboard_name": "Dash", name: 1}
        )


def test_explicit_null_counts_as_left_out(path: Path, run_tool: RunTool) -> None:
    _modify(path, run_tool, title="Before")
    before = _size(path)

    reply = _modify(path, run_tool, title="Sales", size_type=None, width=None)

    assert reply == "Modified dashboard 'Dash'."
    assert _size(path) == before


@pytest.mark.parametrize("fields", [{}, {"title": None, "width": None}])
def test_call_without_a_change_is_refused(
    path: Path, run_tool: RunTool, fields: dict[str, Any]
) -> None:
    _refused(path, run_tool, "^No changes specified", **fields)
