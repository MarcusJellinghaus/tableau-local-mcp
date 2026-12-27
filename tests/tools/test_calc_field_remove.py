"""tableau_remove_calculated_field: a field in use is refused, an unused one goes clean."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from removal_samples import (
    AMOUNT_BIN,
    NET_BIN,
    NET_FILTER,
    REGION_GROUP,
    SPARE,
    SPARE_FOLDER,
    Edit,
    calc,
    edits,
    in_sales,
    net_off_its_sheet,
    net_on_rows,
)
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.tools import sorts
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]

_PARSER = etree.XMLParser(remove_blank_text=True)


def _cached(path: Path) -> bytes:
    """Return the cached workbook's XML without the whitespace between elements."""
    root = state.context.workbooks[_check_path(str(path))].getroot()
    return etree.tostring(etree.fromstring(etree.tostring(root), _PARSER))


def _xml(*steps: Edit) -> bytes:
    """Return BASE_TWB changed by ``steps``, without the whitespace between elements."""
    return etree.tostring(
        etree.fromstring(edits(*steps)(BASE_TWB).encode("utf-8"), _PARSER)
    )


def _remove(run_tool: RunTool, path: Path, field_name: str) -> str:
    return run_tool(
        cf.tableau_remove_calculated_field,
        cf.RemoveCalculatedFieldInput,
        filepath=str(path),
        field_name=field_name,
    )


def _refusal(run_tool: RunTool, path: Path, field_name: str) -> str:
    """Return the refusal and check that the cached workbook stayed as it was."""
    _parse_workbook(str(path))
    before = _cached(path)
    with pytest.raises(ToolFailure) as info:
        _remove(run_tool, path, field_name)
    assert _cached(path) == before
    return str(info.value)


def test_field_on_the_rows_of_a_sheet_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(path),
        datasource_name="Sales",
        field_name="Double",
        formula="[Amount] * 2",
    )
    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="U",
        rows=["Double"],
        cols=["Region"],
    )

    text = _refusal(run_tool, path, "Double")

    assert text.startswith("Can't remove 'Double': first remove it from sheet 'U'")
    assert "rows" in text.splitlines()[0], text


def test_calc_field_sorted_by_and_in_measure_values_names_both(
    sample: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sample()
    run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(path),
        field_name="Double",
        formula="[Amount] * 2",
    )
    run_tool(
        sorts.tableau_add_sort,
        sorts.AddSortInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Product",
        sort_type="field",
        sort_by_field="Double",
        direction="DESC",
    )

    text = _refusal(run_tool, path, "Double")

    lines = text.splitlines()
    assert lines[0] == (
        "Can't remove 'Double': first remove it from sheet 'Sheet 1' (sort)."
    ), text
    assert "Sheet 'Sheet 1' (Measure Values (sum)): no tool can change it." in lines[1]


def test_every_use_is_named(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(
        edits(net_on_rows, in_sales(NET_BIN), in_sales(NET_FILTER))(BASE_TWB)
    )

    text = _refusal(run_tool, path, "Net")

    head = text.splitlines()[0]
    assert "sheet 'Sheet 1' (rows)" in head, text
    assert "bin 'Net (bin)'" in head, text
    assert "datasource 'Sales' (filter)" in head, text
    assert "tableau_modify_calculated_field" in text


@pytest.mark.parametrize(
    ("xml", "caption"),
    [
        pytest.param(
            REGION_GROUP + calc("Pick", "[Pick]", "[Region (group)]"),
            "Region (group)",
            id="group",
        ),
        pytest.param(
            AMOUNT_BIN + calc("Binned", "[Binned]", "[Amount (bin)] * 2"),
            "Amount (bin)",
            id="bin",
        ),
    ],
)
def test_group_or_bin_in_use_is_refused(
    write_twb: WriteTwb, run_tool: RunTool, xml: str, caption: str
) -> None:
    path = write_twb(in_sales(xml)(BASE_TWB))

    text = _refusal(run_tool, path, caption)

    assert text.startswith(f"Can't remove '{caption}': first remove it from formula")


def test_unused_field_goes_with_its_copies(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(net_off_its_sheet(BASE_TWB))

    reply = _remove(run_tool, path, "Net")

    assert reply == "Removed calculated field 'Net'."
    assert _cached(path) == _xml()


def test_field_in_a_folder_is_removed_and_the_folder_named(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(edits(in_sales(SPARE), in_sales(SPARE_FOLDER))(BASE_TWB))

    reply = _remove(run_tool, path, "Spare")

    assert reply == (
        "Removed calculated field 'Spare'. Also removed from folder 'Extra'."
    )
    assert _cached(path) == _xml(
        in_sales("<folders-common><folder name='Extra' /></folders-common>")
    )
