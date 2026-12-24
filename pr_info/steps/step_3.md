# Step 3 — Reply notes for a replaced label and mark type (bug 4)

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md` only (steps 1 and 2 are done). Extend the test first, confirm that it fails, then change `server.py`. Change nothing outside `tableau_create_worksheet` and `tests/test_round_trips.py`. Leave the tool docstring and the `CreateWorksheetInput` field descriptions unchanged. `server.py` is over 9,000 lines: read it by line range, never whole. Make one commit for this step.

## WHERE

`server.py`, `tableau_create_worksheet`:
- the `if measure_filter_refs:` block;
- the `return` that builds the success reply under `# Build summary`.

`tests/test_round_trips.py`: `test_create_worksheet_measure_filter_round_trip`, from step 2.

## WHAT

- No new functions.
- Locals in `tableau_create_worksheet`, created before the measure_filter block: `notes: list[str] = []`, `label_passed: bool` and `mark_type_passed: bool`.

## HOW

Plain local list; no imports.

## ALGORITHM

```
notes = []
label_passed = "label" in params.model_fields_set
mark_type_passed = "mark_type" in params.model_fields_set
if measure_filter_refs:
    if mark_type_passed and params.mark_type.lower() not in ("automatic", "square"):
        notes.append(f"measure_filter replaced mark type '{params.mark_type}' with Square")
    params.mark_type = "Square"
    ...
    if label_passed:
        notes.append(f"measure_filter replaced label '{params.label}' with [Multiple Values]")
    params.label = "[Multiple Values]"
reply adds "".join(f"**Note:** {n}\n" for n in notes) after the "**Fields resolved:**" line
```

Each note is recorded right before its value is overwritten. Both flags are read from `params.model_fields_set` before the block, because assigning a field (`params.mark_type = "Square"`) adds it to `model_fields_set`.

## DATA

Example reply lines for `label="Region"`, `mark_type="Bar"`:

```
**Note:** measure_filter replaced mark type 'Bar' with Square
**Note:** measure_filter replaced label 'Region' with [Multiple Values]
```

A call without `measure_filter`, or one that passes neither a label nor a mark type other than Automatic or Square, gets no note lines.

## TESTS

Extend `tests/test_round_trips.py::test_create_worksheet_measure_filter_round_trip`. Its call already passes `label="Region"` and `mark_type="Bar"`. Add:

- `"replaced label 'Region'" in reply`;
- `"replaced mark type 'Bar'" in reply`.

The step 2 assertion `"**Mark type:** Square" in reply` stays.

Slow or integration tests: none.
