# Step 8 — Readers: sheet background and hidden grid lines

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_8.md`)
for issue #191 (decision 9, final-round decision 9). Write the tests first, then the
code. The palette reader was done in step 3; `_hidden_gridlines` exists since step 5.

## WHERE

- `src/tableau_local_mcp/worksheet_view.py` (`_analyze_worksheet`, `_detail_block`)
- `src/tableau_local_mcp/describe/markdown_sheets.py` (`_worksheet_section`)

## WHAT

`_analyze_worksheet` adds or changes these keys of its dict:

- `worksheet_formatting`: formats of the `worksheet` rule **without** `background-color`
  (Tableau ignores it there), then `background-color=<value>` from the `table` rule only
  (`table` also holds `band-size`, which is not read), then the `cell-…` entries as today.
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
bg = table background-color format in style-rule element='table'
```

## DATA

- Detail block: `grid lines: horizontal hidden`, `formatting: font-family=Inter, background-color=#0B0D17`.
- Markdown: `- grid lines: hidden`.

## TESTS

- `tests/test_worksheet_view.py`: `gridlines` for unscoped, `rows`, `cols`, none; a
  `table` background is read; a `worksheet` background is not; `band-size` in `table`
  is not shown.
- `tests/tools/test_describe_workbook_visuals.py`: after `tableau_set_axis` with
  `hide_gridlines` (whole sheet and one field) the details show the grid line line;
  after `tableau_set_worksheet_format` with `background_color` the details show it.
- `tests/describe/test_describe_markdown.py`: the `- grid lines: …` line.
- Slow/integration tests exercising this step: none.
