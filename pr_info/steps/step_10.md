# Step 10 — Compute using of table calculations in the sheet details

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 10 only: tests first,
then the code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/describe/sheets.py` — `_sheet_settings` (compute-using part)
- `src/tableau_local_mcp/tools/describe_workbook.py` — docstring only
- `tests/describe/test_describe_sheets.py`, `tests/tools/test_sheet_settings.py`,
  `tests/describe/test_describe_markdown_sheets.py`
- `tests/description_snapshot.json` (regenerated)

## WHAT

`_sheet_settings` adds one pair per table calculation the sheet holds a copy of, using
`_compute_using` (step 5), which lives in the same module `describe/sheets.py`.
`describe/sheets.py` never imports `describe/field_parts.py` or
`describe/markdown_sheets.py`: both import from it, so that would be an import cycle.

## ALGORITHM

```
for deps in ws.iterfind(".//datasource-dependencies"):
    ds_name = deps.get("datasource", "")
    for col in deps.iterfind("column"):
        using = _compute_using(col.find("calculation/table-calc"))
        if using:
            pairs.append((f"compute using {ref(f'[{ds_name}].{col.get('name', '')}')}",
                          ", ".join(ref(f) for f in using)))
```

## HOW

A sheet only holds a copy when the field is placed on it, which is what the details
show. Out of scope for this step: quick table calculations that Tableau writes as
`<column-instance>` children with their own `<table-calc>` (e.g. `pcto:` instances);
only `column/calculation/table-calc` is read. An `ordering-type` word without fields (e.g. `Rows`) passes through `ref`
unchanged. Wiring is the one from step 8. Docstring of `tableau_describe_workbook`: add
"compute using".

## DATA

Tool (short form from `_short_ref`): `compute using Calculation_1: Category, Region`;
command (captions): `- compute using Running Total: Category, Region`.

## TESTS

- `tests/describe/test_describe_sheets.py`: a copy with `ordering-field`, one with two
  `<order>` children, one with `ordering-type='Rows'`, one without `<table-calc>` → no pair.
- `tests/tools/test_sheet_settings.py`: `tableau_add_table_calculation` with `addressing`
  (one and two fields), placed on a sheet → read back with `tableau_describe_workbook`
  `name`; a sheet without table calculations → details as today.
- `tests/describe/test_describe_markdown_sheets.py`: the command line.
- Regenerate `tests/description_snapshot.json`, tool list under `TOOL_LIST_LIMIT`. The
  1,544-character budget is shared across epic #195; if the added words don't fit, stop
  and ask the owner instead of raising the limit.
- Slow / integration: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
