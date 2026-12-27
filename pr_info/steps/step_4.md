# Step 4 — Refuse a hidden field on a sheet

Decision 4; the second Scope item ("using a field on a sheet that is already hidden").

## LLM prompt

Read `pr_info/steps/summary.md` (design point 4) and this file. Implement step 4 only, test
first: write `tests/tools/test_hidden_fields.py` (the part for this step), then the code.
Commit once all checks pass.

## WHERE

`src/tableau_local_mcp/field_lookup.py`: `_check_sheet_fields`.

## WHAT

`_check_sheet_fields(infos)` keeps its signature and also raises `ToolFailure` for a
hidden field.

## HOW

- The refusal goes into `_check_sheet_fields`, before the notes are collected. All tools of
  decision 4 reach it already (through `_add_dependencies`, or directly for tooltips and
  reference lines, since step 3).
- Only `info["column_elem"]` is checked, never the source column a group copies (step 8),
  so a hidden source field doesn't block a group, a set or a bin.
- Not refused, because these never call it: sets, groups, bins, formulas, datasource
  filters, action mappings.

## ALGORITHM

```
for info in infos:
    col = info["column_elem"]
    if col.get("hidden") == "true": raise ToolFailure(message naming the caption)
return the notes, as in step 3
```

## DATA

Message: `"'<caption>' is hidden, and a sheet can't use a hidden field. Unhide it first with tableau_hide_field (hidden=false)."`
`<caption>` is the column's caption, else its name without brackets.

## TESTS

- New `tests/tools/test_hidden_fields.py`: one refusal each for create worksheet, modify
  worksheet, reorder shelves, combo chart, encoding, worksheet filter, relative date
  filter, sort (also when only the sort-by field is hidden), reference line and tooltip.
  The workbook stays unchanged. Not refused: a set, group and bin on a hidden field, a
  calculated field using it, a datasource filter, an action mapping.
- Slow or integration tests: `tests/schema_cases/`.
