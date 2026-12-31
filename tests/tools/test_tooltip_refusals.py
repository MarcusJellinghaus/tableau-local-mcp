"""tableau_add_encoding on Tooltip refuses the fields Tableau draws no chart with there.

A bin, a date part, a set, a group and a measure without aggregation empty the chart on
Tooltip, in every notation and also with aggregation switched off. The tool refuses them,
names a way that works, and leaves the workbook as it was.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.encodings import AddEncodingInput, tableau_add_encoding
from tableau_local_mcp.tools.groups_bins import (
    AddBinInput,
    AddGroupInput,
    tableau_add_bin,
    tableau_add_group,
)
from tableau_local_mcp.tools.sets import AddSetInput, tableau_add_set
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]

_NO_CHART = "and Tableau draws no chart with it on Tooltip."

# Amount in the Sales datasource; the sheets' dependencies are indented deeper
_AMOUNT_COLUMN = (
    "\n      <column caption='Amount' datatype='real' name='[Amount]' role='measure' "
    "type='quantitative' />"
)


def _aggregation_off() -> str:
    """Return BASE_TWB whose Sheet 2 has aggregation switched off."""
    head, sep, rest = BASE_TWB.partition("<worksheet name='Sheet 2'>")
    old = "<aggregation value='true' />"
    assert rest.count(old) == 1
    return head + sep + rest.replace(old, "<aggregation value='false' />")


def _with_bin(calculation_attrs: str) -> str:
    """Return BASE_TWB whose Sales datasource has a hand-written bin of Amount."""
    assert BASE_TWB.count(_AMOUNT_COLUMN) == 1
    bin_column = (
        "\n      <column caption='Amount (bin)' datatype='integer' "
        "name='[Amount (bin)]' role='dimension' type='ordinal'>"
        f"<calculation class='bin' formula='[Amount]' {calculation_attrs} />"
        "</column>"
    )
    return BASE_TWB.replace(_AMOUNT_COLUMN, _AMOUNT_COLUMN + bin_column, 1)


def _setup(
    write_twb: Callable[[str], Path], run_tool: RunTool, twb: str = BASE_TWB
) -> Path:
    """Write the workbook and add the bin, the group and the set of the tests."""
    path = write_twb(twb)
    run_tool(
        tableau_add_bin,
        AddBinInput,
        filepath=str(path),
        field_name="Amount",
        bin_size=250,
    )
    run_tool(
        tableau_add_group,
        AddGroupInput,
        filepath=str(path),
        group_name="Region Group",
        field_name="Region",
        groups={"A": ["West"]},
    )
    run_tool(
        tableau_add_set,
        AddSetInput,
        filepath=str(path),
        set_name="Two Regions",
        field_name="Region",
        members=["West", "East"],
    )
    return path


def _add(
    run_tool: RunTool,
    path: Path,
    field_name: str,
    aggregation: str | None = None,
    encoding_type: str = "tooltip",
    sheet: str = "Sheet 2",
) -> str:
    return run_tool(
        tableau_add_encoding,
        AddEncodingInput,
        filepath=str(path),
        worksheet_name=sheet,
        encoding_type=encoding_type,
        field_name=field_name,
        aggregation=aggregation,
    )


def _refusal(
    run_tool: RunTool, path: Path, field_name: str, aggregation: str | None = None
) -> str:
    with pytest.raises(ToolFailure) as caught:
        _add(run_tool, path, field_name, aggregation)
    return str(caught.value)


def _tree_text(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


def test_bin_message(write_twb: Callable[[str], Path], run_tool: RunTool) -> None:
    path = _setup(write_twb, run_tool)

    assert _refusal(run_tool, path, "Amount (bin)") == (
        f"'Amount (bin)' is a bin, {_NO_CHART} Write its formula out in a calculated "
        "field with tableau_add_calculated_field: ATTR(FLOOR([Amount] / 250) * 250) "
        "with data_type integer, or put the bin on Detail, which splits the marks. "
        "A calculated field ATTR([Amount (bin)]) fails too."
    )


def test_set_message(write_twb: Callable[[str], Path], run_tool: RunTool) -> None:
    path = _setup(write_twb, run_tool)

    assert _refusal(run_tool, path, "Two Regions") == (
        f"'Two Regions' is a set, {_NO_CHART} Use a calculated field "
        "ATTR([Two Regions]) with data_type boolean (tableau_add_calculated_field), "
        "or put the set on Detail."
    )


def test_group_message(write_twb: Callable[[str], Path], run_tool: RunTool) -> None:
    path = _setup(write_twb, run_tool)

    assert _refusal(run_tool, path, "Region Group") == (
        f"'Region Group' is a group, {_NO_CHART} Use a calculated field "
        "ATTR([Region Group]) with data_type string (tableau_add_calculated_field), "
        "or put the group on Detail."
    )


def test_date_part_message(write_twb: Callable[[str], Path], run_tool: RunTool) -> None:
    path = _setup(write_twb, run_tool)

    assert _refusal(run_tool, path, "tmn:Order Date:ok") == (
        f"'Order Date' is a date part, {_NO_CHART} Use a calculated field "
        "(tableau_add_calculated_field), e.g. ATTR(DATETRUNC('month', [Order Date])) "
        "with data_type date or ATTR(YEAR([Order Date])) with data_type integer, "
        "or put the date itself on Tooltip."
    )


def test_measure_message(write_twb: Callable[[str], Path], run_tool: RunTool) -> None:
    path = _setup(write_twb, run_tool)

    assert _refusal(run_tool, path, "none:Amount:qk") == (
        f"'Amount' is a measure without aggregation, {_NO_CHART} Give the field "
        "without the none: prefix, e.g. 'Amount' or 'sum:Amount:qk', and leave "
        "aggregation out or give one other than 'none'."
    )


def test_bin_sized_by_a_parameter(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(
        _with_bin("decimals='0' peg='0' size-parameter='[Parameters].[Parameter 1]'")
    )

    message = _refusal(run_tool, path, "Amount (bin)")

    assert (
        "ATTR(FLOOR([Amount] / [Parameters].[Parameter 1]) * [Parameters].[Parameter 1])"
        " with data_type real," in message
    )
    assert "None" not in message


def test_bin_with_fractional_size_names_real(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_with_bin("decimals='1' peg='0' size='0.5'"))

    assert "ATTR(FLOOR([Amount] / 0.5) * 0.5) with data_type real," in _refusal(
        run_tool, path, "Amount (bin)"
    )


def test_bin_without_size(write_twb: Callable[[str], Path], run_tool: RunTool) -> None:
    path = write_twb(_with_bin("decimals='0' peg='0'"))

    assert _refusal(run_tool, path, "Amount (bin)") == (
        f"'Amount (bin)' is a bin, {_NO_CHART} Put the bin on Detail, which splits "
        "the marks. A calculated field ATTR([Amount (bin)]) fails too."
    )


@pytest.mark.parametrize("aggregation_on", [True, False], ids=["on", "off"])
@pytest.mark.parametrize(
    ("field_name", "aggregation", "start"),
    [
        ("Amount (bin)", None, "'Amount (bin)' is a bin"),
        ("attr:Amount (bin):ok", None, "'Amount (bin)' is a bin"),
        ("min:Amount (bin):ok", None, "'Amount (bin)' is a bin"),
        ("Amount (bin)", "min", "'Amount (bin)' is a bin"),
        ("tmn:Order Date:ok", None, "'Order Date' is a date part"),
        ("yr:Order Date:ok", None, "'Order Date' is a date part"),
        ("Two Regions", None, "'Two Regions' is a set"),
        ("io:Two Regions:nk", None, "'Two Regions' is a set"),
        ("Region Group", None, "'Region Group' is a group"),
        ("none:Region Group:nk", None, "'Region Group' is a group"),
        ("Region Group", "min", "'Region Group' is a group"),
        ("Amount", "none", "'Amount' is a measure without aggregation"),
        ("none:Amount:qk", None, "'Amount' is a measure without aggregation"),
    ],
)
def test_refused_and_workbook_unchanged(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    aggregation_on: bool,
    field_name: str,
    aggregation: str | None,
    start: str,
) -> None:
    twb = BASE_TWB if aggregation_on else _aggregation_off()
    path = _setup(write_twb, run_tool, twb)
    before = _tree_text(path)

    message = _refusal(run_tool, path, field_name, aggregation)

    assert message.startswith(start)
    assert _tree_text(path) == before


def test_measure_with_aggregation_is_added(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _setup(write_twb, run_tool)

    reply = _add(run_tool, path, "none:Amount:qk", aggregation="avg")

    assert reply == "Added tooltip avg:Amount:qk on 'Sheet 2'."


def test_bin_on_detail_is_added(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = _setup(write_twb, run_tool)

    reply = _add(run_tool, path, "Amount (bin)", encoding_type="detail")

    assert reply.startswith("Added detail ")
