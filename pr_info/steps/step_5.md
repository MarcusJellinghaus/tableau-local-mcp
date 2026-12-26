# Step 5: `tableau_modify_dashboard` checks a new size and an added worksheet

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_5.md`: make
> `tableau_modify_dashboard` check `new_width` and `new_height` when given and the `add_ws_*`
> values when `add_worksheet` is given, and add the edge note for the added zone. Write the
> tests in `tests/tools/test_dashboard_bounds.py` first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_modify_dashboard`
- `tests/tools/test_dashboard_bounds.py`

## WHAT

No new functions. Uses `_check_dashboard_size`, `_check_zone` and `_edge_notes`.

## HOW

- Resize branch, before `_set_fixed_size`: check `new_width` and `new_height` when not
  `None`, under those names. A kept dimension isn't checked.
- Add-worksheet branch, after the worksheet is found and before `_add_zone`:
  `_check_zone(params.add_ws_x, params.add_ws_y, params.add_ws_w, params.add_ws_h, prefix="add_ws_")`.
- After `_add_zone`: `notes = _edge_notes([zone])`; `notes = ""` when no worksheet is added.
- The reply inserts `{notes}` before its `**Important:**` line.
- The tool already has `except ValueError`.
- After the change, run `check_file_size`. If `dashboards.py` exceeds 600 lines, write one
  line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

```text
notes = ""
if resize: check given new_width / new_height; _set_fixed_size(...) as today
if add_worksheet:
    find worksheet as today
    _check_zone(add_ws_x, add_ws_y, add_ws_w, add_ws_h, prefix="add_ws_")
    zone = _add_zone(...); notes = _edge_notes([zone])
```

## DATA

Error reply: `Error: add_ws_w is -5; it must be 1 to 100000.`

## TESTS

`tests/tools/test_dashboard_bounds.py` (fixture `dashboard_workbook`):

- `new_width=-1` → error naming `new_width`; `new_width=0` → error naming `new_width`;
  `new_height=0` → error naming `new_height`; `new_width=2147483648` → error. The workbook
  is unchanged after each.
- `add_worksheet="Sheet 1"` with `add_ws_w=-5` → `Error: add_ws_w is -5; it must be 1 to 100000.`;
  `add_ws_w=0`, `add_ws_x=-1` and `add_ws_h=100001` → errors naming them.
- Limits: `new_width=1, new_height=2147483647` succeeds; `add_ws_x=0, add_ws_y=0,
  add_ws_w=1, add_ws_h=1` succeeds; `add_ws_x=100000, add_ws_y=100000, add_ws_w=100000,
  add_ws_h=100000` succeeds.
- Edge note: `add_ws_x=10000` (default `add_ws_w` 100000) → the reply contains
  `right edge`; `add_ws_y=60000` (default `add_ws_h` 50000) → `bottom edge`.
- `add_ws_w=-5` without `add_worksheet` but with `title="T"` succeeds: the value is ignored.

Slow or integration tests: none.
