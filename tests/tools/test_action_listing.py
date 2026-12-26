"""Listing actions: both listing tools show the sheets, activation, URL and mappings."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.action_describe import _link_mappings
from tableau_local_mcp.action_xml import _mapping_expression
from tableau_local_mcp.tools.actions import (
    AddActionInput,
    ListActionsInput,
    RemoveActionInput,
    tableau_add_action,
    tableau_list_actions,
    tableau_remove_action,
)
from tableau_local_mcp.tools.analysis_visuals import (
    AnalyzeVisualsInput,
    tableau_analyze_visuals,
)
from tableau_local_mcp.tools.field_dependencies import (
    FieldDependenciesInput,
    tableau_get_field_dependencies,
)
from tableau_local_mcp.tools.parameters import (
    AddParameterInput,
    tableau_add_parameter,
)
from tableau_local_mcp.tools.sets import AddSetInput, tableau_add_set
from tableau_local_mcp.workbook_io import _check_path
from tableau_local_mcp.xml_order import (
    _ACTIONS_ORDER,
    _WORKBOOK_ORDER,
    _insert_in_ds_order,
    _insert_in_order,
)


@dataclass(frozen=True)
class Tool:
    """One listing tool and the line formats its reply uses."""

    run: Callable[[Path], str]
    sources: str
    targets: str
    menu: str
    filter_type: str
    url_type: str
    url: str
    mappings: str
    go_type: str
    parameter_type: str
    set_type: str
    detail: str
    total: str


def _list(path: Path) -> str:
    params = ListActionsInput.model_validate({"filepath": str(path)})
    reply: str = asyncio.run(tableau_list_actions(params))
    return reply


def _analyze(path: Path) -> str:
    params = AnalyzeVisualsInput.model_validate({"filepath": str(path)})
    reply: str = asyncio.run(tableau_analyze_visuals(params))
    return reply


LIST = Tool(
    run=_list,
    sources="**Source:** {}",
    targets="**Target:** {}",
    menu="**Activation:** On Menu",
    filter_type="**Type:** Filter",
    url_type="**Type:** URL",
    url="**URL:** `{}`",
    mappings="**Field Mappings:**\n  - `{}` → `{}`",
    go_type="**Type:** Go to Sheet",
    parameter_type="**Type:** Change Parameter",
    set_type="**Type:** Change Set Values",
    detail="**{}:** `{}`",
    total="**Total actions:** {}",
)
ANALYZE = Tool(
    run=_analyze,
    sources="  - Sources: {}",
    targets="  - Targets: {}",
    menu="  - Activation: menu",
    filter_type="(type: filter)",
    url_type="(type: url)",
    url="  - URL: `{}`",
    mappings="  - Field mappings: `{}` → `{}`",
    go_type="(type: go-to-sheet)",
    parameter_type="(type: parameter)",
    set_type="(type: set)",
    detail="  - {}: `{}`",
    total="## Actions ({})",
)
TOOLS = pytest.mark.parametrize("tool", [LIST, ANALYZE], ids=["list", "analyze"])


def _has_line(reply: str, line: str) -> bool:
    """Tell whether ``line`` is a whole line of ``reply``, not just its start."""
    return f"\n{line}\n" in f"\n{reply}\n"


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _add(path: Path, **kwargs: Any) -> None:
    fields: dict[str, Any] = {
        "filepath": str(path),
        "dashboard_name": "Dash",
        "action_name": "A",
        "action_type": "filter",
        "source_worksheets": ["Sheet 1"],
        "target_worksheets": ["Sheet 2"],
        **kwargs,
    }
    reply = asyncio.run(tableau_add_action(AddActionInput.model_validate(fields)))
    assert reply.startswith("Successfully"), reply


def _datasource(path: Path, name: str) -> etree._Element:
    ds = _root(path).find(f"./datasources/datasource[@name='{name}']")
    assert ds is not None
    return ds


def _hand_action(
    path: Path, tag: str, caption: str, name: str, params: list[tuple[str, str]]
) -> None:
    """Insert a hand-written action with a sheet source and ``<params>``."""
    root = _root(path)
    actions = root.find("actions")
    if actions is None:
        actions = _insert_in_order(root, "actions", _WORKBOOK_ORDER)
    action = _insert_in_order(actions, tag, _ACTIONS_ORDER)
    action.set("caption", caption)
    action.set("name", name)
    etree.SubElement(action, "activation", type="on-select")
    etree.SubElement(
        action, "source", dashboard="Dash", type="sheet", worksheet="Sheet 1"
    )
    params_elem = etree.SubElement(action, "params")
    for param_name, value in params:
        etree.SubElement(params_elem, "param", name=param_name, value=value)


def _ds_action(path: Path) -> None:
    """Add filter action "DsAct" to the ``<actions>`` of datasource ``federated.sales``."""
    actions = _insert_in_ds_order(_datasource(path, "federated.sales"), "actions")
    action = etree.SubElement(actions, "action", caption="DsAct", name="[Action9_DS]")
    etree.SubElement(action, "activation", type="on-select")
    command = etree.SubElement(action, "command", command="tsc:tsl-filter")
    etree.SubElement(
        command,
        "param",
        name="field-captions",
        value="[federated.sales].[none:Amount:qk]",
    )


@pytest.fixture
def four_actions(action_workbook: Path) -> Path:
    """The action workbook with filter "Filt", go-to-sheet "Go", parameter "SetP", set "SetS".

    Parameter "Rate" is ``[Parameter 1]``; set "Top" on Region is ``[Set 1]``, so
    caption and name differ for both.
    """
    path = action_workbook
    _add(path, action_name="Filt")
    reply = asyncio.run(
        tableau_add_parameter(
            AddParameterInput.model_validate(
                {"filepath": str(path), "param_name": "Rate", "current_value": "1"}
            )
        )
    )
    assert reply.startswith("Successfully"), reply
    reply = asyncio.run(
        tableau_add_set(
            AddSetInput.model_validate(
                {
                    "filepath": str(path),
                    "set_name": "Top",
                    "field_name": "Region",
                    "members": ["East"],
                }
            )
        )
    )
    assert reply.startswith("Successfully"), reply
    group = _datasource(path, "federated.sales").find("group[@caption='Top']")
    assert group is not None
    group.set("name", "[Set 1]")
    _hand_action(path, "nav-action", "Go", "[Action2_GO]", [("target", "Sheet 4")])
    _hand_action(
        path,
        "edit-parameter-action",
        "SetP",
        "[Action3_P]",
        [
            ("source-field", "[federated.sales].[none:Region:nk]"),
            ("target-parameter", "[Parameters].[Parameter 1]"),
            ("extra-thing", "42"),
        ],
    )
    _hand_action(
        path,
        "edit-group-action",
        "SetS",
        "[Action4_S]",
        [("target-group", "[federated.sales].[Set 1]")],
    )
    return path


def _section(reply: str, name: str) -> str:
    """Return the part of ``reply`` from the line naming action ``name`` to the next action."""
    lines = reply.split("\n")
    start = next(
        i
        for i, line in enumerate(lines)
        if line.endswith(f". {name}") or line.startswith(f"- **{name}** ")
    )
    end = next(
        (
            i
            for i in range(start + 1, len(lines))
            if lines[i].startswith(("## ", "- **", "**Total actions:**"))
        ),
        len(lines),
    )
    return "\n".join(lines[start:end])


@TOOLS
def test_all_four_types_are_listed(four_actions: Path, tool: Tool) -> None:
    reply = tool.run(four_actions)
    assert tool.filter_type in _section(reply, "Filt")
    assert tool.go_type in _section(reply, "Go")
    assert tool.parameter_type in _section(reply, "SetP")
    assert tool.set_type in _section(reply, "SetS")


@TOOLS
def test_go_to_sheet_shows_source_and_target(four_actions: Path, tool: Tool) -> None:
    section = _section(tool.run(four_actions), "Go")
    assert _has_line(section, tool.sources.format("Sheet 1"))
    assert _has_line(section, tool.targets.format("Sheet 4"))


@TOOLS
def test_parameter_and_set_actions_show_their_details(
    four_actions: Path, tool: Tool
) -> None:
    reply = tool.run(four_actions)
    parameter = _section(reply, "SetP")
    assert _has_line(parameter, tool.detail.format("Parameter", "Rate"))
    assert _has_line(
        parameter,
        tool.detail.format("Field", "[federated.sales].[none:Region:nk]"),
    )
    assert _has_line(parameter, tool.detail.format("extra-thing", "42"))
    assert _has_line(_section(reply, "SetS"), tool.detail.format("Set", "Top"))


@TOOLS
def test_unknown_nav_target_is_shown_as_written(
    action_workbook: Path, tool: Tool
) -> None:
    _hand_action(
        action_workbook, "nav-action", "Go", "[Action1_GO]", [("target", "Nowhere")]
    )
    reply = tool.run(action_workbook)
    assert _has_line(reply, tool.targets.format("Nowhere"))


@TOOLS
def test_unknown_reference_is_shown_as_written(four_actions: Path, tool: Tool) -> None:
    _hand_action(
        four_actions,
        "edit-parameter-action",
        "Missing",
        "[Action5_M]",
        [("target-parameter", "[Parameters].[Parameter 9]")],
    )
    section = _section(tool.run(four_actions), "Missing")
    assert _has_line(
        section, tool.detail.format("Parameter", "[Parameters].[Parameter 9]")
    )


@TOOLS
def test_datasource_action_is_not_listed(four_actions: Path, tool: Tool) -> None:
    _ds_action(four_actions)
    reply = tool.run(four_actions)
    assert "DsAct" not in reply
    assert _has_line(reply, tool.total.format(4))


def _remove(path: Path, name: str) -> str:
    params = RemoveActionInput.model_validate(
        {"filepath": str(path), "action_name": name}
    )
    reply: str = asyncio.run(tableau_remove_action(params))
    return reply


def _workbook_captions(path: Path) -> list[str]:
    """Captions of the children of the workbook's own ``<actions>``."""
    actions = _root(path).find("actions")
    assert actions is not None
    return [action.get("caption", "") for action in actions]


