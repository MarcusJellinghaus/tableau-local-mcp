"""A sheet can't use a hidden field: the tools that write a field into a sheet refuse it.

Tableau shows a broken sheet for a hidden field in use. Tools that only read a field
(sets, groups, bins, formulas, datasource filters, action mappings) still take it.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.tools.actions import AddActionInput, tableau_add_action
from tableau_local_mcp.tools.annotations import (
    AddReferenceLineInput,
    tableau_add_reference_line,
)
from tableau_local_mcp.tools.calc_fields import (
    AddCalculatedFieldInput,
    tableau_add_calculated_field,
)
from tableau_local_mcp.tools.encodings import AddEncodingInput, tableau_add_encoding
from tableau_local_mcp.tools.filters_datasource import (
    AddDatasourceFilterInput,
    tableau_add_datasource_filter,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddRelativeDateFilterInput,
    AddWorksheetFilterInput,
    tableau_add_relative_date_filter,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.tools.groups_bins import (
    AddBinInput,
    AddGroupInput,
    tableau_add_bin,
    tableau_add_group,
)
from tableau_local_mcp.tools.sets import AddSetInput, tableau_add_set
from tableau_local_mcp.tools.sorts import AddSortInput, tableau_add_sort
from tableau_local_mcp.tools.tooltips import SetTooltipInput, tableau_set_tooltip
from tableau_local_mcp.tools.worksheets_combo import (
    CreateComboChartInput,
    tableau_create_combo_chart,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.tools.worksheets_modify import (
    ModifyWorksheetInput,
    ReorderShelvesInput,
    tableau_modify_worksheet,
    tableau_reorder_shelves,
)
from tableau_local_mcp.workbook_io import _parse_workbook

RunTool = Callable[..., str]

_SHEET = """
    <worksheet name='{name}'>
      <table>
        <view>
          <datasources>
            <datasource caption='Shop' name='federated.h' />
          </datasources>
          <datasource-dependencies datasource='federated.h'>
            <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
            <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
            <column-instance column='[Amount]' derivation='Sum' name='[sum:Amount:qk]' pivot='key' type='quantitative' />
            <column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal' />
          </datasource-dependencies>
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-disallow'>
            <view><breakdown value='auto' /></view>
            <mark class='Automatic' />
          </pane>
        </panes>
        <rows>[federated.h].[sum:Amount:qk]</rows>
        <cols>[federated.h].[none:Region:nk]</cols>
      </table>
      <simple-id uuid='{{B0000000-0000-4000-8000-00000000000{number}}}' />
    </worksheet>"""

_WINDOW = """
    <window class='worksheet' name='{name}'>
      <cards>
        <edge name='left'>
          <strip size='234'><card type='marks' /></strip>
        </edge>
      </cards>
      <simple-id uuid='{{A0000000-0000-4000-8000-00000000000{number}}}' />
    </window>"""

_WORKBOOK = """<?xml version='1.0' encoding='utf-8'?>
<workbook original-version='26.3' source-build='0.0.0 (0000.0.0.0)' source-platform='win' version='26.3' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <ManifestByVersion />
  </document-format-change-manifest>
  <datasources>
    <datasource caption='Shop' inline='true' name='federated.h' version='26.3'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Secret' datatype='real' hidden='true' name='[Secret]' role='measure' type='quantitative' />
      <column datatype='string' hidden='true' name='[Hidden Region]' role='dimension' type='nominal' />
      <column caption='Hidden Date' datatype='date' hidden='true' name='[Hidden Date]' role='dimension' type='ordinal' />
    </datasource>
  </datasources>
  <worksheets>{sheet_1}{sheet_2}
  </worksheets>
  <dashboards>
    <dashboard name='Dash'>
      <style />
      <size maxheight='800' maxwidth='1000' minheight='800' minwidth='1000' />
      <zones>
        <zone h='100000' id='1' name='Sheet 1' w='50000' x='0' y='0' />
        <zone h='100000' id='2' name='Sheet 2' w='50000' x='50000' y='0' />
      </zones>
      <simple-id uuid='{{B0000000-0000-4000-8000-000000000009}}' />
    </dashboard>
  </dashboards>
  <windows>{window_1}{window_2}
    <window class='dashboard' name='Dash'>
      <viewpoints>
        <viewpoint name='Sheet 1' />
        <viewpoint name='Sheet 2' />
      </viewpoints>
      <active id='-1' />
      <simple-id uuid='{{A0000000-0000-4000-8000-000000000009}}' />
    </window>
  </windows>
