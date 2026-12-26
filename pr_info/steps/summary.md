# Summary: measure_filter grids use mark type Text (#173)

## Problem

`tableau_create_worksheet` with `measure_filter` forces mark type `Square`.
Tableau then draws a small square in each cell, over part of the number shown
since #166. The grid should show only the numbers.

## Design change

One behaviour change in one tool; no new modules, helpers or data structures.

| Aspect | Before | After |
|---|---|---|
| Forced mark class with `measure_filter` | `Square` | `Text`, always, also with `color`, `size` or `mark_type="Square"` |
| Reply note `measure_filter replaced mark type '<name>' with …` | for any passed mark type other than `Automatic` / `Square`, ending `with Square` | for any mark type other than `Automatic` / `Text` (compared after normalisation by `_mark_class`), ending `with Text` |
| `mark_type_passed` flag | used by the note's condition | removed: an unpassed mark type defaults to `Automatic`, which the condition already excludes |
| Unknown mark type | error | error, unchanged (`_mark_class` runs before the `measure_filter` branch) |
| `mark-labels-show` from #166 | written | written, unchanged |
| Existing sheets | — | not changed; `tableau_set_mark_type` with `Text` fixes one |

Why `Text` and not `Automatic`: with `Automatic`, Tableau picks the mark from the
shelves and could draw bars. Callers who want coloured cells call
`tableau_set_mark_type` with `Square` afterwards.

`tests/tool_snapshot.json` stays unchanged: it holds no field descriptions.

## Files modified

- `src/tableau_local_mcp/tools/worksheets_create.py`: the forced mark, the
  note's condition and text, the `measure_filter` field description, the code
  comment, and removing `mark_type_passed`
- `tests/tools/test_worksheets_create.py`: update
  `test_measure_filter_notes_are_a_normal_reply`, add a parametrised test for
  the note and the written mark
- `tests/test_round_trips.py`: update
  `test_create_worksheet_measure_filter_round_trip`

No files or folders are created.

## Steps

1. [step_1.md](./step_1.md): force mark type `Text` for `measure_filter` (tests + code, one commit)
