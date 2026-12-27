# Step 7 — `parent_zone_id` in the filter and container tools; `_ignored_note` in `tableau_set_dashboard_layout`

## LLM prompt

> Read `pr_info/steps/summary.md`, decisions 1, 2 and 15 and the "Sizes of a new child"
> table of issue #214, and `pr_info/steps/step_6.md`. Then implement
> `pr_info/steps/step_7.md` with TDD. Write the failing tests first, then wire `_place_zone`
> into the two tools, then switch `tableau_set_dashboard_layout` to `_ignored_note`, add the
> schema and reply cases, regenerate both snapshots, then commit once.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_objects.py` (from step 4):
  `AddDashboardFilterInput`, `tableau_add_dashboard_filter`, `AddDashboardContainerInput`,
  `tableau_add_dashboard_container`
- `src/tableau_local_mcp/tools/dashboard_layout.py`: `tableau_set_dashboard_layout`
- `tests/tools/test_dashboard_place.py`
- `tests/schema_cases/cases_dashboards.py`, `tests/schema_cases/reply_cases_dashboards.py`,
  `tests/reply_snapshot.json`, `tests/tool_snapshot.json`

600-line rule: this step makes no move. If a source file it changes would pass 600 lines,
write one line to `pr_info/.blocked.txt` naming the file and stop, so the split is made as
its own pure-move commit before the logic change.

## WHAT

- `AddDashboardFilterInput` and `AddDashboardContainerInput` get the `parent_zone_id` field
  of step 6, with the same description.
- `tableau_add_dashboard_filter` and `tableau_add_dashboard_container` replace their
  `_add_zone(zones, zones, …)` and `_edge_notes` block with
  `zone, notes = _place_zone(root, db, attrs, (x, y, w, h), params.parent_zone_id, given)`,
  `given = params.model_fields_set & {"x", "y", "w", "h"}`.
- `tableau_set_dashboard_layout` builds its "no effect" note with `_ignored_note`; its
  replies stay the same.

## HOW

- Import `_place_zone` from `tableau_local_mcp.dashboard_xml` in `tools/dashboard_objects.py`
  (already there since step 6) and `_ignored_note` in `tools/dashboard_layout.py`.
- The filter card in a column keeps its own height (`filter` is in `_TEXT_LIKE`), so a
  filter without a size in a full column is added with a note, not refused (decision 4).

## ALGORITHM

None beyond step 6: both tools call `_place_zone`.

## DATA

Tool replies keep their head sentence (`Added filter zone 7 to 'Dash'.`), followed by the
notes of `_place_zone`.

## TESTS

`tests/tools/test_dashboard_place.py`. Each test asserts the place in the file (parent, last
child) and the form (`is-fixed`, `fixed-size`, `layout-strategy-id`):

- Decision 1: a filter and a container go to the end of a `vert` and of a `horz` container.
- Decision 2: `x`/`y` given to the filter tool in a column have no effect, and the reply
  names them.
- Decision 15:
  - A text without a size added to an even column: `distribute-evenly` is gone, the first
    chart is fixed at its share, the last chart fills the rest, and the reply has the "no
    longer even" note.
  - A filter without a size added to a column without any sizes (older version of this
    server): the same result, no new container.
- `tableau_set_dashboard_layout`: the existing "no effect" tests keep passing unchanged.

Schema and reply cases:

- Add schema cases `add_dashboard_object-in_container` and `add_dashboard_filter-in_container`
  (parent `3`, the `vert` container of `BASE_TWB` in `tests/schema_cases/schema_case.py`),
  each with an xpath on the new last child of zone 3.
- Add a reply case for one of them.
- Regenerate `tests/reply_snapshot.json` (`UPDATE_REPLY_SNAPSHOT=1`) and the tool snapshot
  (`UPDATE_TOOL_SNAPSHOT=1`), review the diffs, and rerun without the variables.

Integration: `tests/test_mcp_client.py` (tool list size). If it fails, follow the tool-list
rule in `summary.md` (section "Tool list") before writing one line to
`pr_info/.blocked.txt` and stopping.
