# Step 12: combo chart

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 12 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_combo.py` (`tableau_create_combo_chart`)
- `src/tableau_local_mcp/tools/analysis_visuals.py` (dual-axis reader)
- Tests: `tests/schema_cases/cases_marks.py`, `tests/tools/test_worksheets_combo.py` (new),
  `tests/tools/test_analysis_visuals.py`

## WHAT

The worksheet is built with the step 1 helpers, like `tableau_create_worksheet`:

```xml
<worksheet name='Combo'>
  <table>
    <view><datasources>…</datasources><datasource-dependencies>…</datasource-dependencies><aggregation value='true'/></view>
    <style><style-rule element='axis'>
      <encoding attr='space' class='0' field='[ds].[sum:Profit:qk]' field-type='quantitative' fold='true' scope='rows' synchronized='true' type='space'/>
    </style-rule></style>
    <panes>
      <pane selection-relaxation-option='selection-relaxation-allow'><view><breakdown value='auto'/></view><mark class='Automatic'/></pane>
      <pane id='1' selection-relaxation-option='selection-relaxation-allow' y-axis-name='[ds].[sum:Sales:qk]'><view>…</view><mark class='Bar'/><style><style-rule element='mark'><format attr='mark-color' value='#…'/></style-rule></style></pane>
      <pane id='2' … y-axis-name='[ds].[sum:Profit:qk]'>…<mark class='Line'/>…</pane>
    </panes>
    <rows>([ds].[sum:Sales:qk] + [ds].[sum:Profit:qk])</rows>
    <cols>[ds].[none:Order Date:ok]</cols>
  </table>
  <simple-id uuid='{…}'/>
</worksheet>
```

## HOW

- Resolve dimensions and both measures with `_resolve_field_full` before building anything;
  check `measure_1_mark` / `measure_2_mark` with `_mark_class` and the colours with
  `_check_color` (`dashboard_xml`). Failures → `Error`.
- Dependencies: `_add_dependencies(view, ds, infos)`; `<aggregation value='true'/>` last in view.
- `cols`: `_build_shelf([dim refs])` (or no text); `rows`: `f"({m1} + {m2})"` of the
  qualified refs.
- Pane `<style>` only when that measure has a colour (`<style>` is last in pane order).
- `synchronize_axes=False` leaves out `synchronized`; `fold='true'` always (dual axis).
- `<worksheets>` via `_insert_in_order(root, "worksheets", _WORKBOOK_ORDER)` when missing;
  window via `_worksheet_window(root, name, hidden=False)`; `<simple-id uuid=_new_uuid()>`.
- No `<viewpoints>` (that is the dashboard-window form) and no `<worksheet><style>`.

`tableau_analyze_visuals`: `dual_axis` only when the table style has
`style-rule[@element='axis']/encoding[@attr='space'][@fold='true']`; more than one pane
without it is reported as "Multiple panes (separate axes)".

## ALGORITHM

```
resolve dims, m1, m2; check marks and colours
ws = SubElement(worksheets, "worksheet", name=…); table, view = …
_add_dependencies(view, ds, [*dims, m1, m2]); SubElement(view, "aggregation", value="true")
axis rule: _table_style_rule(table, "axis") + space encoding of m2
panes: default pane + one per measure (id, y-axis-name, mark class, optional style)
rows / cols text; simple-id; _worksheet_window(root, name, hidden=False)
```

## DATA

Reply as today.

## Size

`analysis_visuals.py` is at risk (summary, "600-line limit"). If the dual-axis reader would
push it past 600, the reader goes as a helper (e.g. `_is_dual_axis(table)`) into
`worksheet_xml.py`, as in step 10, and the step says so. `worksheets_combo.py` is small.

## TESTS

- Cases: combo with dimensions `['Order Date']`, Amount (Bar, `#4e79a7`) and Profit Ratio
  (Line), synchronized; and with `synchronize_axes=False` (xpath on `@fold='true'`).
- `test_worksheets_combo.py`: rows text is `([federated.sales].[sum:Amount:qk] +
  [federated.sales].[usr:Calculation_1:qk])`; unknown mark → `Error`; colour `red` → `Error`.
- `test_analysis_visuals.py`: the combo chart is a dual axis; a sheet with two panes and no
  `fold` is not.
- `tests/test_failed_calls.py` case `combo_chart` still passes.
- Slow / integration tests: none.