@pytest.mark.parametrize("name", ["Filt", "Go", "SetP", "SetS"])
def test_remove_each_type(
    four_actions: Path, name: str, schema_errors: Callable[[Path], list[str]]
) -> None:
    reply = _remove(four_actions, name)
    assert reply.startswith("Successfully removed"), reply
    others = [n for n in ["Filt", "Go", "SetP", "SetS"] if n != name]
    assert sorted(_workbook_captions(four_actions)) == sorted(others)
    assert schema_errors(four_actions) == []


def test_remove_unknown_lists_the_four_names(four_actions: Path) -> None:
    with pytest.raises(ToolFailure, match="^Action 'Nope' not found.") as failure:
        _remove(four_actions, "Nope")
    available = str(failure.value).split("Available: ", 1)[1].split(", ")
    assert sorted(available) == ["Filt", "Go", "SetP", "SetS"]


def test_remove_leaves_datasource_action(four_actions: Path) -> None:
    _ds_action(four_actions)
    with pytest.raises(ToolFailure, match="^Action 'DsAct' not found.") as failure:
        _remove(four_actions, "DsAct")
    assert "DsAct" not in str(failure.value).split("Available: ", 1)[1]
    ds = _datasource(four_actions, "federated.sales")
    assert ds.find("actions/action[@caption='DsAct']") is not None


