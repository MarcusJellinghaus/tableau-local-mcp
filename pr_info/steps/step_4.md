# Step 4: field not found (groups b and c)

## LLM prompt

> Implement step 4 of issue #268. Read `pr_info/steps/summary.md` and `pr_info/steps/step_4.md`.
> Write the tests first, then add the sentence at every place. The wordings differ ("not found",
> "Could not resolve field", "could not be resolved", "Unknown field"): search for each. Finish
> with the project's checks passing.

## WHERE / WHAT

New constant in `src/tableau_local_mcp/replies.py`:

```python
_FIELD_NAMES_HINT = "list_fields shows the names."
```

Append it to every "field not found" error:

- `tools/calc_fields.py`: `compute_using` fields, unknown field of `modify_calculated_field`,
  `remove_calculated_field`
- `tools/field_organization.py`: aliases, folder, hierarchy
- `tools/filters_datasource.py`, `tools/filters_worksheet.py` (both places)
- `tools/formatting.py` (`modify_field_format`, `modify_axis`)
- `tools/sorts.py` (field and sort-by field), `tools/encodings.py`
- `tools/sets.py` (three places), `tools/groups_bins.py` (`add_group`, `add_bin`, `modify_group`)
- `tools/field_properties.py`, `tools/annotations.py` (axis field)
- `tools/worksheet_shelves.py` (two places), `tools/worksheets_combo.py` (two places),
  `tools/worksheets_create.py`, `tools/tooltips.py`
- `action_fields.py` (filter mappings and highlight fields), `parameter_action.py`
- `formula_fields.py`, `_unknown_field_message`

**Group c:** in `add_mark_property` (`encodings.py`) and `add_sort` (`sorts.py`) the sentence
replaces the `Available: …` list; delete the code that builds the list.

**Two other wordings:**

- `formula_fields.py`: when the searched data source is `Parameters`:
  `list_parameters shows the names.`
- `tools/field_dependencies.py`: `list_fields, list_parameters and list_sets show the names.`

Not changed: `extract_values.py` (already lists the fields) and the `list_fields` reply.

## ALGORITHM (`_unknown_field_message`)

```
parameter hit            -> unchanged (already says what to write)
"number of records"      -> unchanged (already says what to write)
else: append similar fields (if any), then
      list_parameters sentence if target is Parameters else _FIELD_NAMES_HINT
the bracket hint stays last
```

## HOW

- The sentence comes after the existing text, including "Similar fields: …", and before a month
  hint: `f"… {_FIELD_NAMES_HINT}{hint}"`.
- Add a missing full stop before the sentence where the message has none.

## DATA

Same `ToolFailure`, longer text.

## TESTS

- `tests/test_next_steps.py`:
  - group b: parametrized over one case per kind of wording ("not found", "Could not resolve",
    "could not be resolved", "Unknown field"), `modify_group`, `modify_hierarchy`, the parameter
    action, a formula with `[Parameters].[Zzz]` (needs a workbook with a parameter) and
    `list_field_dependencies`.
  - group c: `add_mark_property` and `add_sort` end with the sentence and have no `Available:`.
- Update existing tests (search `tests/` for the four wordings).
- Slow or integration tests: none.
