"""Errors that would leave the LLM without a next step name one."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from conftest import MINIMAL_TWB
from group_samples import change_group, grouped
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel
from sheet_name_clash import PLAIN_TWB

from tableau_local_mcp.tools.actions import AddActionInput, add_action
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    ModifyDashboardInput,
    create_dashboard,
    modify_dashboard,
)
from tableau_local_mcp.tools.parameters import AddParameterInput, add_parameter
from tableau_local_mcp.tools.workbook import (
    SetDatasourceCaptionInput,
    modify_data_source,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    create_worksheet,
)
from tableau_local_mcp.tools.worksheets_manage import (
    ModifyWorksheetInput,
    modify_worksheet,
)

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]


def _refused(message: str) -> pytest.RaisesExc[ToolFailure]:
    """Expect a ToolFailure whose whole message is ``message``."""
    return pytest.raises(ToolFailure, match=f"^{re.escape(message)}$")


_RENAME_HINT = (
    "Choose another name; don't rename the existing one unless the user asks."
)


@pytest.mark.parametrize(
    ("tool", "model", "fields", "taken"),
    [
        pytest.param(
            create_worksheet,
            CreateWorksheetInput,
            {"worksheet_name": "sheet 2", "rows": ["Amount"], "columns": ["Region"]},
            "A worksheet named 'Sheet 2'",
            id="create-worksheet",
        ),
        pytest.param(
            modify_worksheet,
            ModifyWorksheetInput,
            {"worksheet_name": "Sheet 2", "new_name": "sheet 1"},
            "A worksheet named 'Sheet 1'",
            id="rename-worksheet",
        ),
        pytest.param(
            create_dashboard,
            CreateDashboardInput,
            {"dashboard_name": "dash", "worksheets": [{"worksheet_name": "Sheet 2"}]},
            "A dashboard named 'Dash'",
            id="create-dashboard",
        ),
        pytest.param(
            modify_dashboard,
            ModifyDashboardInput,
            {"dashboard_name": "Board", "new_name": "story 1"},
            "A story named 'Story 1'",
            id="rename-dashboard",
        ),
    ],
)
def test_taken_sheet_name(
    write_twb: WriteTwb,
    run_tool: RunTool,
    tool: Callable[..., Any],
    model: type[BaseModel],
    fields: dict[str, Any],
    taken: str,
) -> None:
    path = write_twb(PLAIN_TWB)

    with _refused(f"{taken} already exists. {_RENAME_HINT}"):
        run_tool(tool, model, file_path=str(path), **fields)


def _second_parameter(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(MINIMAL_TWB)
    for _ in range(2):
        run_tool(
            add_parameter,
            AddParameterInput,
            file_path=str(path),
            parameter_name="Limit",
            current_value="1",
            allowable_values="all",
        )


def _second_action(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(PLAIN_TWB)
    for _ in range(2):
        run_tool(
            add_action,
            AddActionInput,
            file_path=str(path),
            dashboard_name="Dash",
            action_name="Open",
            action_type="url",
            url="https://example.com",
            source_worksheets=["Sheet 2"],
        )


def _taken_datasource_name(write_twb: WriteTwb, run_tool: RunTool) -> None:
    costs = "<datasource caption='Costs' name='federated.costs' /></datasources>"
    path = write_twb(MINIMAL_TWB.replace("</datasources>", costs))
    run_tool(
        modify_data_source,
        SetDatasourceCaptionInput,
        file_path=str(path),
        data_source_name="Sales",
        new_name="costs",
    )


def _taken_group_label(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(grouped())
    change_group(run_tool, path, rename_groups={"Gadgets": "Toys"})


@pytest.mark.parametrize(
    ("call", "message"),
    [
        pytest.param(
            _second_parameter,
            "Parameter 'Limit' already exists. To change it, use modify_parameter.",
            id="parameter",
        ),
        pytest.param(
            _second_action,
            "An action named 'Open' already exists. Choose another name.",
            id="action",
        ),
        pytest.param(
            _taken_datasource_name,
            "Datasource 'Costs' already uses the name 'costs'. Choose another name.",
            id="datasource",
        ),
        pytest.param(
            _taken_group_label,
            "A group 'Toys' already exists in 'Devices'. "
            "To merge them, use move_members.",
            id="group-label",
        ),
    ],
)
def test_taken_name(
    write_twb: WriteTwb,
    run_tool: RunTool,
    call: Callable[[WriteTwb, RunTool], None],
    message: str,
) -> None:
    with _refused(message):
        call(write_twb, run_tool)
