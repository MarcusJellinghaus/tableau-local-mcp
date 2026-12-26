# Step 7: `tableau_remove_set` removes only sets, and refuses a set in use

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 7 only. TDD: write the
tests first, then the tool change. One commit for the step. `tools/sets.py` is at 548 lines:
keep the change to a few lines.

## WHERE

- `src/tableau_local_mcp/tools/sets.py`: `tableau_remove_set`
- New: `tests/tools/test_set_remove.py`
- `tests/schema_cases/cases_removal.py`: one more case
- `tests/test_mcp_client.py` `TOOL_LIST_LIMIT` and `tests/tool_snapshot.json`: only if their
  tests fail

## WHAT

The loop over `ds.findall("group")` becomes `group = _find_set(ds, params.set_name)`, as in
`tableau_modify_set`. Not found raises the same "not found" `ToolFailure` as today. Then
`note = _remove_unused(root, ds, group)`.

## HOW

- `from tableau_local_mcp.field_removal import _remove_unused`
- Docstring: one added sentence, e.g. `A set still in use is not removed; the error says
  where it is used.`

## ALGORITHM

```
group = _find_set(ds, params.set_name)
if group is None: raise ToolFailure(not-found text as today)
caption = group.get("caption") or group.get("name", "").strip("[]")
note = _remove_unused(root, ds, group)
_store_workbook(params.filepath, tree)
return reply + note
```

## DATA

Reply unchanged apart from the optional note line.

## TESTS

- `tests/tools/test_set_remove.py`:
  - "Best" used by the formula of "InBest": refused; names `tableau_modify_set`
  - a set based on a condition, in use: refused; the error doesn't name `tableau_modify_set`
  - a hidden group `[Action (Region)]` without `ui-builder='filter-group'`: "not found",
    the group stays
  - an unused set on no sheet: removed; its `InOut` instance gone
  - a set and a field with the same internal name, the field on a sheet, in a folder and
    with a default sort, the set unused: the set is removed; the field's copy, instances,
    folder entry and default sort stay
- `tests/schema_cases/cases_removal.py`: remove an unused manual set that has an `InOut`
  instance in a sheet's dependencies; the schema accepts it
- The existing `remove_set-manual` case still passes
- Slow or integration tests: none
