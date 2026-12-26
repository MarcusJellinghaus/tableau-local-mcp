# Step 4: `tableau_add_calculated_field` resolves its formula

## LLM prompt

> Read `pr_info/steps/summary.md` and issue #97 (sections "What happens", "Replies",
> "Tests"). Implement step 4 as described in `pr_info/steps/step_4.md`: tests first, then the
> tool change. One commit.

## WHERE

- Modify: `src/tableau_local_mcp/tools/calc_fields.py`
- New: `tests/tools/test_calc_field_formulas.py`
- Modify if needed: existing tests whose `tableau_add_calculated_field` formulas use fields that
  don't exist in their workbook

## WHAT

`tableau_add_calculated_field(params)` keeps its signature, model and description.

## HOW

- Import `_prepare_new_field` from `formula_fields`; drop the own duplicate loop and the
  `_sanitize_field_name` call.
- `_check_formula(params.formula)` stays the first line, before the workbook is read.

## ALGORITHM

```
_check_formula(params.formula)
tree = _parse_workbook_for_edit(...); ds, ds_caption = _find_datasource(...)
new = _prepare_new_field(tree.getroot(), ds, ds_caption, params.field_name, params.formula)
insert the column as today with new.caption, new.internal_name, new.formula
_store_workbook(...); reply
```

## DATA

The reply keeps today's form. `Name`, `Internal` and `Formula` show the stored values; each
warning adds a line `- **Warning:** <text>`.

## TESTS

- `tests/tools/test_calc_field_formulas.py` (new), on a copy of the sample (`sample` fixture
  from `tests/tools/conftest.py`), comparing exact formulas and names:
  - "Amount incl. VAT" = `[Amount] * 1.19`, then "Large order" = `IF [Amount incl. VAT] > 1000 …`
    → `IF [Calculation_Amount_incl__VAT] > 1000 …`
  - `[Revenue] * 2` → error naming `[Revenue]`, workbook unchanged
  - `SUM([Amount` → unclosed-bracket error, workbook unchanged
  - "Größe" then "Grüße", and "A+B" then "A-B" → different internal names
  - the name of an existing set is refused
  - a field name inside a string and a comment stays unchanged
  - a parameter (`[Parameters].[…]`) and a field of a second datasource (edit the copy with
    the `sample` fixture's replacements)
  - `[Number of Records]` → error suggesting `COUNT([demo.csv])`
  - a datasource with no physical fields (hand-written workbook): an unknown reference is
    written as given, and the reply contains the `- **Warning:** <text>` line
  - the saved file passes `check_workbook` (`tests/workbook_check.py`)
  - duplicate captions and clashes with sets are checked directly, not by `check_workbook`
- Then the full test suite; fix tests whose formulas name fields that don't exist.
- Slow / integration tests: none.
