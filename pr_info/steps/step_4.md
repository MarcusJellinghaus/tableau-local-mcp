# Step 4: the "already exists" message names the new tool for calculated fields

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`) of issue
#116. `tableau_modify_calculated_field` and `_is_calculated_field` exist since step 1. Change the
tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/formula_fields.py`: `_check_new_field_name` (shared by
  `tableau_add_calculated_field` and `tableau_add_table_calculation` through
  `_prepare_new_field`, so one change covers both)
- Tests: `tests/test_formula_fields.py` (581 lines: keep the change within 600),
  `tests/tools/test_calc_field_formulas.py`, `tests/tools/test_table_calc_formulas.py`

## WHAT

`_check_new_field_name(ds, name, ds_caption) -> str` keeps its signature and its blank-name
check.

## HOW

Collect the known fields whose caption or unbracketed internal name equals the name (ignoring
case) instead of `any(...)`; the end of the message depends on whether one of them is a
calculated field (`_is_calculated_field(ds, f.elem)`).

## ALGORITHM

```
used = [f for f in _known_fields(ds) if wanted in (f.caption.lower(), _unbracket(f.name).lower())]
if used:
    hint = ("Use a different name or change its formula with tableau_modify_calculated_field."
            if any(_is_calculated_field(ds, f.elem) for f in used) else "Use a different name.")
    raise ToolFailure(f"A field named '{clean}' already exists in datasource '{ds_caption}'. {hint}")
```

## DATA

- Calculated field: `A field named 'X' already exists in datasource 'Sales'. Use a different
  name or change its formula with tableau_modify_calculated_field.`
- Any other field (raw, set, group, bin, parameter copy excluded as before): `A field named 'X'
  already exists in datasource 'Sales'. Use a different name.`

## TESTS

- `tests/test_formula_fields.py`: `_used(name, calculated: bool)`; each case of
  `test_used_name_is_refused` gets the flag (true for the cases that match a `class='tableau'`
  column of the test's `_SALES`, false for raw fields, sets and groups). Add one bin case
  (`class='bin'`) only if it fits within 600 lines.
- `tests/tools/test_calc_field_formulas.py::test_used_caption_or_set_name_is_refused`:
  parametrize the expected end — the set name is "other", the caption of the added calculated
  field is "calculated".
- `tests/tools/test_table_calc_formulas.py::test_name_of_a_physical_field_is_refused`: the
  "other" text; add a case with the name of an existing calculated field expecting the
  "calculated" text.
- Prefix matches elsewhere (`tests/tools/test_calc_fields.py`,
  `tests/tools/test_field_organization_failures.py`) keep passing unchanged.

Slow or integration tests: none.
