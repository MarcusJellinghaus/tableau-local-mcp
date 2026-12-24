# Step 1 — Unknown `measure_filter` names return the resolve error (bug 5)

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` only. Write the test first, confirm that it fails, then change `server.py`. Change nothing outside `tableau_create_worksheet` and `tests/test_round_trips.py`. `server.py` is over 9,000 lines: read it by line range, never whole. Make one commit for this step.

## WHERE

- `server.py`, `tableau_create_worksheet`:
  - the field collection under `# Collect all fields that need resolution`;
  - the block under `# Determine if we need to auto-configure Measure Names/Values`.
- `tests/test_round_trips.py`: a new function at the end of the file.

## WHAT

- No new functions. `tableau_create_worksheet(params: CreateWorksheetInput) -> str` keeps its signature.
- New test: `test_create_worksheet_unknown_measure_filter(rich_twb_path: Path) -> None`.

## HOW

- Uses the module's existing `asyncio`, `server`, `Path` and `pytest` imports.
- Uses the `rich_twb_path` fixture from `tests/conftest.py`.

## ALGORITHM

```
all_field_names = rows + cols + detail + list(params.measure_filter)
(color / size / label appended as before; the existing loop resolves and dedupes them)
if errors: return "Error: Could not resolve fields: ..."   # unchanged
measure_filter_refs = [resolved[mf]["qualified_ref"] for mf in params.measure_filter]
if measure_filter_refs:   # replaces the `if params.measure_filter:` loop with its second resolve
    ... rest of the block unchanged ...
```

The nested block loses one indentation level. Its body stays the same in this step.

## DATA

- An unknown name returns `"Error: Could not resolve fields: <names>"` before the tree is changed or cached.
- `measure_filter_refs: list[str]` holds qualified refs such as `"[federated.sales].[sum:Amount:qk]"`.

## TESTS

- `tests/test_round_trips.py::test_create_worksheet_unknown_measure_filter`:
  - call `tableau_create_worksheet` with `filepath=str(rich_twb_path)`, `worksheet_name="Grid"` and `measure_filter=["Nope"]`;
  - assert that the reply starts with `"Error: Could not resolve fields:"`.
  - No save needed: the error returns before the tree changes.
- Slow or integration tests: none.
