# Step 6 — Names of new sets, groups and bins

Row 2; decision 5; the third Scope item.

## LLM prompt

Read `pr_info/steps/summary.md` (design point 6) and this file. Implement step 6 only,
test first: write `tests/tools/test_new_field_names.py`, then the code. Commit once all
checks pass.

## WHERE

- `src/tableau_local_mcp/tools/sets.py`: `tableau_add_set`
- `src/tableau_local_mcp/tools/groups_bins.py`: `tableau_add_group`, `tableau_add_bin`

## WHAT

No new functions. Each tool calls the existing
`_check_new_field_name(ds, name, ds_caption) -> str` (`formula_fields.py`) and writes the
internal name with `_escape_name` (`formula_text.py`).

## HOW

- `tableau_add_set`: first `_find_set(ds, set_name)`. A set found → today's message that
  points to `tableau_modify_set` (`tests/tools/test_sets.py` checks it). Then
  `caption = _check_new_field_name(...)`. The old loop over `<group>` captions goes.
- `tableau_add_group`: `caption = _check_new_field_name(ds, group_name, ds_caption)`,
  replacing the loop over column captions.
- `tableau_add_bin`: the same for `display_name`.
- Every internal name: `_escape_name(caption)` instead of `f"[{name}]"`.

## ALGORITHM

```
if set tool and _find_set(ds, name): raise the tableau_modify_set message
caption = _check_new_field_name(ds, name, ds_caption)   # fields, groups, bins, sets, raw columns; ignores case
element.set("caption", caption); element.set("name", _escape_name(caption))
```

## DATA

Messages come from `_check_new_field_name` ("A field named 'X' already exists in
datasource 'Y'. ...") apart from the existing set message.

## TESTS

- New `tests/tools/test_new_field_names.py`:
  - set named like a field (SET-05: `Region`) → refused; the workbook has a single `[Region]`
  - set named like a group, a bin, a raw connection column → refused
  - group and bin named like a field, a set, another group → refused
  - an existing set name → the `tableau_modify_set` message
  - set, group and bin named `Size [cm]` → stored as `[Size [cm]]]` and the file passes
    the schema
- Change, for the `_check_new_field_name` wording:
  - `tests/tools/test_groups_bins.py:94` expects "A group named 'G' already exists"; it
    now expects "A field named 'G' already exists in datasource …"
  - `tests/tools/test_sets.py`, `test_add_set_name_clash_is_an_error_and_changes_nothing`,
    case `group_not_a_set` (a `<group>` that is no set): it expects "A set named 'S'
    already exists in 'Sales'."; it now expects "A field named 'S' already exists in
    datasource 'Sales'." The case `set` keeps the old message with `tableau_modify_set`.
  - No bin test and no schema pair case (`tests/schema_cases/test_pair_cases.py`) holds
    the old group or bin wording.
- Slow or integration tests: `tests/schema_cases/` (the cases of these three tools).
