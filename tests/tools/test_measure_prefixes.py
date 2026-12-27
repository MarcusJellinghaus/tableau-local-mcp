"""A measure is written with the prefix Tableau needs, wherever a tool writes it.

An aggregated calculation gets ``usr:``, any other number ``sum:``, any other measure
``ctd:``. A given prefix that doesn't fit is corrected and the reply says so.
"""

from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.actions import AddActionInput, tableau_add_action
from tableau_local_mcp.tools.annotations import (
    AddReferenceLineInput,
    tableau_add_reference_line,
)
from tableau_local_mcp.tools.encodings import AddEncodingInput, tableau_add_encoding
from tableau_local_mcp.tools.field_properties import (
    SetFieldPropertiesInput,
    tableau_set_field_properties,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    RemoveWorksheetFilterInput,
    tableau_add_worksheet_filter,
    tableau_remove_worksheet_filter,
)
from tableau_local_mcp.tools.sets import (
    AddSetInput,
    ModifySetInput,
    tableau_add_set,
    tableau_modify_set,
)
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
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]

_DS = "[federated.m]."
# Row-level number, aggregated number, row-level text, aggregated through a reference
_NET = f"{_DS}[sum:Calculation_1:qk]"
_RATIO = f"{_DS}[usr:Calculation_2:qk]"
_LABEL = f"{_DS}[ctd:Calculation_3:qk]"
_DOUBLE = f"{_DS}[usr:Calculation_4:qk]"

