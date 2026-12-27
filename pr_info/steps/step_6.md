# Step 6 — The "on top" note (decisions 5, 6) and `_TITLE_NOT_SHOWN`

## LLM prompt

> Read `pr_info/steps/summary.md` and decisions 5 and 6 of issue #214, then implement
> `pr_info/steps/step_6.md` with TDD. Write the failing tests first, then the note in
> `_place_zone`, then use it in `tableau_modify_dashboard`, regenerate the reply snapshot,
> then commit once.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`: the no-parent branch of `_place_zone`
- `src/tableau_local_mcp/tools/dashboards.py`: `add_worksheet` of `tableau_modify_dashboard`
  and `_TITLE_NOT_SHOWN`
- `tests/tools/test_dashboard_place.py`, `tests/tools/test_dashboard_title.py` (`NOTE`),
  `tests/reply_snapshot.json`

## WHAT

- Without a parent, `_place_zone` adds the note
  `Zone <id> lies on top of the layout and may cover other zones.` when the dashboard's own
  `<zones>` held at least one zone before the add. The bare root container of an empty
  dashboard counts.
- `tableau_modify_dashboard` (`add_worksheet`) calls `_place_zone(root, db, {"name": sheet},
  box, None, set())` instead of `_add_zone`, so it gets the same note (decision 6). It gets
  no parent input. `_apply_hidden_titles` and `_add_viewpoint` stay as they are.
- `_TITLE_NOT_SHOWN` becomes:
  `Title set, but not shown: the dashboard has no title zone. Add one with
  tableau_add_dashboard_object (object_type "title"), with parent_zone_id to place it in a
  container.`

## HOW

`_place_zone` checks `next(zones.iter("zone"), None) is not None` before it adds the zone.

## ALGORITHM

```
had_zone = own zones has any zone
zone = _add_zone(own zones, own zones, *box, attrs)
notes = [_edge_notes([zone])]
if had_zone: notes.append(on-top note)
```

## DATA

Reply example: `Added text zone 6 to 'Dash'. Zone 6 lies on top of the layout and may cover
other zones.`

## TESTS

- `tests/tools/test_dashboard_place.py`:
  - The note appears on a dashboard with zones.
  - It appears on a dashboard with only the bare root container.
  - It does not appear on a dashboard without zones, nor with `parent_zone_id`.
  - `tableau_modify_dashboard` `add_worksheet` has the note.
- `tests/tools/test_dashboard_title.py`: update `NOTE` to the new `_TITLE_NOT_SHOWN`.
- `tests/reply_snapshot.json`: regenerate (`UPDATE_REPLY_SNAPSHOT=1`). Expected changes:
  - the 11 `add_dashboard_*` entries
  - `modify_dashboard-new_zone_id`
  - `modify_dashboard-title_not_shown`
  - the filter reply cases in `reply_cases_filters.py` that add a filter card, if any reply
    of theirs is snapshotted

  Review the diff and rerun. Update the `expect` of `modify_dashboard-new_zone_id` in
  `tests/schema_cases/reply_cases_dashboards.py`.
- Slow or integration tests: none.
