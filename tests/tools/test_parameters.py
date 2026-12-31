"""The parameter tools: failures, switching between list and range, updating the copies."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel
from removal_samples import (
    calc,
    edits,
    in_sales,
    without_threshold,
    workbook_actions,
)
from schema_cases.schema_case import BASE_TWB, parameter_copies

from tableau_local_mcp import state
from tableau_local_mcp.tools import parameters
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook
from tableau_local_mcp.xml_helpers import _dependency_copies

RunTool = Callable[..., str]


def _threshold(path: Path) -> etree._Element:
    """Return the cached column of the base workbook's parameter "Threshold"."""
    tree = state.context.workbooks[_check_path(str(path))]
    col = tree.find(".//datasource[@name='Parameters']/column[@caption='Threshold']")
    assert col is not None
    return col


@pytest.mark.parametrize(
    ("word", "written"), [("all", "any"), ("list", "list"), ("range", "range")]
)
def test_allowable_values_are_written_in_the_words_of_the_xml(
    write_twb: Callable[[str], Path], run_tool: RunTool, word: str, written: str
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        parameters.add_parameter,
        parameters.AddParameterInput,
        file_path=str(path),
        parameter_name="Limit",
        data_type="integer",
        current_value="1",
        allowable_values=word,
    )
    tree = state.context.workbooks[_check_path(str(path))]
    col = tree.find(".//datasource[@name='Parameters']/column[@caption='Limit']")
    assert col is not None
    assert col.get("param-domain-type") == written