def _dependencies(path: Path, field: str) -> str:
    params = FieldDependenciesInput.model_validate(
        {"filepath": str(path), "field_name": field}
    )
    reply: str = asyncio.run(tableau_get_field_dependencies(params))
    return reply


def _action_refs(reply: str) -> list[str]:
    """Lines of the ``## Referenced in Actions`` section of ``reply``."""
    assert "## Referenced in Actions\n\n" in reply, reply
    section = reply.split("## Referenced in Actions\n\n", 1)[1]
    return section.split("\n\n", 1)[0].split("\n")


def test_field_search_finds_parameter_action(four_actions: Path) -> None:
    refs = _action_refs(_dependencies(four_actions, "Region"))
    assert "- **SetP**" in refs


def test_field_search_finds_datasource_action_of_any_tag(four_actions: Path) -> None:
    _ds_action(four_actions)
    ds_actions = _datasource(four_actions, "federated.sales").find("actions")
    assert ds_actions is not None
    action = _insert_in_order(ds_actions, "edit-parameter-action", _ACTIONS_ORDER)
    action.set("caption", "DsParam")
    action.set("name", "[Action8_DS]")
    etree.SubElement(action, "activation", type="on-select")
    params_elem = etree.SubElement(action, "params")
    etree.SubElement(
        params_elem,
        "param",
        name="source-field",
        value="[federated.sales].[none:Amount:qk]",
    )
    refs = _action_refs(_dependencies(four_actions, "Amount"))
    assert "- **DsParam**" in refs


@TOOLS
def test_several_sources_are_listed(action_workbook: Path, tool: Tool) -> None:
    _add(
        action_workbook,
        source_worksheets=["Sheet 1", "Sheet 2"],
        target_worksheets=["Sheet 3"],
    )
    reply = tool.run(action_workbook)
    assert _has_line(reply, tool.sources.format("Sheet 1, Sheet 2"))
    assert "[Dashboard]" not in reply
    assert tool.sources.format("Dash") not in reply


