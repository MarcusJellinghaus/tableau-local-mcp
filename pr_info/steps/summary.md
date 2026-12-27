# Summary — #214: place objects inside the layout; title and parameter control as building blocks

## Goal

- The three add tools (`tableau_add_dashboard_object`, `tableau_add_dashboard_filter`,
  `tableau_add_dashboard_container`) can put a new zone at the end of a `horz`/`vert`
  container (`parent_zone_id`). Without a parent they work as today, and the reply says
  that the zone lies on top of the layout. `add_worksheet` of `tableau_modify_dashboard`
  gets the same note.
- `tableau_build_layout_tree` gets the node types `title` and `parameter`.
- `tableau_add_dashboard_filter` can show a parameter control (`parameter_name`).
- `tableau_remove_parameter` removes the parameter's controls instead of refusing.

The decisions are numbered as in issue #214 (1–16), and the step files refer to them by
number. Read the issue for the full text: `github_issue_view(214)`.

## Design (KISS)

The planner of #177 (`_plan` in `dashboard_sizing.py`) already gives every row of the issue's
"Sizes of a new child" table, provided the new child goes in **without a size**. No new sizing
logic is written. The changes:

| Where | Change |
|---|---|
| `dashboard_sizing.py` | `_TEXT_LIKE` also holds `parameter`, `color-legend`, `size-legend`, `shape-legend` (decision 16). `_set_child_size(..., share: int \| None, refuse: bool = True)`: `None` = the new child has no size. `refuse=False` turns an overflow refusal into a note. The reference-size note only when pixels were written |
| `dashboard_xml.py` | One shared helper `_place_zone`: finds the parent, the refusals of decision 3, appends the zone, sizes it through `_set_child_size`, and returns the reply notes (values without effect, hidden container, "no longer even", 1 px child, "on top"). `_ignored_note` is pulled out of `tableau_set_dashboard_layout` so both use it. `_remove_filter_zones`/`_filter_zones_note` become `_remove_board_zones`/`_board_zones_note` with a zone kind and a noun, for filter cards and parameter controls |
| `xml_helpers.py` | Gets `_parameter_column` and `_NO_PARAMETERS` from `tools/parameters.py` (tool modules can't import each other) |
| `dashboard_build.py` | `_NODE_KEYS` gets `"title": ()` and `"parameter": ("name",)`; `allow_title` and `_TITLE` go |
| `tools/dashboard_tree.py` | At most one title, counted after the build; warns when the old zones had a title and the new ones don't (decision 8) |
| `tools/parameters.py` | Removes the parameter's controls first, then calls `_remove_unused` as today. A refusal throws the working copy away, so nothing changes (decision 14). `field_removal.py` stays unchanged |
| add tools | `parent_zone_id`, `extra="forbid"`; the filter tool also takes `parameter_name`, with `worksheet_name`/`field_name` optional |

No new core module, no new import-linter layer, no change to `.importlinter`. The three add
tools move to a new tool module `tools/dashboard_objects.py` in step 4, a pure-move commit
before any logic change: `tools/dashboard_layout.py` (533 lines) would otherwise pass the
600-line limit. `server.py` imports the new module. No later step moves code; a step whose
source file would pass 600 lines writes `pr_info/.blocked.txt` and stops, so a further split
gets its own pure-move commit.

### Parameter control zone

```xml
<zone h='…' id='…' param='[Parameters].[Parameter 1]' type-v2='paramctrl' w='…' x='…' y='…' />
```

No `name`, no `mode`, no `<datasources>` entries: the minimal form opens in Tableau (issue,
"The parameter control in the file"). `_zone_kind` reads it as `parameter`.

### Tool list

`TOOL_LIST_LIMIT` (`tests/test_mcp_client.py`) is not raised. Each step keeps its new
description text short, so the tool list stays under the limit (812 characters left; this
issue needs roughly 640–740). #215, which frees about 2,150 characters, is still open, so
the margin is small.

Tool-list rule, for every step that changes a tool description: if `tests/test_mcp_client.py`
reports the tool list over `TOOL_LIST_LIMIT`,

1. shorten the step's own new texts;
2. then shorten the existing descriptions (tool docstrings and field descriptions) of the
   tools the steps of this issue touch: the three add tools, `tableau_set_dashboard_layout`,
   `tableau_modify_dashboard`, `tableau_build_layout_tree` and `tableau_remove_parameter`.
   Keep what a caller needs to use the tool correctly, and regenerate the tool snapshot;
3. only if that still can't bring it under the limit, write one line to
   `pr_info/.blocked.txt` and stop.

## Files

Modified:

- `src/tableau_local_mcp/dashboard_sizing.py`
- `src/tableau_local_mcp/dashboard_xml.py`
- `src/tableau_local_mcp/xml_helpers.py`
- `src/tableau_local_mcp/dashboard_build.py`
- `src/tableau_local_mcp/tools/dashboard_layout.py` (the three add tools leave it in step 4;
  `tableau_set_dashboard_layout` uses `_ignored_note`)
- `src/tableau_local_mcp/server.py` (imports `tools/dashboard_objects.py`)
- `src/tableau_local_mcp/tools/dashboards.py`
- `src/tableau_local_mcp/tools/dashboard_tree.py`
- `src/tableau_local_mcp/tools/parameters.py`
- `src/tableau_local_mcp/tools/filters_worksheet.py` (renamed helpers only)
- `tests/schema_cases/cases_dashboards.py`, `tests/schema_cases/reply_cases_dashboards.py`
- `tests/reply_snapshot.json`, `tests/tool_snapshot.json` (and the description snapshot it
  writes)
- `tests/tools/test_dashboard_title.py`, `tests/tools/test_parameter_remove.py`
- `docs/architecture/architecture.md`, `README.md`, `tests/LLM_TEST_PLAN.md`

Created:

- `src/tableau_local_mcp/tools/dashboard_objects.py`: the three add tools, moved in step 4
- `tests/test_dashboard_sizing_add.py`: `_set_child_size` without a size (the sizes table)
- `tests/tools/test_dashboard_own_height.py`: legends keep their height (decision 16)
- `tests/tools/test_dashboard_place.py`: parent container, refusals, notes (decisions 1–6,
  15)
- `tests/tools/test_parameter_control.py`: the control on dashboards (decisions 9, 10, 12)
- `tests/tools/test_layout_tree_nodes.py`: `title` and `parameter` nodes (decisions 7, 8, 11)

`test_dashboard_bounds.py` (592) and `test_dashboard_layout.py` (571) get no new tests.

## Steps

1. Move the parameter lookup to `xml_helpers.py`
2. Legends and parameter controls keep their own height in a column (decision 16)
3. `_set_child_size` for a new child without a size
4. Move the three add tools to `tools/dashboard_objects.py` (pure move)
5. `extra="forbid"` on the three add models
6. `_place_zone`, `_ignored_note` and `parent_zone_id` in `tableau_add_dashboard_object`
   (decisions 1–4)
7. `parent_zone_id` in the filter and container tools, `_ignored_note` in
   `tableau_set_dashboard_layout`, schema and reply cases (decisions 1, 2, 15)
8. The "on top" note (decisions 5, 6) and `_TITLE_NOT_SHOWN`
9. Parameter control in `tableau_add_dashboard_filter` (decisions 9, 10, 12)
10. `title` node in the layout tree (decisions 7, 8)
11. `parameter` node in the layout tree (decision 11)
12. Removing a parameter removes its controls (decisions 13, 14)
13. README and LLM test plan

## Open items for the owner

Look in Tableau on the issue's branch before the merge (issue #214, "Tests"):

- an object added to a row and to a column
- an object added to an even column (decision 15)
- the height of a legend without a size in a column (decision 16), not measured yet
- a title in a rebuilt dashboard
- a parameter control

## Deliberate deviations from the issue's hints

- `field_removal.py` is not changed. The tool removes the controls before the check, which
  gives decisions 13 and 14 without matching uses by the text of their place. So the case
  `phone-layout-control` in `tests/test_field_removal_refusal.py` stays: it tests
  `_refuse_if_used`, which is unchanged.
- No separate wording in `_overflow`. `_place_zone` catches the refusal of
  `_set_child_size` and raises its own message for the add tools.
