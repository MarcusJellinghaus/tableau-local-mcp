# Step 7: `tableau_set_dashboard_layout` on a child of a container

## LLM prompt

Read `pr_info/steps/summary.md` and issue #177 ("Decisions" 7, "Constraints"), then implement
this step (`pr_info/steps/step_7.md`) only. Write the tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/dashboard_sizing.py`: `_in_flow`, `_set_child_size`
- `src/tableau_local_mcp/tools/dashboard_layout.py`: `tableau_set_dashboard_layout`
- Tests: new cases in `tests/tools/test_dashboard_container_sizes.py`; changed
  `tests/tools/test_dashboard_layout.py`, `tests/tools/test_dashboard_bounds.py`
  (`test_layout_values_at_the_limits_are_written`,
  `test_layout_note_uses_the_zone_values_in_the_file`),
  `tests/tools/test_dashboard_sheet_zones.py` (`test_zone_name_moves_the_sheet_zone_first`):
  tests of the plain x/y/w/h path move to a floating zone (`layout='custom'`)
- Cases: `set_dashboard_layout-by_name` in `tests/schema_cases/cases_dashboards.py`,
  `set_dashboard_layout-by_name_shows_id` in `reply_cases_dashboards.py`, `tests/reply_snapshot.json`

## WHAT

```python
def _in_flow(zone: etree._Element) -> str | None     # "horz"/"vert" of the parent, else None
def _set_child_size(root: etree._Element, db: etree._Element,
                    zone: etree._Element, share: int) -> list[str]
```

## HOW

- `_in_flow`: the parent's `_zone_kind` is `horz` or `vert`, and no `<zones>` ancestor has
  `is-pixels` true/1; else None (the tool keeps today's behaviour).
- Tool: when `_in_flow(target)` gives a direction, the axis value is `w` for `horz`, `h` for
  `vert`. Axis value missing → `ToolFailure("Zone 5 is in a vert container: only h counts
  there.")`. Other given values → note `"x, y and w have no effect in a vert container."`.
  Then `notes += _set_child_size(root, db, target, value)`.
- Even container and legacy container (neither `distribute-evenly` nor a fixed visible child)
  are treated alike: siblings become free children. Content children stay content.
- No containers are created (no `_free_runs`).

## ALGORITHM (`_set_child_size`)

```
container = zone.getparent(); direction = _in_flow(zone); ref = _reference_size(db.find("size"))
dim = ref.width if horz else ref.height; length = container share along * dim / 100000
even = strategy is distribute-evenly or no visible child is fixed
specs = [Child(kind, Size(share * dim / 100000, "px") if c is zone else fixed Size if fixed and not even else None, …)]
plan = _plan(direction, specs, length, ref.exact); _write_sizes(container, plan, children)
for child, box in zip(children, _child_boxes(container box, direction, plan.extents, length)): _move_zone(child, box)
return plan.notes + [ref.note if not ref.exact] + [_apply_fits(...) if plan.fit]
```

## DATA

Returns note sentences for `_reply`; the target-is-the-only-free-child case gets the empty-space
note of `_plan`.

## TESTS

`tests/tools/test_dashboard_container_sizes.py`:

- even row of two charts, `w` on the first → `distribute-evenly` removed, first fixed, second
  free with `fit-width`
- three children: target fixed, the last other sheet free, the remaining one fixed at its share
- legacy container (`is-fixed='false'` from `tableau_add_dashboard_container`) treated as even
- target is the only free child → fixed, empty-space note
- `x` alone on a child of a container → refused; `x` with `h` in a column → note
- zone under `<zones is-pixels='true'>` and a floating zone → plain x/y/w/h as before
- schema-valid results

Slow or integration tests: `tests/schema_cases/` (set dashboard layout cases).
