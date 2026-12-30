# Step 9 (C2): `compute_using` in `tableau_modify_calculated_field`

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 5
(`modify_calculated_field`) and this file. Implement step 9 only: tests first, then the
code, then make every check pass. One commit.

No tool count change (67).

## WHERE

- `src/tableau_local_mcp/tools/calc_fields.py`: `ModifyCalculatedFieldInput` and the tool

## WHAT

```python
class ModifyCalculatedFieldInput(BaseModel):  # extra="forbid", str_strip_whitespace
    filepath: WorkbookPath
    datasource_name: str | None = None
    field_name: str = Field(..., min_length=1)
    new_formula: str | None = Field(None, min_length=1)   # optional now (see summary)
    new_datatype: Literal[...] | None = None
    compute_using: list[str] | None = None   # left out keeps; [] clears
```

`new_formula` and `new_datatype` keep their names until step 18.

## ALGORITHM

```
refuse a call without new_formula, new_datatype and compute_using
col = _find_calculated_field(...); refs = _compute_using_refs(...) before any change
formula/datatype: today's code (it keeps the compute-using setting)
compute_using given: _write_compute_using on the field's <calculation> and on the
  <calculation> of each copy from _dependency_copies; column instances (a sheet's own
  setting) stay untouched
warning when compute_using is non-empty and the (new) formula is no table calc
```

## DATA

Today's reply, plus "Compute using set: A, B." / "Compute using cleared." and the warning.

## TESTS

- Add to `tests/tools/test_compute_using.py`: set, replace and clear on an existing field;
  the copies in a sheet's `<datasource-dependencies>` change too; a sheet's own
  `<table-calc>` on a column instance stays; left out keeps (formula change only — keep
  `test_table_calculation_keeps_its_addressing` green); `compute_using` alone without
  `new_formula`; a call with nothing refused.
- `tests/tools/test_calc_field_modify.py`, `test_calc_field_modify_copies.py`: still pass.
- Slow/integration: none.
