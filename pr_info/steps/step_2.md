# Step 2: `tableau_set_dashboard_layout` checks the values it gets

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`: make
> `tableau_set_dashboard_layout` check the given `x`, `y`, `w`, `h` with `_check_zone` and
> add the edge note for the moved zone. Write the tests in
> `tests/tools/test_dashboard_bounds.py` first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_layout.py`: `tableau_set_dashboard_layout`
- `tests/tools/test_dashboard_bounds.py`

## WHAT

No new functions. `tableau_set_dashboard_layout` uses `_check_zone` and `_edge_notes` from
step 1.

## HOW

- Right after the "Give either zone_id or zone_name" check:
  `_check_zone(params.x, params.y, params.w, params.h)`. Values left `None` are skipped;
  values already in the zone are never checked.
- After the attributes are set: `notes = _edge_notes([target_zone])`. The note uses the
  zone's values after the change, so with only `x` given it reads `w` from the file.
- The reply inserts `{notes}` before its `**Important:**` line.
- Add `except ValueError as e: return f"Error: {e}"` before `except Exception`.

## ALGORITHM

```text
check zone_id / zone_name as today
_check_zone(params.x, params.y, params.w, params.h)
find target zone; set the given attributes as today
notes = _edge_notes([target_zone])
store, reply with notes before **Important:**
```

## DATA

Reply as today, plus the note line when the zone reaches over an edge.

## TESTS

`tests/tools/test_dashboard_bounds.py`:

- `w=-100` → `Error: w is -100; it must be 1 to 100000.`; `h=999999` → error naming `h`;
  `w=0` → error. The workbook is unchanged after each.
- Limits: `x=0, y=0, w=1, h=1` and `x=100000, ..., h=100000` succeed.
- Only `x`: on the dashboard of `dashboard_workbook`, move the worksheet zone (`w` 100000 in
  the file) with only `x=1000` → success, and the reply contains
  `right edge (x + w = 101000 > 100000)`.
- Only `y=10000` on the same zone (`h` 94000 in the file) → the reply contains
  `bottom edge (y + h = 104000 > 100000)`.

Slow or integration tests: none.
