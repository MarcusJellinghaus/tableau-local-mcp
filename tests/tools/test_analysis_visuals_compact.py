"""tableau_analyze_visuals: overview lines, details in short form, identifiers that work."""

import re
from collections.abc import Callable
from pathlib import Path

from two_datasources import TWO_DATASOURCES_TWB

from tableau_local_mcp.tools.analysis_visuals import (
    AnalyzeVisualsInput,
    tableau_analyze_visuals,
)
from tableau_local_mcp.tools.annotations import (
    AddReferenceLineInput,
    RemoveReferenceLineInput,
    tableau_add_reference_line,
    tableau_remove_reference_line,
)
from tableau_local_mcp.tools.worksheets_modify import (
    ReorderShelvesInput,
    tableau_reorder_shelves,
)

_DS = "federated.a"

_DEPS = f"""
          <datasource-dependencies datasource='{_DS}'>
            <column-instance column='[Sales]' derivation='Sum' name='[sum:Sales:qk]' pivot='key' type='quantitative' />
            <column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal' />
            <column-instance column='[Category]' derivation='None' name='[none:Category:nk]' pivot='key' type='nominal' />
          </datasource-dependencies>"""


def _sheet(name: str, rows: str, cols: str, view: str = "") -> str:
    return f"""
    <worksheet name='{name}'>
      <table>
        <view>
          <datasources><datasource caption='Orders' name='{_DS}' /></datasources>{_DEPS}{view}
        </view>
        <rows>{rows}</rows>
        <cols>{cols}</cols>
      </table>
    </worksheet>"""


_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Sales' datatype='real' name='[Sales]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Category' datatype='string' name='[Category]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <actions>
    <action caption='Filter' name='[Action1]'>
      <activation auto-clear='true' type='on-select' />
      <source dashboard='D' type='sheet' worksheet='Sheet 1' />
      <command command='tsc:tsl-filter'><param name='target' value='D' /></command>
    </action>
    <action caption='Highlight' name='[Action2]'>
      <activation type='on-select' />
      <source dashboard='D' type='sheet' worksheet='Sheet 1' />
      <command command='tsc:brush'><param name='target' value='D' /></command>
    </action>
  </actions>
  <worksheets>{
    _sheet(
        "Sheet 1",
        f"[{_DS}].[none:Region:nk]",
        f"[{_DS}].[sum:Sales:qk]",
        f"<filter class='categorical' column='[{_DS}].[none:Category:nk]' />",
    )
}{_sheet("Sheet 2", "", f"[{_DS}].[none:Region:nk]")}
  </worksheets>
  <dashboards>
    <dashboard name='D'>
      <size maxheight='900' maxwidth='1200' minheight='900' minwidth='1200' />
      <zones>
        <zone h='100000' id='3' name='Sheet 1' type-v2='visual' w='100000' x='0' y='0' />
      </zones>
    </dashboard>
    <dashboard name='Story 1' type='storyboard'>
      <zones>
        <zone h='100000' id='1' type-v2='flipboard' w='100000' x='0' y='0'>
          <flipboard active-id='1'>
            <story-points>
              <story-point captured-sheet='Sheet 1' id='1'>
                <worksheet name='Story Sheet' />
                <dashboard name='Story Dash' />
              </story-point>
            </story-points>
          </flipboard>
        </zone>
      </zones>
    </dashboard>
  </dashboards>
