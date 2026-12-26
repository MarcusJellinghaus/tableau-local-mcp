# Step 10: Measures behind Multiple Values in tableau_analyze_visuals

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 10 only: in
`src/tableau_local_mcp/tools/analysis_visuals.py`, add the measures behind
`[Multiple Values]` wherever the reply shows it: encoding entries, Rows and Columns.
Nothing else in the reply changes. Write the tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/tools/analysis_visuals.py`
- `tests/tools/test_analysis_visuals.py`

## WHAT

- `_analyze_worksheet(ws)` sets `info["measure_values"]: list[str]` from
  `_measure_values(root, ws)` and `_instance_label`, with `root = ws.getroottree().getroot()`.
- `_format_visual_analysis`: an encoding entry that ends with `[Multiple Values]` is
  followed by ` (SUM(Amount), row count)`. So is a Rows or Columns line whose shelf
  contains `[Multiple Values]`, also in a longer shelf expression.

## HOW

Import `_measure_values`, `_instance_label` from `tableau_local_mcp.field_uses`.

## ALGORITHM

```
labels = [_instance_label(root, ds, inst) for ds, inst in _measure_values(root, ws)]
if labels: info["measure_values"] = labels
one helper for the encoding entries, the Rows line and the Columns line:
    text = f"`{shown}`"
    if labels and "[Multiple Values]" in shown: text += f" ({', '.join(labels)})"
```

## DATA

- Encoding line, e.g. ``- **text:** `[federated.x].[Multiple Values]` (SUM(Amount), row count)``.
- Shelf line, e.g. ``**Rows:** `[federated.x].[Multiple Values]` (SUM(Amount), row count)``.

## TESTS

`tests/tools/test_analysis_visuals.py`:

- The sample (`sample` fixture): "Sheet 1" shows `(SUM(Amount), row count)`.
- A sheet with a Measure Names filter listing one measure shows only that one.
- `[Multiple Values]` on rows, and on cols: that line lists the measures, the line of the
  other shelf doesn't.
- A sheet without Measure Values is unchanged.

Slow or integration tests: none.
