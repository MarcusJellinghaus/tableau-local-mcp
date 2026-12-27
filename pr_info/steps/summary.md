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

No new module, no new import-linter layer, no change to `.importlinter`. If
`tools/dashboard_layout.py` passes 600 lines in step 5, the three add tools move to a new
`tools/dashboard_objects.py` in that step (pure move, `server.py` imports it).

### Parameter control zone

```xml
<zone h='…' id='…' param='[Parameters].[Parameter 1]' type-v2='paramctrl' w='…' x='…' y='…' />
```

No `name`, no `mode`, no `<datasources>` entries: the minimal form opens in Tableau (issue,
"The parameter control in the file"). `_zone_kind` reads it as `parameter`.

### Tool list

`TOOL_LIST_LIMIT` (`tests/test_mcp_client.py`) is not raised. Each step keeps its new
description text short, so the tool list stays under the limit (812 characters left; this
issue needs roughly 640–740).

## Files

Modified:

- `src/tableau_local_mcp/dashboard_sizing.py`
- `src/tableau_local_mcp/dashboard_xml.py`
- `src/tableau_local_mcp/xml_helpers.py`
- `src/tableau_local_mcp/dashboard_build.py`
- `src/tableau_local_mcp/tools/dashboard_layout.py` (or, if over 600 lines, split into a new
  `src/tableau_local_mcp/tools/dashboard_objects.py`, with `server.py` importing it)
- `src/tableau_local_mcp/tools/dashboards.py`
- `src/tableau_local_mcp/tools/dashboard_tree.py`
- `src/tableau_local_mcp/tools/parameters.py`
- `src/tableau_local_mcp/tools/filters_worksheet.py` (renamed helpers only)
- `tests/schema_cases/cases_dashboards.py`, `tests/schema_cases/reply_cases_dashboards.py`
- `tests/reply_snapshot.json`, `tests/tool_snapshot.json` (and the description snapshot it
  writes)
- `tests/tools/test_dashboard_title.py`, `tests/tools/test_parameter_remove.py`
- `docs/architecture/architecture.md`, `README.md`, `tests/LLM_TEST_PLAN.md`

Created (tests only):

- `tests/test_dashboard_sizing_add.py`: `_set_child_size` without a size (the sizes table)
- `tests/tools/test_dashboard_own_height.py`: legends keep their height (decision 16)
- `tests/tools/test_dashboard_place.py`: parent container, refusals, notes (decisions 1–6)
- `tests/tools/test_parameter_control.py`: the control on dashboards (decisions 9, 10, 12)
- `tests/tools/test_layout_tree_nodes.py`: `title` and `parameter` nodes (decisions 7, 8, 11)

`test_dashboard_bounds.py` (592) and `test_dashboard_layout.py` (571) get no new tests.

## Steps

1. Move the parameter lookup to `xml_helpers.py`
2. Legends and parameter controls keep their own height in a column (decision 16)
3. `_set_child_size` for a new child without a size
4. `extra="forbid"` on the three add models
5. `parent_zone_id` in the three add tools (decisions 1–4)
6. The "on top" note (decisions 5, 6) and `_TITLE_NOT_SHOWN`
7. Parameter control in `tableau_add_dashboard_filter` (decisions 9, 10, 12)
8. `title` node in the layout tree (decisions 7, 8)
9. `parameter` node in the layout tree (decision 11)
10. Removing a parameter removes its controls (decisions 13, 14)
11. README, LLM test plan and the list of things to look at in Tableau

## Deliberate deviations from the issue's hints

- `field_removal.py` is not changed. The tool removes the controls before the check, which
  gives decisions 13 and 14 without matching uses by the text of their place. So the case
  `phone-layout-control` in `tests/test_field_removal_refusal.py` stays: it tests
  `_refuse_if_used`, which is unchanged.
- No separate wording in `_overflow`. `_place_zone` catches the refusal of
  `_set_child_size` and raises its own message for the add tools.
