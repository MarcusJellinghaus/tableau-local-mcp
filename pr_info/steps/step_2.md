# Step 2: describe_workbook names dashboards, stories and calculated fields

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_2.md`, then implement step 2 only.
> Write the tests first, then the code. Keep it minimal and leave the project's checks and
> tests passing.

## WHERE

- `src/tableau_local_mcp/tools/describe_workbook.py`
- `README.md`, `docs/workbook-structure.md`
- `tests/tools/test_describe_sheet_places.py`

## WHAT

```python
def _shown_sheets(root: etree._Element, db: etree._Element) -> list[str]
def _board_lines(root: etree._Element, name: str) -> list[str]
def _calculated_lines(
    root: etree._Element,
    ws: etree._Element,
    info: dict[str, Any],
    instances: dict[tuple[str, str], tuple[str, str]],
) -> list[str]
```

## HOW

- `_shown_sheets` is taken out of `_dashboard_line` (story: `captured-sheet` of its story
  points; else `_dashboard_sheets`); both callers use it. So a story is named only when one
  of its points shows the sheet directly.
- `_details` adds `_board_lines` and `_calculated_lines` to each worksheet block, also for a
  sheet without a view (dashboards only there).
- Imports: `_chains`, `_field_names`, `_resolve_chain` (`field_reading`); `_measure_values`
  (`field_uses`); `_is_calculated_field` (`formula_fields`); `_encodings`
  (`worksheet_view`); `_wrap` (`reply_stop`).
- Calculated fields come only from: `rows_shelf`, `cols_shelf`, `pages_shelf`,
  `_encodings(info)`, filter columns, sort `column` and `using`, shelf sorts, and
  `_measure_values`. Never from `datasource-dependencies`.
- Shelf sorts are not in `_SORT_TAGS` and so not in `info["sorts"]`: read
  `measure-to-sort-by` and `dimension-to-sort` of
  `ws.findall("./table/view/shelf-sorts/shelf-sort-v2")`.
- Skip the `Parameters` datasource: parameters have a calculation too. Bins and groups are
  excluded by `_is_calculated_field`.
- `docs/workbook-structure.md`: remove the whole "Reading" bullet under "What has no tool
  yet". In "Find and read" add that formulas come from `list_fields(field_name?)`.
- Docstring and `README.md`: name the new lines. Regenerate the description snapshot.

## ALGORITHM

```
_board_lines:      split the boards that show the sheet into dashboards and stories
                   _wrap("dashboards", d) or ["dashboards: none"]; _wrap("stories", s) if s
_calculated_lines: chains = shelves + encodings + filters + sorts + shelf sorts
                   hits = [_resolve_chain(...) for chains and measure values]
                   keep direct columns of a datasource that _is_calculated_field, each once
                   _wrap("calculated fields", labels); append the formula hint to the last line
```

## DATA

```
dashboards (2): Overview, Detail
stories (1): Story 1
calculated fields (2): Ratio (Calculation_Ratio), Double (Calculation_Double); formula: list_fields with field_name
```

A label is `Caption (InternalName)`; only the name when there is no caption or both are
equal. No calculated field: no line. No dashboard: `dashboards: none`.

## TESTS

- A sheet on no, one and two dashboards.
- A story (`type='storyboard'`) whose point shows the sheet; one whose point shows a
  dashboard holding the sheet (not named).
- A calculated field on a shelf, a mark, a filter, a sort and behind Measure Values is
  marked; a formula table calculation too.
- A calculated field used only by a shelf sort (`measure-to-sort-by` of a
  `shelf-sort-v2`) is marked as directly placed.
- Not marked: a normal field, a parameter, a bin, a group, a field used only inside another
  formula, and a calculated field left only in `datasource-dependencies`. The sheet for
  these has no Measure Values.

Use `write_twb` with prepared XML. Update existing exact-reply tests of worksheet details.

Slow or integration tests: `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`,
`tests/test_workbook_structure.py`.