_SHEET = """
    <worksheet name='{name}'>
      <table>
        <view>
          <datasources>
            <datasource caption='Shop' name='federated.m' />
          </datasources>
          <datasource-dependencies datasource='federated.m'>
            <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
            <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
            <column-instance column='[Amount]' derivation='Sum' name='[sum:Amount:qk]' pivot='key' type='quantitative' />
            <column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal' />
          </datasource-dependencies>{filters}
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-disallow'>
            <view><breakdown value='auto' /></view>
            <mark class='Automatic' />
          </pane>
        </panes>
        <rows>[federated.m].[sum:Amount:qk]</rows>
        <cols>[federated.m].[none:Region:nk]</cols>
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
    <datasource caption='Shop' inline='true' name='federated.m' version='26.3'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Code' datatype='string' name='[Code]' role='dimension' type='nominal' />
      <column caption='Net Amount' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Amount] * 0.9 // SUM() in a comment' />
      </column>
      <column caption='Profit Ratio' datatype='real' name='[Calculation_2]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='SUM([Amount]) / 2' />
      </column>
      <column caption='Label' datatype='string' name='[Calculation_3]' role='measure' type='nominal'>
        <calculation class='tableau' formula='[Region] + &quot;!&quot;' />
      </column>
      <column caption='Double Ratio' datatype='real' name='[Calculation_4]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Calculation_2] * 2' />
      </column>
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


def _xml(filters: str = "") -> str:
    """The workbook; ``filters`` goes into the view of Sheet 1."""
    return _WORKBOOK.format(
        sheet_1=_SHEET.format(name="Sheet 1", number=1, filters=filters),
        sheet_2=_SHEET.format(name="Sheet 2", number=2, filters=""),
        window_1=_WINDOW.format(name="Sheet 1", number=1),
        window_2=_WINDOW.format(name="Sheet 2", number=2),
    )


@pytest.fixture
def path(write_twb: Callable[[str], Path]) -> Path:
    return write_twb(_xml())


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _sheet(path: Path, name: str) -> etree._Element:
    return next(w for w in _root(path).iter("worksheet") if w.get("name") == name)


def _instances(ws: etree._Element) -> set[str]:
    return {str(ci.get("name")) for ci in ws.iter("column-instance")}


def _create(run_tool: RunTool, path: Path, **fields: object) -> str:
    return run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="New",
        **fields,
    )


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("Net Amount", _NET),
        ("Profit Ratio", _RATIO),
        ("Label", _LABEL),
        ("Double Ratio", _DOUBLE),
    ],
    ids=["row-level", "aggregated", "text-calculation", "aggregated-by-reference"],
)
def test_create_worksheet_measure_prefix(
    run_tool: RunTool, path: Path, field: str, expected: str
) -> None:
    reply = _create(run_tool, path, rows=[field])
    ws = _sheet(path, "New")
    assert ws.findtext("table/rows") == expected
    assert expected.removeprefix(_DS) in _instances(ws)
    assert "Wrote" not in reply


def test_create_worksheet_raw_text_measure_gets_count_distinct(
    run_tool: RunTool, path: Path
) -> None:
    run_tool(
        tableau_set_field_properties,
        SetFieldPropertiesInput,
        filepath=str(path),
        field_name="Code",
        role="measure",
    )
    _create(run_tool, path, rows=["Code"])
    assert _sheet(path, "New").findtext("table/rows") == f"{_DS}[ctd:Code:qk]"


def test_measure_filter_members_use_sum(run_tool: RunTool, path: Path) -> None:
    """WS-10: a row-level calculation in the Measure Names grid is summed."""
    _create(run_tool, path, measure_filter=["Net Amount"])
    member = _sheet(path, "New").find(".//groupfilter[@function='member']")
    assert member is not None
    assert member.get("member") == f'"{_NET}"'


@pytest.mark.parametrize(
    ("typed", "written", "note"),
    [
        (
            "usr:Net Amount:qk",
            _NET,
            "Wrote sum:Calculation_1:qk, not usr:Calculation_1:qk: "
            "'Net Amount' is calculated per row.",
        ),
        (
            "sum:Profit Ratio:qk",
            _RATIO,
            "Wrote usr:Calculation_2:qk, not sum:Calculation_2:qk: "
            "'Profit Ratio' is already aggregated.",
        ),
    ],
)
def test_typed_prefix_is_corrected_with_a_note(
    run_tool: RunTool, path: Path, typed: str, written: str, note: str
) -> None:
    reply = _create(run_tool, path, rows=[typed])
    assert _sheet(path, "New").findtext("table/rows") == written
    assert reply == f"Created worksheet 'New'. {note}"


def test_modify_worksheet_sums_row_level(run_tool: RunTool, path: Path) -> None:
    run_tool(
        tableau_modify_worksheet,
        ModifyWorksheetInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        add_rows=["Net Amount"],
        clear_rows=True,
    )
    ws = _sheet(path, "Sheet 1")
    assert ws.findtext("table/rows") == _NET
    assert _NET.removeprefix(_DS) in _instances(ws)


def test_reorder_shelves_sums_row_level_and_notes_correction(
    run_tool: RunTool, path: Path
) -> None:
    reply = run_tool(
        tableau_reorder_shelves,
        ReorderShelvesInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        rows=["Net Amount", "usr:Net Amount:qk"],
    )
    ws = _sheet(path, "Sheet 1")
    assert ws.findtext("table/rows") == f"({_NET} / {_NET})"
    assert reply.count("Wrote sum:Calculation_1:qk") == 1


def test_combo_chart_sums_row_level(run_tool: RunTool, path: Path) -> None:
    run_tool(
        tableau_create_combo_chart,
        CreateComboChartInput,
        filepath=str(path),
        worksheet_name="New",
        dimensions=["Region"],
        measure_1="Net Amount",
        measure_2="Amount",
    )
    pane = _sheet(path, "New").find(".//pane[@id='1']")
    assert pane is not None
    assert pane.get("y-axis-name") == _NET


def test_range_filter_sums_row_level(run_tool: RunTool, path: Path) -> None:
    run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Net Amount",
        filter_type="quantitative",
        mode="range",
        min_value="1",
        max_value="5",
    )
    filt = _sheet(path, "Sheet 1").find("table/view/filter")
    assert filt is not None
    assert filt.get("column") == _NET


def test_reference_line_sums_row_level_and_notes_correction(
    run_tool: RunTool, path: Path
) -> None:
    reply = run_tool(
        tableau_add_reference_line,
        AddReferenceLineInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        axis_field="usr:Net Amount:qk",
    )
    line = _sheet(path, "Sheet 1").find(".//reference-line")
    assert line is not None
    assert line.get("axis-column") == _NET
    assert "Wrote sum:Calculation_1:qk, not usr:Calculation_1:qk" in reply


def test_tooltip_sums_row_level_and_notes_correction_once(
    run_tool: RunTool, path: Path
) -> None:
    reply = run_tool(
        tableau_set_tooltip,
        SetTooltipInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        tooltip_lines=[
            {"segments": [{"text": "<Net Amount>"}]},
            {"segments": [{"text": "<usr:Net Amount:qk> <usr:Net Amount:qk>"}]},
        ],
    )
    runs = [r.text for r in _sheet(path, "Sheet 1").iter("run")]
    assert f"<{_NET}>" in runs
    assert f"<{_NET}> <{_NET}>" in runs
    assert reply.count("Wrote sum:Calculation_1:qk") == 1


def test_action_mapping_sums_row_level(run_tool: RunTool, path: Path) -> None:
    run_tool(
        tableau_add_action,
        AddActionInput,
        filepath=str(path),
        dashboard_name="Dash",
        action_name="A",
        action_type="filter",
        source_worksheets=["Sheet 1"],
        target_worksheets=["Sheet 2"],
        field_mappings={"Net Amount": "Net Amount"},
    )
    link = _root(path).find("actions/action/link")
    assert link is not None
    assert quote(_NET, safe="") in str(link.get("expression"))


def _encode(run_tool: RunTool, path: Path, **fields: object) -> str:
    return run_tool(
        tableau_add_encoding,
        AddEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        encoding_type="color",
        field_name="Profit Ratio",
        **fields,
    )


def _color(path: Path) -> str:
    color = _sheet(path, "Sheet 1").find(".//encodings/color")
    assert color is not None
    return str(color.get("column"))


def test_encoding_aggregation_on_aggregated_field_is_ignored_with_note(
    run_tool: RunTool, path: Path
) -> None:
    reply = _encode(run_tool, path, aggregation="sum")
    assert _color(path) == _RATIO
    assert "Wrote usr:Calculation_2:qk, not sum:Calculation_2:qk" in reply


def test_encoding_without_aggregation_keeps_usr_without_note(
    run_tool: RunTool, path: Path
) -> None:
    reply = _encode(run_tool, path)
    assert _color(path) == _RATIO
    assert "Wrote" not in reply


def _sort_by_ratio(run_tool: RunTool, path: Path, **fields: object) -> str:
    return run_tool(
        tableau_add_sort,
        AddSortInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        sort_type="field",
        sort_by_field="Profit Ratio",
        **fields,
    )


def _sort_using(path: Path) -> str:
    sort = _sheet(path, "Sheet 1").find("table/view/computed-sort")
    assert sort is not None
    return str(sort.get("using"))


def test_sort_by_aggregated_field_default_keeps_usr_without_note(
    run_tool: RunTool, path: Path
) -> None:
    """Row 7: the default sort_aggregation doesn't sum an aggregated field."""
    reply = _sort_by_ratio(run_tool, path)
    assert _sort_using(path) == _RATIO
    assert _RATIO.removeprefix(_DS) in _instances(_sheet(path, "Sheet 1"))
    assert "Wrote" not in reply


