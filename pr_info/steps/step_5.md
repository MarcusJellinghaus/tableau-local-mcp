# Step 5: `tableau_add_table_calculation` follows the same rules

## LLM prompt

> Read `pr_info/steps/summary.md` and issue #97 (sections "More name problems", "Names of new
> fields", "Constraints"). Implement step 5 as described in `pr_info/steps/step_5.md`: tests
> first, then the tool change. One commit.

## WHERE

- Modify: `src/tableau_local_mcp/tools/field_organization.py`
- New: `tests/tools/test_table_calc_formulas.py`
- Modify: `tests/tools/test_field_organization_failures.py` (case `table-calc-used-name`)
- Modify if needed: existing tests affected by the new table-calculation formula resolution
  and naming: `tests/schema_cases/cases_datasource.py` (exact stored formula XPath),
  `tests/tools/test_sample_fields.py`, `tests/tools/test_sample_field_lookups.py`,
  `tests/test_schemas.py`

## WHAT

`tableau_add_table_calculation(params)` keeps its signature, model and description.

## HOW

- Import `_prepare_new_field` from `formula_fields`; drop the caption-only duplicate loop and
  the own `Calculation_TC_…` name.
- `_check_formula(params.formula)` stays the first line.
- Addressing still uses `_find_column_in_ds`, but writes the found column's stored name
  unchanged: `f"[{ds_name}].{c.get('name', '')}"` instead of `strip("[]")`.

## ALGORITHM

```
_check_formula(params.formula)
tree, target_ds, ds_caption as today
new = _prepare_new_field(tree.getroot(), target_ds, ds_caption, params.field_name, params.formula)
resolve addressing as today (all before the insert); refs use the stored names
insert the column with new.caption, new.internal_name, new.formula; table-calc as today
reply adds "**Internal:** `<name>`" and one "**Warning:** …" line per warning
```

## DATA

- "RT" → `[Calculation_RT]` (no clash with calculated field "TC RT" → `[Calculation_TC_RT]`)
- "A B" and "A_B" → `[Calculation_A_B]`, `[Calculation_A_B_2]`
- Addressing `Size [cm]` → `[federated.x].[Size [cm]]]`
- `test_field_organization_failures.py`: `^Field 'Running' already exists.$` becomes
  `^A field named 'Running' already exists in datasource 'Sales'\.`

## TESTS

- `tests/tools/test_table_calc_formulas.py` (new), on a copy of the sample, exact formulas
  and names:
  - `RUNNING_SUM(SUM([Revenue]))` → error, workbook unchanged
  - `RUNNING_SUM(SUM([Amount]))` → stored with the internal name; the reply's `**Internal:**`
    line shows the new field's internal name
  - a datasource with no physical fields (hand-written workbook): an unknown reference is
    written as given, and the reply contains a `**Warning:**` line
  - "A B" / "A_B", "RT" next to "TC RT", "Size [cm]" → unique, schema-valid names
  - name "Amount" (physical field) refused; empty, spaces-only and padded names
  - addressing with a name that holds `]`
  - the saved file passes `check_workbook`
- `tests/tools/test_field_organization_failures.py`: updated message.
- Then the full test suite; fix the existing tests affected by the new formula resolution and
  naming of table calculations: `tests/schema_cases/cases_datasource.py` (exact stored formula
  XPath), `tests/tools/test_sample_fields.py`, `tests/tools/test_sample_field_lookups.py`,
  `tests/test_schemas.py`.
- Slow / integration tests: none.