@TOOLS
def test_dashboard_source_without_exclude_sheet_lists_all_sheets(
    action_workbook: Path, tool: Tool
) -> None:
    root = _root(action_workbook)
    actions = etree.SubElement(root, "actions")
    action = etree.SubElement(actions, "action", caption="H", name="[Action1_H]")
    etree.SubElement(action, "activation", type="on-select")
    etree.SubElement(action, "source", dashboard="Dash", type="sheet")
    command = etree.SubElement(action, "command", command="tsc:brush")
    etree.SubElement(command, "param", name="target", value="Dash")
    reply = tool.run(action_workbook)
    assert _has_line(reply, tool.sources.format("Sheet 1, Sheet 2, Sheet 3"))
    assert _has_line(reply, tool.targets.format("Sheet 1, Sheet 2, Sheet 3"))


@TOOLS
@pytest.mark.parametrize(
    "targets", [["Sheet 2"], ["Sheet 2", "Sheet 3"], ["Sheet 1", "Sheet 2", "Sheet 3"]]
)
def test_targets_are_dashboard_sheets_minus_exclude(
    action_workbook: Path, tool: Tool, targets: list[str]
) -> None:
    _add(action_workbook, target_worksheets=targets)
    reply = tool.run(action_workbook)
    assert _has_line(reply, tool.targets.format(", ".join(targets)))


@TOOLS
def test_on_menu_is_shown_as_menu(action_workbook: Path, tool: Tool) -> None:
    _add(action_workbook, activation="on-menu")
    reply = tool.run(action_workbook)
    assert tool.menu in reply
    assert "explicit" not in reply


@TOOLS
def test_url_link_shows_url_and_no_mapping(action_workbook: Path, tool: Tool) -> None:
    _add(
        action_workbook,
        action_type="url",
        url="https://example.com/<Region>",
        target_worksheets=None,
    )
    reply = tool.run(action_workbook)
    assert tool.url_type in reply
    assert tool.url.format("https://example.com/<Region>") in reply
    assert "ield mappings" not in reply.lower()
    assert "`?` → `?`" not in reply


@TOOLS
def test_filter_mapping_is_shown(action_workbook: Path, tool: Tool) -> None:
    _add(action_workbook, field_mappings={"Region": "Order Date"})
    reply = tool.run(action_workbook)
    assert tool.filter_type in reply
    assert (
        tool.mappings.format(
            "[federated.sales].[none:Region:nk]",
            "[federated.sales].[none:Order Date:ok]",
        )
        in reply
    )
    assert "URL" not in reply


@pytest.mark.parametrize("field", ["worksheet_name", "dashboard_name"])
def test_analyze_unknown_name_is_an_error(action_workbook: Path, field: str) -> None:
    params = AnalyzeVisualsInput.model_validate(
        {"filepath": str(action_workbook), field: "Nope"}
    )
    reply = asyncio.run(tableau_analyze_visuals(params))
    assert reply.startswith("Error: "), reply
    assert "'Nope' not found" in reply


@pytest.mark.parametrize(
    "first",
    [
        ("[ds].[none:R&D:nk]", "[ds].[none:Region:nk]"),
        ("[ds].[none:Region:nk]", "[ds].[none:P&L:nk]"),
        ("[ds].[none:R&D:nk]", "[ds].[none:P&L:nk]"),
        ("[R&D].[none:R:nk]", "[R&D].[none:Area:nk]"),
        ("x~na>&y", "[ds].[none:Area:nk]"),
    ],
    ids=["source", "target", "both", "datasource", "fake_end"],
)
@pytest.mark.parametrize(
    "second",
    [[], [("[ds].[none:Region:nk]", "[ds].[none:Area:nk]")]],
    ids=["alone", "followed"],
)
def test_mappings_with_ampersand_read_back_as_written(
    first: tuple[str, str], second: list[tuple[str, str]]
) -> None:
    pairs = [first, *second]
    action = etree.Element("action")
    etree.SubElement(action, "link", expression=_mapping_expression("Dash", pairs))
    assert _link_mappings(action) == pairs


@TOOLS
def test_filter_mapping_with_ampersand_is_shown(
    action_workbook: Path, tool: Tool
) -> None:
    column = _insert_in_ds_order(
        _datasource(action_workbook, "federated.sales"), "column"
    )
    column.set("caption", "R&D")
    column.set("datatype", "string")
    column.set("name", "[R&D]")
    column.set("role", "dimension")
    column.set("type", "nominal")
    _add(action_workbook, field_mappings={"R&D": "Region"})
    reply = tool.run(action_workbook)
    assert (
        tool.mappings.format(
            "[federated.sales].[none:R&D:nk]", "[federated.sales].[none:Region:nk]"
        )
        in reply
    )
    assert "~na>" not in reply
