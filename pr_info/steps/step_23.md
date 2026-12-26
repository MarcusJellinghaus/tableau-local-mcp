# Step 23: duplicate and remove worksheet

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 23 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_create.py` (`tableau_duplicate_worksheet`)
- `src/tableau_local_mcp/tools/worksheets_manage.py` (`tableau_remove_worksheet`)
- Tests: `tests/schema_cases/cases_worksheets.py`, `tests/tools/test_worksheets_create.py`,
  `tests/tools/test_worksheets_manage.py`

## WHAT

- Duplicate: the copied worksheet's `<simple-id>` gets `_new_uuid()`; the copied window's
  too. A source without a window gets a full one from `_worksheet_window(root, new_name,
  params.hidden)` (with `<cards>`). Remove the inline `import copy` / `import uuid`.
- Remove: on the only worksheet of the workbook →
  `Error: '…' is the workbook's only worksheet; a workbook keeps at least one.`

## HOW

- Duplicate with a source window: deep copy, set name, hidden and a new uuid, insert after the
  source window (as today).
- Remove: count `root.findall("./worksheets/worksheet")` before removing anything.

## ALGORITHM (duplicate)

```
new_ws = deepcopy(source_ws); new_ws.set("name", new_name)
sid = new_ws.find("simple-id"); if sid is not None: sid.set("uuid", _new_uuid())
insert after source
src_win = source window or None
if src_win: copy, rename, hidden, new uuid, insert after it
else: _worksheet_window(root, new_name, params.hidden)
```

## DATA

Replies as today.

## Size

`worksheets_create.py` is at risk (summary, "600-line limit"). If the step would push it past
600, `tableau_duplicate_worksheet` moves to a new `tools/worksheets_duplicate.py` (registered in
`server.py`), unless step 22 already moved it; the step says so. `worksheets_manage.py` stays
below 600.

## TESTS

- Cases: duplicate "Sheet 1" (xpath: copy's simple-id differs — check in the unit test;
  the case checks the new window); duplicate a sheet without a window (`prepare` removes
  Sheet 2's window); remove "Sheet 2".
- `test_worksheets_create.py`: copy and source have different uuids.
- `test_worksheets_manage.py`: removing the only worksheet returns `Error` and leaves the
  cache unchanged.
- Existing remove tests (`tests/tools/test_action_refs.py`, `tests/test_name_lookups.py`)
  still pass; give a fixture a second worksheet where a test removes the last one.
- Slow / integration tests: none.
