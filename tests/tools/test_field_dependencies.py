"""Tests for the tool that traces where a field is used across a workbook."""

from collections.abc import Callable
from pathlib import Path

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB, COPIES_TWB

from tableau_local_mcp.tools import actions, field_dependencies, groups_bins

_DS = "federated.region_data"


def _twb(sort_xml: str) -> str:
    return f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
          {sort_xml}
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


@pytest.mark.parametrize(
    ("sort_xml", "field_name"),
    [
        (
            f"<computed-sort column='[{_DS}].[none:Region:nk]' direction='DESC'"
            f" using='[{_DS}].[sum:Amount:qk]' />",
            "Amount",
        ),
        (
            f"<manual-sort column='[{_DS}].[none:Region:nk]' direction='ASC'>"
            "<dictionary><bucket>&quot;East&quot;</bucket></dictionary>"
            "</manual-sort>",
            "Region",
        ),
    ],
    ids=["computed-sort-using", "manual-sort-column"],
)
def test_lists_sort_usage_for_schema_sort_forms(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    sort_xml: str,
    field_name: str,
) -> None:
    path = write_twb(_twb(sort_xml))
    reply = run_tool(
        field_dependencies.tableau_get_field_dependencies,
        field_dependencies.FieldDependenciesInput,
        filepath=str(path),
        field_name=field_name,
    )

    assert "- **Sheet 1:** Sort" in reply, reply


@pytest.mark.parametrize(
    ("encoding_xml", "usage"),
    [
        (f"<text column='[{_DS}].[sum:Amount:qk]' />", "Label encoding"),
        (f"<lod column='[{_DS}].[sum:Amount:qk]' />", "Detail encoding"),
    ],
    ids=["text", "lod"],
)
def test_lists_label_and_detail_encodings(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    encoding_xml: str,
    usage: str,
) -> None:
    pane = f"</view><panes><pane><encodings>{encoding_xml}</encodings></pane></panes>"
    path = write_twb(_twb("").replace("</view>", pane, 1))
    reply = run_tool(
        field_dependencies.tableau_get_field_dependencies,
        field_dependencies.FieldDependenciesInput,
        filepath=str(path),
        field_name="Amount",
    )

    assert f"- **Sheet 1:** {usage}" in reply, reply


def test_lists_action_whose_link_names_the_field_percent_encoded(
    action_workbook: Path, run_tool: Callable[..., str]
) -> None:
    added = run_tool(
        actions.tableau_add_action,
        actions.AddActionInput,
        filepath=str(action_workbook),
        dashboard_name="Dash",
        action_name="Region to Date",
        action_type="filter",
        source_worksheets=["Sheet 1"],
        target_worksheets=["Sheet 2"],
        field_mappings={"Region": "Order Date"},
    )
    assert added.startswith("Successfully"), added

    reply = run_tool(
        field_dependencies.tableau_get_field_dependencies,
        field_dependencies.FieldDependenciesInput,
        filepath=str(action_workbook),
        field_name="Order Date",
    )

    assert "## Referenced in Actions" in reply, reply
    assert "- **Region to Date**" in reply, reply


def test_lists_group_of_the_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(BASE_TWB)
    added = run_tool(
        groups_bins.tableau_add_group,
        groups_bins.AddGroupInput,
        filepath=str(path),
        field_name="Region",
        group_name="Areas",
        groups={"North": ["East"]},
    )
    assert added.startswith("Successfully"), added

    reply = run_tool(
        field_dependencies.tableau_get_field_dependencies,
        field_dependencies.FieldDependenciesInput,
        filepath=str(path),
        field_name="Region",
    )

    assert "## Referenced in Calculated Fields" in reply, reply
    assert "- **Areas** (Sales)" in reply, reply


def test_field_dependencies_lists_copied_formula_under_owner(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(COPIES_TWB)

    reply = run_tool(
        field_dependencies.tableau_get_field_dependencies,
        field_dependencies.FieldDependenciesInput,
        filepath=str(path),
        field_name="Target",
    )

    assert "- **Goal** (Targets)" in reply, reply
    assert "- **Goal** (Sales)" not in reply, reply


def test_field_without_references_is_a_normal_reply(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(""))
    reply = run_tool(
        field_dependencies.tableau_get_field_dependencies,
        field_dependencies.FieldDependenciesInput,
        filepath=str(path),
        field_name="Nope",
    )

    assert reply.startswith("# Field Dependencies: `Nope`"), reply
    assert "_No references found for this field." in reply, reply


def test_missing_workbook_is_an_error(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    with pytest.raises(ToolFailure, match="^File not found: "):
        run_tool(
            field_dependencies.tableau_get_field_dependencies,
            field_dependencies.FieldDependenciesInput,
            filepath=str(tmp_path / "missing.twb"),
            field_name="Region",
        )