</workbook>
"""

_D_BLOCK = (
    "D 1200×900, zones id kind name x,y w×h (100000 = full width/height):\n"
    "3 worksheet Sheet 1 0,0 100000×100000"
)


def _analyze(run_tool: Callable[..., str], path: Path, **names: str) -> str:
    return run_tool(
        tableau_analyze_visuals, AnalyzeVisualsInput, filepath=str(path), **names
    )


def _value(reply: str, label: str) -> str:
    """Return the value of the ``label: value`` line of a detail block."""
    return next(
        line.split(": ", 1)[1]
        for line in reply.splitlines()
        if line.startswith(f"{label}: ")
    )


def test_overview_names_sheets_and_dashboards_and_counts_actions(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _analyze(run_tool, write_twb(_TWB))

    assert reply == "\n".join(
        [
            "Sheet 1: Region × SUM(Sales); automatic; filters Category",
            "Sheet 2: Region; automatic",
            "",
            "D 1200×900, 1 zones, 1 sheets",
            "Story 1 (story) automatic, 1 zones, 0 sheets",
            "",
            "2 actions: see tableau_list_actions",
        ]
    ), reply


def test_overview_leaves_out_the_copies_nested_in_a_story(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _analyze(run_tool, write_twb(_TWB))

    assert "Story Sheet" not in reply, reply
    assert "Story Dash" not in reply


def test_worksheet_name_gives_short_form_and_reference_line_id(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    added = run_tool(
        tableau_add_reference_line,
        AddReferenceLineInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        axis_field="Amount",
    )
    assert added.startswith("Added refline"), added

    lines = _analyze(run_tool, path, worksheet_name="Sheet 1").splitlines()

    assert lines[0].startswith("Sheet 1 (datasource "), lines
    assert "rows: none:Region:nk" in lines
    assert "columns: sum:Amount:qk" in lines
    assert (
        "reference lines: refline0 on sum:Amount:qk, label automatic, value average"
        in lines
    )
    assert not any(line.startswith(("#", "**", "-")) for line in lines), lines


def test_details_of_a_blended_sheet_name_both_datasources(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _analyze(run_tool, write_twb(TWO_DATASOURCES_TWB), worksheet_name="Blend")

    assert reply.splitlines()[0] == "Blend (datasources Sales, Plan)", reply


def test_rows_value_works_in_reorder_shelves(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    before = _analyze(run_tool, path, worksheet_name="Sheet 1")

    moved = run_tool(
        tableau_reorder_shelves,
        ReorderShelvesInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        rows=[_value(before, "columns")],
        cols=[_value(before, "rows")],
    )

    assert moved.startswith("Reordered shelves"), moved
    after = _analyze(run_tool, path, worksheet_name="Sheet 1")
    assert _value(after, "rows") == _value(before, "columns"), after
    assert _value(after, "columns") == _value(before, "rows"), after


def test_long_forms_work_in_reorder_shelves(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    table_calc = f"[{_DS}].[pcto:sum:Amount:qk]"
    twb = TWO_DATASOURCES_TWB.replace(
        f"<rows>[{_DS}].[sum:Amount:qk]</rows>", f"<rows>{table_calc}</rows>", 1
    )
    path = write_twb(twb)
    sheet_rows = _value(_analyze(run_tool, path, worksheet_name="Sheet 1"), "rows")
    blend_rows = _value(_analyze(run_tool, path, worksheet_name="Blend"), "rows")
    assert sheet_rows == table_calc
    other = blend_rows.strip("()").split(" / ")[1]
    assert other == "[federated.b].[sum:Amount:qk]", blend_rows

    for sheet, field in (("Sheet 1", sheet_rows), ("Blend", other)):
        moved = run_tool(
            tableau_reorder_shelves,
            ReorderShelvesInput,
            filepath=str(path),
            worksheet_name=sheet,
            cols=[field],
        )
        assert moved.startswith("Reordered shelves"), moved
        after = _analyze(run_tool, path, worksheet_name=sheet)
        assert _value(after, "columns") == field, after


def test_reference_line_id_removes_the_line(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    for formula in ("average", "median"):
        run_tool(
            tableau_add_reference_line,
            AddReferenceLineInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            axis_field="Amount",
            formula=formula,
        )
    before = _value(
        _analyze(run_tool, path, worksheet_name="Sheet 1"), "reference lines"
    )
    second = before.split("; ")[1].split(" ", 1)[0]

    removed = run_tool(
        tableau_remove_reference_line,
        RemoveReferenceLineInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        refline_id=second,
    )

    assert removed.startswith("Removed 1 reference line"), removed
    after = _value(
        _analyze(run_tool, path, worksheet_name="Sheet 1"), "reference lines"
    )
    assert after == before.split("; ")[0], after


def test_dashboard_name_gives_the_zone_block(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _analyze(run_tool, write_twb(_TWB), dashboard_name="D")

    assert reply == _D_BLOCK, reply


def test_both_names_give_the_sheet_details_and_the_zone_block(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _analyze(
        run_tool, write_twb(_TWB), worksheet_name="Sheet 2", dashboard_name="D"
    )

    details, zones = reply.split("\n\n")
    assert details.splitlines() == [
        "Sheet 2 (datasource Orders)",
        "columns: none:Region:nk",
        "marks: automatic",
    ], reply
    assert zones == _D_BLOCK
    assert "Story" not in reply
    assert "actions" not in reply


def test_many_worksheets_stop_after_a_complete_line(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    sheets = "".join(
        f"<worksheet name='Sheet {i}'><table><rows /><cols /></table></worksheet>"
        for i in range(950)
    )
    twb = (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'>"
        f"<worksheets>{sheets}</worksheets></workbook>\n"
    )

    lines = _analyze(run_tool, write_twb(twb)).splitlines()

    assert re.fullmatch(
        r"\d+ of 950 shown, filter by worksheet_name or dashboard_name", lines[-1]
    ), lines[-1]
    shown = int(lines[-1].split()[0])
    assert lines[:-1] == [f"Sheet {i}: automatic" for i in range(shown)]


def test_many_worksheets_leave_the_dashboards_and_actions_shown(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    sheets = "".join(
        f"<worksheet name='Sheet {i}'><table><rows /><cols /></table></worksheet>"
        for i in range(950)
    )
    twb = _TWB.replace("<worksheets>", f"<worksheets>{sheets}", 1)

    lines = _analyze(run_tool, write_twb(twb)).splitlines()

    match = re.fullmatch(
        r"(\d+) of 954 shown, filter by worksheet_name or dashboard_name", lines[-1]
    )
    assert match, lines[-1]
    assert lines[-5:-1] == [
        "D 1200×900, 1 zones, 1 sheets",
        "Story 1 (story) automatic, 1 zones, 0 sheets",
        "",
        "2 actions: see tableau_list_actions",
    ], lines[-6:]
    sheet_lines = lines[:-6]
    assert lines[-6] == ""
    assert sheet_lines == [f"Sheet {i}: automatic" for i in range(len(sheet_lines))]
    assert int(match.group(1)) == len(sheet_lines) + 2