def test_sort_by_aggregated_field_given_aggregation_notes_it(
    run_tool: RunTool, path: Path
) -> None:
    reply = _sort_by_ratio(run_tool, path, sort_aggregation="avg")
    assert _sort_using(path) == _RATIO
    assert "Wrote usr:Calculation_2:qk, not avg:Calculation_2:qk" in reply


_RANKINGS = [
    ("Net Amount", "SUM([Calculation_1])"),
    ("Profit Ratio", "[Calculation_2]"),
    ("Label", "COUNTD([Calculation_3])"),
]
_RANKING_IDS = ["row-level", "aggregated", "text"]


def _ranking(path: Path) -> str:
    order = _root(path).find(".//group/groupfilter/groupfilter[@function='order']")
    assert order is not None
    return str(order.get("expression"))


@pytest.mark.parametrize(("field", "expression"), _RANKINGS, ids=_RANKING_IDS)
def test_add_top_n_set_ranks_by_aggregated_expression(
    run_tool: RunTool, path: Path, field: str, expression: str
) -> None:
    run_tool(
        tableau_add_set,
        AddSetInput,
        filepath=str(path),
        set_name="Top Regions",
        field_name="Region",
        top_n=2,
        top_by_field=field,
    )
    assert _ranking(path) == expression


@pytest.mark.parametrize(("field", "expression"), _RANKINGS, ids=_RANKING_IDS)
def test_modify_top_n_set_ranks_by_aggregated_expression(
    run_tool: RunTool, path: Path, field: str, expression: str
) -> None:
    run_tool(
        tableau_add_set,
        AddSetInput,
        filepath=str(path),
        set_name="Top Regions",
        field_name="Region",
        top_n=2,
        top_by_field="Amount",
    )
    run_tool(
        tableau_modify_set,
        ModifySetInput,
        filepath=str(path),
        set_name="Top Regions",
        new_top_by_field=field,
    )
    assert _ranking(path) == expression