def test_range_to_list_drops_the_range(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = run_tool(
        parameters.modify_parameter,
        parameters.ModifyParameterInput,
        file_path=str(path),
        parameter_name="Threshold",
        values=["10", "20"],
    )

    assert reply.startswith("Modified parameter 'Threshold'"), reply
    col = _threshold(path)
    assert col.find("range") is None
    assert [m.get("value") for m in col.iterfind("members/member")] == ["10", "20"]
    assert col.get("param-domain-type") == "list"


def test_list_to_range_drops_the_members(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    for args in (
        {"values": ["10", "20"]},
        {"min_value": "5", "step_size": "5"},
    ):
        reply = run_tool(
            parameters.modify_parameter,
            parameters.ModifyParameterInput,
            file_path=str(path),
            parameter_name="Threshold",
            **args,
        )
        assert reply.startswith("Modified parameter 'Threshold'"), reply

    col = _threshold(path)
    assert col.find("members") is None
    assert len(col.findall("range")) == 1
    assert col.get("param-domain-type") == "range"


def test_list_values_and_range_bounds_at_once_are_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(
        ToolFailure, match="^Give either list values or range bounds, not both.$"
    ):
        run_tool(
            parameters.modify_parameter,
            parameters.ModifyParameterInput,
            file_path=str(path),
            parameter_name="Threshold",
            values=["10"],
            max_value="50",
        )

    assert etree.tostring(_parse_workbook(str(path))) == before


_REMOVE = (parameters.remove_parameter, parameters.RemoveParameterInput)
_MODIFY = (parameters.modify_parameter, parameters.ModifyParameterInput)


@pytest.mark.parametrize(
    ("tool", "args"),
    [(_REMOVE, {}), (_MODIFY, {"current_value": "1"})],
    ids=["remove", "modify"],
)
def test_workbook_without_parameters_is_an_error(
    twb_path: Path,
    run_tool: RunTool,
    tool: tuple[Any, type[BaseModel]],
    args: dict[str, Any],
) -> None:
    with pytest.raises(ToolFailure, match="^No parameters found in this workbook.$"):
        run_tool(*tool, file_path=str(twb_path), parameter_name="Threshold", **args)


def test_list_without_parameters_is_a_normal_reply(
    twb_path: Path, run_tool: RunTool
) -> None:
    reply = run_tool(
        parameters.list_parameters,
        parameters.ListParametersInput,
        file_path=str(twb_path),
    )

    assert reply == "No parameters found in this workbook."


@pytest.mark.parametrize(
    ("tool", "args"),
    [(_REMOVE, {}), (_MODIFY, {"current_value": "1"})],
    ids=["remove", "modify"],
)
def test_unknown_parameter_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    tool: tuple[Any, type[BaseModel]],
    args: dict[str, Any],
) -> None:
    path = write_twb(BASE_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(
        ToolFailure, match="^Parameter 'Nope' not found. Available: Threshold$"
    ):
        run_tool(*tool, file_path=str(path), parameter_name="Nope", **args)

    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


def test_modify_without_changes_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(ToolFailure, match="^No changes specified"):
        run_tool(*_MODIFY, file_path=str(path), parameter_name="Threshold")


def test_used_parameter_name_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(ToolFailure, match="^Parameter 'threshold' already exists.$"):
        run_tool(
            parameters.add_parameter,
            parameters.AddParameterInput,
            file_path=str(path),
            parameter_name="threshold",
            current_value="1",
        )


# A URL action whose link names [Parameters].[Parameter 1] percent-encoded
_ENCODED_LINK = (
    "<action caption='Go' name='[Action1]'>"
    "<activation type='on-select' />"
    "<source dashboard='Dash' type='sheet' worksheet='Sheet 1' />"
    "<link expression='https://example.com/?p=%5BParameters%5D.%5BParameter%201%5D' />"
    "</action>"
)

# A calculated field of Sales that names the parameter in other letter case
_LOWER_CASE = calc("Net", "[Net]", "[Amount] * [parameters].[parameter 1]")


@pytest.mark.parametrize(
    ("edit", "expected"),
    [
        (without_threshold, "[Parameter 1]"),
        (edits(without_threshold, workbook_actions(_ENCODED_LINK)), "[Parameter 2]"),
        (edits(without_threshold, in_sales(_LOWER_CASE)), "[Parameter 2]"),
        (lambda text: text, "[Parameter 2]"),
    ],
    ids=["no-mentions", "percent-encoded-link", "other-letter-case", "existing"],
)
def test_new_parameter_skips_every_name_the_workbook_mentions(
    edit: Callable[[str], str],
    expected: str,
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
) -> None:
    path = write_twb(edit(BASE_TWB))

    run_tool(
        parameters.add_parameter,
        parameters.AddParameterInput,
        file_path=str(path),
        parameter_name="Rate",
        current_value="1",
    )

    tree = state.context.workbooks[_check_path(str(path))]
    col = tree.find(".//datasource[@name='Parameters']/column[@caption='Rate']")
    assert col is not None and col.get("name") == expected


def _modify(run_tool: RunTool, path: Path, **args: Any) -> str:
    reply = run_tool(*_MODIFY, file_path=str(path), parameter_name="Threshold", **args)
    assert reply.startswith("Modified parameter 'Threshold'"), reply
    return reply


def _copies(path: Path) -> list[etree._Element]:
    """Return the cached copies of [Parameter 1]: Sales, Sheet 1, Sheet 2, Dash."""
    tree = state.context.workbooks[_check_path(str(path))]
    return _dependency_copies(tree.getroot(), "Parameters", "[Parameter 1]")


def _domain(col: etree._Element) -> list[etree._Element]:
    return col.findall("range") + col.findall("members")


def _matches(copy: etree._Element, param: etree._Element) -> bool:
    """Tell whether the copy holds the parameter's value, formula and domain."""
    if copy.get("value") is not None and copy.get("value") != param.get("value"):
        return False
    calc = copy.find("calculation")
    param_calc = param.find("calculation")
    if (
        calc is not None
        and param_calc is not None
        and calc.get("formula") != param_calc.get("formula")
    ):
        return False
    return copy.get("param-domain-type") == param.get("param-domain-type") and [
        etree.tostring(e, with_tail=False) for e in _domain(copy)
    ] == [etree.tostring(e, with_tail=False) for e in _domain(param)]


@pytest.mark.parametrize(
    "calls",
    [
        [{"current_value": "42"}],
        [{"min_value": "5", "max_value": "50", "step_size": "5"}],
        [{"values": ["10", "20"]}],
        [{"values": ["10", "20"]}, {"min_value": "5", "max_value": "50"}],
    ],
    ids=["value", "range", "list", "range-list-range"],
)
def test_copies_follow_each_change(
    calls: list[dict[str, Any]], write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(parameter_copies(BASE_TWB))

    for args in calls:
        _modify(run_tool, path, **args)

    param = _threshold(path)
    copies = _copies(path)
    assert len(copies) == 4
    for copy in copies:
        assert _matches(copy, param), etree.tostring(copy)
        domain = _domain(copy)
        assert len(domain) <= 1
        if domain:
            assert copy[-1] is domain[0]


def test_outdated_copy_is_repaired(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(parameter_copies(BASE_TWB))

    _modify(run_tool, path, step_size="2")

    dash = _copies(path)[3]
    calc = dash.find("calculation")
    rng = dash.find("range")
    assert dash.get("value") == "10"
    assert calc is not None and calc.get("formula") == "10"
    assert rng is not None and rng.get("max") == "100"


def test_copy_without_value_or_calculation_stays_without(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(parameter_copies(BASE_TWB))

    _modify(run_tool, path, current_value="42")

    sheet_2 = _copies(path)[2]
    assert sheet_2.get("value") is None
    assert sheet_2.find("calculation") is None
    assert _matches(sheet_2, _threshold(path))


def test_copy_keeps_its_other_settings(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(parameter_copies(BASE_TWB))

    _modify(run_tool, path, values=["10", "20"])

    sheet_1 = _copies(path)[1]
    assert sheet_1.get("caption") == "Threshold"
    assert sheet_1.get("datatype") == "integer"
    assert sheet_1.get("default-format") == "n#,##0"
    instance = sheet_1.getnext()
    assert instance is not None and instance.tag == "column-instance"
    assert instance.get("column") == "[Parameter 1]"


_STORY = """    <dashboard name='Story' type-v2='storyboard'>
      <story-points>
        <story-point captured-sheet='Sheet 1' id='1'>
          <currentDeltas>
            <worksheet name='Sheet 1'>
              <datasource-dependencies datasource='Parameters'>
                <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='10'>
                  <calculation class='tableau' formula='10' />
                  <range granularity='1' max='100' min='0' />
                </column>
              </datasource-dependencies>
            </worksheet>
            <datasource name='Parameters'>
              <column name='[Parameters].[Parameter 1]' value='10' />
            </datasource>
          </currentDeltas>
        </story-point>
      </story-points>
    </dashboard>
  </dashboards>"""


def test_story_point_values_stay(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    twb = parameter_copies(BASE_TWB)
    assert twb.count("</dashboards>") == 1
    path = write_twb(twb.replace("  </dashboards>", _STORY))

    def story_point() -> bytes:
        tree = state.context.workbooks[_check_path(str(path))]
        point = tree.find(".//story-point")
        assert point is not None
        return etree.tostring(point)

    _parse_workbook(str(path))
    before = story_point()

    _modify(run_tool, path, current_value="42")

    assert story_point() == before


def test_same_name_in_other_datasource_stays(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(parameter_copies(BASE_TWB))

    _modify(run_tool, path, current_value="42")

    tree = state.context.workbooks[_check_path(str(path))]
    decoy = tree.find(
        ".//worksheet[@name='Sheet 1']//datasource-dependencies"
        "[@datasource='federated.sales']/column[@caption='Decoy']"
    )
    assert decoy is not None
    calc = decoy.find("calculation")
    assert decoy.get("value") == "10"
    assert calc is not None and calc.get("formula") == "10"


def test_unused_parameter_works_as_today(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    _modify(run_tool, path, current_value="42")

    col = _threshold(path)
    calc = col.find("calculation")
    assert col.get("value") == "42"
    assert calc is not None and calc.get("formula") == "42"
