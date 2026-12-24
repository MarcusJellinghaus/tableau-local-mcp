# Step 1 — Add `measure_filter` to `CreateWorksheetInput`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` exactly.
> Make only the changes listed here, in one commit. Do not change the code in
> `tableau_create_worksheet` that reads `measure_filter`, and do not fix or reformat any other
> code in `server.py`.

## WHERE

- `server.py` — class `CreateWorksheetInput` (search `class CreateWorksheetInput`; do not read
  the whole file).
- `tests/test_round_trips.py` — the `worksheet` entry of `CASES`.
- `tests/tool_snapshot.json` — regenerated, not hand-edited.

## WHAT

No new functions or signatures. One new model field:

```python
measure_filter: List[str] = Field(
    default_factory=list,
    description="Measure field names to show as a Measure Names / Measure Values text grid. Adds Measure Names to Columns, a Measure Names filter, Text = Measure Values, and forces mark type Square.",
)
```

## HOW

- Insert the field directly after the `detail` field and before `title`.
- No new imports (`List`, `Field` already imported). No `model_config` change.
- In `tests/test_round_trips.py`, delete the whole `marks=pytest.mark.xfail(...)` argument
  (including its `reason` citing #37) from the `worksheet` `pytest.param`, leaving a plain
  `pytest.param(..., id="worksheet")` like its neighbours.

## ALGORITHM (TDD order)

```
1. Remove the xfail marker from the worksheet case  -> run test_round_trips.py: worksheet fails (red)
2. Add measure_filter field to CreateWorksheetInput -> run test_round_trips.py: all pass (green)
3. Run tests/test_tool_snapshot.py with env UPDATE_TOOL_SNAPSHOT=1 -> writes snapshot, fails on purpose
4. git diff tests/tool_snapshot.json -> verify it matches DATA below exactly
5. Run the full test suite without UPDATE_TOOL_SNAPSHOT -> all pass
6. Commit server.py, tests/test_round_trips.py, tests/tool_snapshot.json only
```

Preconditions that may not hold:

- If after step 2 the `worksheet` round trip still fails for a reason other than
  `measure_filter`, write one line to `pr_info/.blocked.txt` naming the failure and stop.
- If the snapshot diff in step 4 contains anything beyond the addition described under DATA,
  write one line to `pr_info/.blocked.txt` naming the unexpected change and stop.

## DATA

The only change in `tests/tool_snapshot.json`, under
`tableau_create_worksheet.inputSchema.$defs.CreateWorksheetInput.properties`
(sorted between `mark_type` and `rows`):

```json
"measure_filter": {
  "items": {
    "type": "string"
  },
  "type": "array"
},
```

Unchanged: `$defs.CreateWorksheetInput.required` = `["filepath", "worksheet_name"]`,
top-level `required` = `["params"]`.

Tool reply for the round-trip case is the normal success reply; the saved workbook contains
`.//worksheet[@name='By Region']`.

## TESTS

- Changed: `tests/test_round_trips.py` (xfail removed from the `worksheet` case).
- Regenerated: `tests/tool_snapshot.json` via `tests/test_tool_snapshot.py`.
- Slow / integration tests: none (the project defines no markers or test groups).
- External services: none.

## Commit message

```
fix(server): add missing measure_filter field to CreateWorksheetInput (#37)
```
