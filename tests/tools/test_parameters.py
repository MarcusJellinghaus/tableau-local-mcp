"""tableau_modify_parameter: switching between list and range parameters."""

from collections.abc import Callable
from pathlib import Path

from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools import parameters
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]


def _threshold(path: Path) -> etree._Element:
    """Return the cached column of the base workbook's parameter "Threshold"."""
    tree = state.context.workbooks[_check_path(str(path))]
    col = tree.find(".//datasource[@name='Parameters']/column[@caption='Threshold']")
    assert col is not None
    return col


def test_range_to_list_drops_the_range(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = run_tool(
        parameters.tableau_modify_parameter,
        parameters.ModifyParameterInput,
        filepath=str(path),
        param_name="Threshold",
        new_allowed_values=["10", "20"],
    )

    assert not reply.startswith("Error"), reply
    col = _threshold(path)
    assert col.find("range") is None
    assert [m.get("value") for m in col.iterfind("members/member")] == ["10", "20"]
    assert col.get("param-domain-type") == "list"


def test_list_to_range_drops_the_members(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    for args in (
        {"new_allowed_values": ["10", "20"]},
        {"new_min": "5", "new_step": "5"},
    ):
        reply = run_tool(
            parameters.tableau_modify_parameter,
            parameters.ModifyParameterInput,
            filepath=str(path),
            param_name="Threshold",
            **args,
        )
        assert not reply.startswith("Error"), reply

    col = _threshold(path)
    assert col.find("members") is None
    assert len(col.findall("range")) == 1
    assert col.get("param-domain-type") == "range"


def test_list_values_and_range_bounds_at_once_are_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    reply = run_tool(
        parameters.tableau_modify_parameter,
        parameters.ModifyParameterInput,
        filepath=str(path),
        param_name="Threshold",
        new_allowed_values=["10"],
        new_max="50",
    )

    assert reply == "Error: Give either list values or range bounds, not both."
    assert etree.tostring(_parse_workbook(str(path))) == before
