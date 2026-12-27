# Step 8 — Reader: hidden grid lines

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_8.md`)
for issue #191 (decision 9, final-round decision 9). Write the tests first, then the
code. The palette reader was done in step 3, the sheet background reader in step 4;
`_hidden_gridlines` exists since step 5.

## WHERE

- `src/tableau_local_mcp/worksheet_view.py` (`_analyze_worksheet`, `_detail_block`)
- `src/tableau_local_mcp/describe/markdown_sheets.py` (`_worksheet_section`)

## WHAT

`_analyze_worksheet` adds this key to its dict:

- `gridlines`: `"all"`, `"rows"` or `"cols"` from `_hidden_gridlines(table)`; absent when
  nothing is hidden.

## HOW

- `_detail_block`: one line `grid lines: hidden` (all), `grid lines: horizontal hidden`
  (rows) or `grid lines: vertical hidden` (cols), after the `formatting:` line.
- `_worksheet_section`: the same text as `- grid lines: …`, after `- formatting: …`.
- `tableau_remove_encoding` already finds `wedge-size` (step 1); nothing to do here.

## ALGORITHM

```
hidden = _hidden_gridlines(table)
if hidden == {"rows", "cols"}: info["gridlines"] = "all"
elif hidden: info["gridlines"] = next(iter(hidden))
```

## DATA

- Detail block: `grid lines: horizontal hidden`.
- Markdown: `- grid lines: hidden`.

## TESTS

- `tests/test_worksheet_view.py`: `gridlines` for unscoped, `rows`, `cols`, none.
- `tests/tools/test_describe_workbook_visuals.py`: after `tableau_set_axis` with
  `hide_gridlines` (whole sheet and one field) the details show the grid line line.
- `tests/describe/test_describe_markdown.py`: the `- grid lines: …` line.
- Slow/integration tests exercising this step: none.