</workbook>
"""


def _xml() -> str:
    return _WORKBOOK.format(
        sheet_1=_SHEET.format(name="Sheet 1", number=1),
        sheet_2=_SHEET.format(name="Sheet 2", number=2),
        window_1=_WINDOW.format(name="Sheet 1", number=1),
        window_2=_WINDOW.format(name="Sheet 2", number=2),
    )


@pytest.fixture
def path(write_twb: Callable[[str], Path]) -> Path:
    return write_twb(_xml())


def _snapshot(path: Path) -> bytes:
    return etree.tostring(_parse_workbook(str(path)))


def _hidden(label: str) -> str:
    return (
        f"^'{label}' is hidden, and a sheet can't use a hidden field. "
        r"Unhide it first with tableau_hide_field \(hidden=false\).$"
    )


_SHEET_1 = {"worksheet_name": "Sheet 1"}

# (tool, input model, fields, caption in the message)
_REFUSED: list[tuple[Any, Any, dict[str, Any], str]] = [
    (
        tableau_create_worksheet,
        CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Secret"], "cols": ["Region"]},
        "Secret",
    ),
    (
        tableau_modify_worksheet,
        ModifyWorksheetInput,
        {**_SHEET_1, "add_cols": ["Hidden Region"]},
        "Hidden Region",
    ),
    (
        tableau_reorder_shelves,
        ReorderShelvesInput,
        {**_SHEET_1, "rows": ["Amount", "Secret"]},
        "Secret",
    ),
    (
        tableau_create_combo_chart,
        CreateComboChartInput,
        {
            "worksheet_name": "New",
            "dimensions": ["Region"],
            "measure_1": "Amount",
            "measure_2": "Secret",
        },
        "Secret",
    ),
    (
        tableau_add_encoding,
        AddEncodingInput,
        {**_SHEET_1, "encoding_type": "color", "field_name": "Hidden Region"},
        "Hidden Region",
    ),
    (
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        {
            **_SHEET_1,
            "field_name": "Secret",
            "filter_type": "quantitative",
            "mode": "range",
            "min_value": "1",
            "max_value": "5",
        },
        "Secret",
    ),
    (
        tableau_add_relative_date_filter,
        AddRelativeDateFilterInput,
        {
            **_SHEET_1,
            "field_name": "Hidden Date",
            "period_type": "months",
            "range_type": "last",
            "range_n": 3,
        },
        "Hidden Date",
    ),
    (
        tableau_add_sort,
        AddSortInput,
        {**_SHEET_1, "field_name": "Hidden Region"},
        "Hidden Region",
    ),
    (
        tableau_add_sort,
        AddSortInput,
        {
            **_SHEET_1,
            "field_name": "Region",
            "sort_type": "field",
            "sort_by_field": "Secret",
        },
        "Secret",
    ),
    (
        tableau_add_reference_line,
        AddReferenceLineInput,
        {**_SHEET_1, "axis_field": "Secret"},
        "Secret",
    ),
    (
        tableau_set_tooltip,
        SetTooltipInput,
        {**_SHEET_1, "tooltip_lines": [{"segments": [{"text": "<Secret>"}]}]},
        "Secret",
    ),
]
_REFUSED_IDS = [
    "create-worksheet",
    "modify-worksheet",
    "reorder-shelves",
    "combo-chart",
    "encoding",
    "worksheet-filter",
    "relative-date-filter",
    "sort",
    "sort-by-field",
    "reference-line",
    "tooltip",
]


@pytest.mark.parametrize(
    ("tool", "model", "fields", "label"), _REFUSED, ids=_REFUSED_IDS
)
def test_hidden_field_on_a_sheet_is_refused(
    run_tool: RunTool,
    path: Path,
    tool: Any,
    model: Any,
    fields: dict[str, Any],
    label: str,
) -> None:
    before = _snapshot(path)
    with pytest.raises(ToolFailure, match=_hidden(label)):
        run_tool(tool, model, filepath=str(path), **fields)
    assert _snapshot(path) == before


# Tools that read a hidden field without writing it into a sheet
_ALLOWED: list[tuple[Any, Any, dict[str, Any]]] = [
    (
        tableau_add_set,
        AddSetInput,
        {"set_name": "Some", "field_name": "Hidden Region", "members": ["East"]},
    ),
    (
        tableau_add_group,
        AddGroupInput,
        {
            "group_name": "Areas",
            "field_name": "Hidden Region",
            "groups": {"North": ["East"]},
        },
    ),
    (tableau_add_bin, AddBinInput, {"field_name": "Secret", "bin_size": 10}),
    (
        tableau_add_calculated_field,
        AddCalculatedFieldInput,
        {"field_name": "Twice Secret", "formula": "[Secret] * 2"},
    ),
    (
        tableau_add_datasource_filter,
        AddDatasourceFilterInput,
        {"field_name": "Hidden Region", "include_values": ["East"]},
    ),
    (
        tableau_add_action,
        AddActionInput,
        {
            "dashboard_name": "Dash",
            "action_name": "A",
            "action_type": "filter",
            "source_worksheets": ["Sheet 1"],
            "target_worksheets": ["Sheet 2"],
            "field_mappings": {"Hidden Region": "Hidden Region"},
        },
    ),
]
_ALLOWED_IDS = [
    "set",
    "group",
    "bin",
    "calculated-field",
    "datasource-filter",
    "action-mapping",
]


@pytest.mark.parametrize(("tool", "model", "fields"), _ALLOWED, ids=_ALLOWED_IDS)
def test_hidden_field_outside_a_sheet_is_taken(
    run_tool: RunTool,
    path: Path,
    tool: Any,
    model: Any,
    fields: dict[str, Any],
) -> None:
    before = _snapshot(path)
    run_tool(tool, model, filepath=str(path), **fields)
    assert _snapshot(path) != before
