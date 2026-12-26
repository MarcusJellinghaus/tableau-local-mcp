# Step 6: `tableau_list_calculated_fields` shows formulas with captions

## LLM prompt

> Read `pr_info/steps/summary.md` and issue #97 (section "Replies"). Implement step 6 as
> described in `pr_info/steps/step_6.md`: tests first, then the code. One commit.

## WHERE

- Modify: `src/tableau_local_mcp/formula_fields.py`, `src/tableau_local_mcp/tools/calc_fields.py`
- Modify: `tests/test_formula_fields.py`, `tests/tools/test_calc_field_formulas.py`

## WHAT

```python
def _shown_formula(root: etree._Element, ds: etree._Element, formula: str) -> str:
    """The formula with each reference shown by caption where that caption leads back to the same field."""
```

## HOW

- `tableau_list_calculated_fields` passes every formula it lists (bins included) through
  `_shown_formula(tree.getroot(), ds, formula)`. When formulas are shown at all stays as is
  (#96 decides that).
- A stored formula that `_split_formula` can't read is shown unchanged (catch `ToolFailure`
  only there).

## ALGORITHM

```
for each "ref" piece: find the field whose stored name == ref (own ds), or for a chain the
    datasource by internal name and the field by stored name in it
shown = _escape_name(field.caption); for another datasource prefix its escaped caption (or name)
if _resolve_ref(root, ds, shown) == ref: use shown    # a ToolFailure counts as a failed round trip
otherwise keep the ref as stored; join the pieces
```

The round trip reuses the full resolution path of step 2 (whole chain first, datasource by
unique caption, parameter rules, ambiguity), so the plan keeps no second, partial copy of the
matching rules.

## DATA

- Stored `IF [Calculation_Amount_incl__VAT] > 1000 THEN 1 END` →
  shown `IF [Amount incl. VAT] > 1000 THEN 1 END`
- Stored `[Parameters].[Parameter 1] * 2` → `[Parameters].[Rate] * 2`
- A caption shared by two fields → the internal name stays.

## TESTS

- `tests/test_formula_fields.py`: caption shown; ambiguous caption keeps the internal name;
  a caption with `]` shown escaped; other datasource and parameter; strings and comments
  unchanged; unreadable stored formula unchanged.
- `tests/tools/test_calc_field_formulas.py`: on the sample, the listed formula of
  "Large order" uses `[Amount incl. VAT]`; passing it to `tableau_add_calculated_field` under
  a new field name (the same name is refused by the duplicate check) stores the same formula
  as the original "Large order"; a bin of the calculated field "Amount incl. VAT" (not raw
  `Amount`, whose caption equals its internal name) lists its formula with
  `[Amount incl. VAT]`, not `[Calculation_Amount_incl__VAT]`, so the test fails if the
  internal name is shown.
- Slow / integration tests: none.
