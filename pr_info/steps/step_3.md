# Step 3: Keep note in `tableau_remove_worksheet_filter`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) only.
Steps 1 and 2 are done. Write the tests first, then the code. One commit: tests, code and the
regenerated reply snapshot, with all project checks passing.

Precondition: `_sharing_note` is imported in `src/tableau_local_mcp/tools/filters_worksheet.py`
and `_shared_region` exists in `tests/schema_cases/reply_cases_filters.py`. If either is
missing, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Modify `src/tableau_local_mcp/tools/filters_worksheet.py`: `tableau_remove_worksheet_filter`
- Modify `tests/tools/test_shared_filters.py`
- Modify `tests/schema_cases/reply_cases_filters.py`, regenerate `tests/reply_snapshot.json`

## WHAT

```python
removed: list[etree._Element] = []
for filt in ws.findall(".//filter"):
    if params.field_name and not matches(filt.get("column", "")):
        continue
    ...  # filter box, zones, parent.remove(filt) as today
    removed.append(filt)

if not removed:
    raise ToolFailure("No matching filters found.")
...
return _reply(
    f"Removed {_count(len(removed), 'filter')} from '{params.worksheet_name}'.",
    _sharing_note(root, params.worksheet_name, removed, replaced=False),
    _also("removed", [_filter_zones_note(zones)]),
)
```

## HOW

- The list of removed elements replaces the integer counter `removed`.
- Update the `Returns:` section of the docstring: the reply also names the other sheets that keep
  a removed shared filter. The `description=` value stays.

## ALGORITHM

```
for each matching filter of the sheet: remove box, zones and the filter as today; collect it
if nothing collected: raise as today
note = _sharing_note(root, sheet, collected, replaced=False)   # each sheet named once
reply = _reply(head, note, also_removed)
```

## DATA

- Reply example: `Removed 1 filter from 'Sheet 1'. The shared filter stays on 'Sheet 2'.`

## TESTS

`tests/tools/test_shared_filters.py` (reuse the step 2 helpers):

- Remove one shared filter (Region in group `1` on Sheet 1 and Sheet 2) from Sheet 1 → reply
  ends with `The shared filter stays on 'Sheet 2'.`; Sheet 2's `<view>` unchanged, its number
  included.
- Remove all filters of Sheet 1 when two of them share groups (`1` and `2`) with Sheet 2 →
  `'Sheet 2'` named once.
- Remove a filter that isn't shared → no note.
- Both notes: remove a shared filter that has a filter card on `Dash` →
  `Removed 1 filter from 'Sheet 1'. The shared filter stays on 'Sheet 2'. Also removed: filter
  card from dashboard 'Dash'.`

`tests/schema_cases/reply_cases_filters.py`:

- `ReplyCase("remove_worksheet_filter-shared", filters_worksheet.tableau_remove_worksheet_filter,
  filters_worksheet.RemoveWorksheetFilterInput, {"worksheet_name": "Sheet 1", "field_name":
  "Region"}, prepare=_shared_region, expect=("Removed 1 filter from 'Sheet 1'. The shared filter
  stays on 'Sheet 2'.",))`
- Regenerate `tests/reply_snapshot.json` with `UPDATE_REPLY_SNAPSHOT=1`
  (`env_vars` of the pytest run), check that the diff only adds the new case, then rerun without
  the variable.

Existing tests that cover the changed code: `tests/tools/test_filter_zones.py`,
`tests/tools/test_filters_worksheet.py`, `tests/schema_cases/`. Slow or integration tests: none.
