# Step 4: `tableau_create_dashboard` checks its size and custom placements

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md`: make
> `tableau_create_dashboard` check `width` and `height`, check each sheet's `x`, `y`, `w`, `h`
> when `layout='custom'`, add the edge notes and an `except ValueError`. Write the tests in
> `tests/tools/test_dashboard_bounds.py` first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_create_dashboard`
- `tests/tools/test_dashboard_bounds.py`

## WHAT

No new functions. Uses `_check_zone` and `_edge_notes` from step 1 and
`_check_dashboard_size` from step 3.

## HOW

- Import the three helpers from `dashboard_xml`.
- At the start of the `try` block, before the workbook is parsed:
  - `_check_dashboard_size("width", params.width)` and the same for `height`
  - only if `layout == "custom"`: for each sheet `i, wz`:
    `_check_zone(wz.x, wz.y, wz.w, wz.h, prefix=f"worksheets[{i}].")`
- Before the reply: `notes = _edge_notes(zones.iter("zone"))`. The vertical and horizontal
  layouts never reach over an edge, so passing all zones of the new dashboard is enough.
- The reply inserts `{notes}` before its `**Important:**` line.
- Add `except ValueError as e: return f"Error: {e}"` before `except Exception`.
- If `dashboards.py` exceeds 600 lines after this step, write one line to
  `pr_info/.blocked.txt` and stop.

## ALGORITHM

```text
_check_dashboard_size("width", params.width); _check_dashboard_size("height", params.height)
if layout == "custom":
    for i, wz in enumerate(params.worksheets):
        _check_zone(wz.x, wz.y, wz.w, wz.h, prefix=f"worksheets[{i}].")
... build the dashboard as today ...
notes = _edge_notes(zones.iter("zone"))
```

## DATA

- Error reply: `Error: worksheets[0].w is -5; it must be 1 to 100000.`
- Success reply as today, plus the note lines.

## TESTS

`tests/tools/test_dashboard_bounds.py` (workbook from the `sheet_workbook` fixture, with
Sheet 1):

- `width=-500` → error naming `width`; `height=0` → error naming `height`;
  `width=3000000000` → error. No dashboard is added (the workbook is unchanged).
- Custom layout with a sheet at `x=-10` → `worksheets[0].x is -10; ...`; `w=0` and
  `h=200000` → errors naming `worksheets[0].w` / `worksheets[0].h`.
- Limits: `width=1, height=2147483647` succeeds; custom sheet at `x=0, y=0, w=1, h=1`
  succeeds; custom sheet at `x=100000, y=100000, w=100000, h=100000` succeeds.
- Edge note: custom sheet at `x=50000, w=60000` → the reply contains `right edge`; at
  `y=50000, h=60000` → `bottom edge`.
- Vertical layout with a sheet at `x=-10` succeeds: values the layout ignores aren't
  checked.

Slow or integration tests: none.
