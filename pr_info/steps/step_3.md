# Step 3 — Parameter hint: a fixed value, or remove the field that uses it (PAR-05)

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 3 only: tests first,
then the code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/field_removal.py` — `_hint`
- `tests/test_field_removal_refusal.py`, `tests/tools/test_parameter_remove.py`

## WHAT

Keep today's condition of the last branch of `_hint(ds, elem, uses) -> str | None`
(all uses are formulas and `_is_group_bin_or_parameter`); inside it, choose the text:

```python
if all(u.kind == "formula" for u in uses) and _is_group_bin_or_parameter(ds, elem):
    if ds.get("name") == _PARAMETERS:
        return (
            "Replace it in the formulas with a fixed value through "
            "tableau_modify_calculated_field, or remove the fields that use it."
        )
    return "Add a new one under another name, ..."  # unchanged for groups and bins
```

## HOW

Only the text for parameters changes. Groups and bins keep today's hint; a parameter used
anywhere else than formulas keeps getting no hint, as today.

## DATA

Error lines: head line, then the new hint line.

## TESTS

- `tests/test_field_removal_refusal.py`: rename and change
  `test_parameter_used_only_by_a_formula_gets_the_add_new_hint` → expects the new hint;
  the group and bin cases keep `_ADD_NEW`.
- `tests/tools/test_parameter_remove.py`: change `test_parameter_in_a_formula_is_refused`
  to the new hint line.
- Slow / integration: none.
