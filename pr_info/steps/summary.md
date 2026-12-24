# Summary — #37: `tableau_create_worksheet` always fails (missing `measure_filter` field)

## Problem

`tableau_create_worksheet` (in `server.py`) reads `params.measure_filter` to auto-configure
Measure Names / Measure Values, but its input model `CreateWorksheetInput` has no such field.
Every call with valid parameters hits an `AttributeError`, which the tool returns as an
"Error …" reply. Creating a worksheet does not work at all.

## Fix

Add the missing field to `CreateWorksheetInput`, directly after `detail`:

```python
measure_filter: List[str] = Field(
    default_factory=list,
    description="Measure field names to show as a Measure Names / Measure Values text grid. Adds Measure Names to Columns, a Measure Names filter, Text = Measure Values, and forces mark type Square.",
)
```

With the default empty list, `if params.measure_filter:` is false and the tool takes its normal
path. The code that reads the field stays unchanged.

## Architectural / design changes

- **None structural.** No new modules, functions, imports or dependencies. `List` and `Field`
  are already imported in `server.py`.
- **Public tool schema:** `tableau_create_worksheet` gains one optional input property,
  `measure_filter` (array of strings, default `[]`). Required fields stay `filepath` and
  `worksheet_name`; the top-level `required` stays `["params"]`. The change is additive and
  backwards compatible.
- **Model config unchanged:** the tool mutates `params` in place (`mark_type`, `cols`), so no
  `validate_assignment` / `frozen` is added.
- **Test baseline:** the regenerated `tests/tool_snapshot.json` becomes the baseline for #7.

## Out of scope

- Bugs inside the `measure_filter` code path → #38.
- Package layout → #7. Keep Python 3.10 support.

## Files modified

| File | Change |
|------|--------|
| `server.py` | Add `measure_filter` field to `CreateWorksheetInput` |
| `tests/test_round_trips.py` | Remove the strict `xfail` marker from the `worksheet` case |
| `tests/tool_snapshot.json` | Regenerated; gains `measure_filter` under `CreateWorksheetInput.properties` only |

No files or folders are created by the implementation.

## Steps

1. [step_1.md](./step_1.md) — add the field, drop the xfail, regenerate the snapshot (one commit).