def test_remove_filter_by_typed_form_finds_old_usr_filter(
    run_tool: RunTool, write_twb: Callable[[str], Path]
) -> None:
    """A filter written as usr: on a row-level field is found by the form as typed."""
    old = f"{_DS}[usr:Calculation_1:qk]"
    filters = (
        f"\n          <filter class='quantitative' column='{old}'"
        " included-values='in-range'><min>1</min></filter>"
    )
    path = write_twb(_xml(filters))
    reply = run_tool(
        tableau_remove_worksheet_filter,
        RemoveWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="usr:Net Amount:qk",
    )
    assert reply.startswith("Removed 1 filter")
    assert _sheet(path, "Sheet 1").find("table/view/filter") is None


@pytest.mark.parametrize(
    ("field", "kept"),
    [("Net Amount", False), ("Profit Ratio", True)],
    ids=["row-level-replaces-usr", "aggregated-keeps-other-filter"],
)
def test_new_filter_replaces_an_old_usr_filter_of_a_row_level_field(
    run_tool: RunTool, write_twb: Callable[[str], Path], field: str, kept: bool
) -> None:
    """An older version wrote usr: for a row-level calculation; the new filter replaces it."""
    old = f"{_DS}[usr:Calculation_1:qk]"
    filters = (
        f"\n          <filter class='quantitative' column='{old}'"
        " included-values='in-range'><min>1</min></filter>"
    )
    path = write_twb(_xml(filters))
    reply = run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name=field,
        filter_type="quantitative",
        mode="range",
        min_value="1",
        max_value="5",
    )
    columns = [
        f.get("column") for f in _sheet(path, "Sheet 1").findall("table/view/filter")
    ]
    new = _NET if field == "Net Amount" else _RATIO
    assert columns == ([old, new] if kept else [new])
    assert reply.startswith("Added" if kept else "Replaced")


@pytest.mark.parametrize(
    ("field", "kept"),
    [("Net Amount", False), ("Profit Ratio", True)],
    ids=["row-level-replaces-usr", "aggregated-keeps-other-sort"],
)
def test_new_sort_replaces_an_old_usr_sort_of_a_row_level_field(
    run_tool: RunTool, write_twb: Callable[[str], Path], field: str, kept: bool
) -> None:
    """An older version wrote usr: for a row-level calculation; the new sort replaces it."""
    old = f"{_DS}[usr:Calculation_1:qk]"
    sort = f"\n          <natural-sort column='{old}' direction='ASC' />"
    path = write_twb(_xml(sort))
    reply = run_tool(
        tableau_add_sort,
        AddSortInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name=field,
    )
    columns = [
        s.get("column")
        for s in _sheet(path, "Sheet 1").findall("table/view/natural-sort")
    ]
    new = _NET if field == "Net Amount" else _RATIO
    assert columns == ([old, new] if kept else [new])
    assert reply.startswith("Added" if kept else "Replaced")
