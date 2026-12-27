# Step 3: Label helper, labels of every tool, label tests

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) only. Write
`tests/test_tool_labels.py` first and see it fail, then add the helper and the labels. Regenerate and
review `tests/tool_snapshot.json`. One commit.

## WHERE

- `src/tableau_local_mcp/app.py` — `tool_labels`
- `src/tableau_local_mcp/tools/*.py` — 57 tools
- `tests/test_tool_labels.py` — new
- `tests/tool_snapshot.json` — regenerated
- `docs/architecture/architecture.md`

## WHAT

```python
def tool_labels(
    *, read_only: bool, destructive: bool, idempotent: bool, title: str | None = None
) -> ToolAnnotations:
    """Return the four MCP labels of a tool; openWorldHint is always False."""
    return ToolAnnotations(
        title=title, readOnlyHint=read_only, destructiveHint=destructive,
        idempotentHint=idempotent, openWorldHint=False,
    )
```

Use in a tool: `annotations=tool_labels(read_only=False, destructive=False, idempotent=True),`
(import with `from tableau_local_mcp.app import mcp, tool_labels`). A tool with an existing `title`
passes it as `title=`; no titles are added. Remove `ToolAnnotations` imports that become unused.

## HOW

Target values (prefix `tableau_` left out; `openWorldHint` false for all):

| read_only | destructive | idempotent | Tools |
|---|---|---|---|
| true | false | true | `analyze_visuals`, `describe_hyper_table`, `get_field_dependencies`, `list_actions`, `list_calculated_fields`, `list_custom_sql`, `list_dashboards`, `list_fields`, `list_filters`, `list_hyper_tables`, `list_parameters`, `list_sets`, `list_tooltips`, `list_worksheets`, `query_hyper`, `read_workbook_structure` |
| false | false | true | `add_action`, `add_alias`, `add_bin`, `add_calculated_field`, `add_datasource_filter`, `add_encoding`, `add_group`, `add_parameter`, `add_relative_date_filter`, `add_set`, `add_sort`, `add_table_calculation`, `add_worksheet_filter`, `convert_field_role`, `create_combo_chart`, `create_dashboard`, `create_worksheet`, `duplicate_worksheet`, `format_field`, `hide_field`, `modify_calculated_field`, `modify_connection`, `rename_dashboard`, `rename_worksheet`, `set_axis`, `set_dashboard_layout`, `set_dashboard_size`, `set_datasource_caption`, `set_default_aggregation`, `set_field_description`, `set_geo_role`, `set_legend`, `set_mark_type`, `set_tooltip`, `set_worksheet_format`, `set_worksheet_size`, `set_worksheet_title` |
| false | true | true | `save_workbook`, `add_totals`, `apply_theme`, `build_layout_tree`, `modify_parameter`, `modify_set`, `organize_folders`, `reorder_shelves`, `set_color_palette`, `remove_action`, `remove_annotation`, `remove_calculated_field`, `remove_dashboard`, `remove_datasource_filter`, `remove_encoding`, `remove_parameter`, `remove_reference_line`, `remove_set`, `remove_sort`, `remove_worksheet`, `remove_worksheet_filter` |
| false | true | false | `modify_dashboard`, `modify_worksheet` |
| false | false | false | `add_annotation`, `add_dashboard_container`, `add_dashboard_filter`, `add_dashboard_object`, `add_reference_line`, `swap_rows_cols` |

For each tool, compare its current annotations with this table:

- all four labels present and equal to the table → leave the tool untouched (25 tools);
- anything missing or different → switch to `tool_labels` (57 tools). Known wrong values:
  `destructiveHint` of `save_workbook`, `organize_folders`, `modify_parameter`; `idempotentHint` of
  `add_action`, `add_calculated_field`, `add_parameter`, `add_group`, `add_bin`, `add_set`,
  `set_tooltip`.

`tableau_query_hyper` is registered in `enable_query_tool()` (`tools/hyper.py`); its labels are
already right.

## ALGORITHM

Idempotence test:

```
unchanged = {}
for i, case in enumerate(CASES):
    path = tmp_path / str(i) / "case.twb";  filepath = start_case(case, path)
    run_call(case.tool, case.model, {**filepath, **case.args});  first = cached xml of path
    try: run_call(...same...)  except ToolFailure: pass;          second = cached xml of path
    name = case.tool.__name__;  unchanged[name] = unchanged.get(name, True) and first == second
assert unchanged == {name: idempotentHint of the registered tool `name` for name in unchanged}
```

Cached XML: `etree.tostring(state.context.workbooks[_check_path(str(path))])`.

## DATA

`ToolAnnotations` with all four hints set; `title` only where it exists today (`model_dump(exclude_none=True)`
in the snapshot therefore shows no `title: null`).

## TESTS

New `tests/test_tool_labels.py` (`schema_cases` is importable from `tests/`, as in
`tests/schema_cases/test_schema_cases.py`):

1. `test_every_tool_has_all_labels_and_read_only_matches(modifying_tools)`: `hyper.enable_query_tool()`,
   then for every tool of `asyncio.run(app.mcp.list_tools())`: the four hints are not `None`, and
   `readOnlyHint == (name not in modifying_tools and name != "tableau_save_workbook")`.
2. `test_idempotent_hint_matches_a_double_call(tmp_path)`: the algorithm above; one serial loop
   (about 6 s). `tableau_save_workbook` is not in `CASES`, so it is skipped by construction.

`destructiveHint` has no behaviour test; `tests/tool_snapshot.json` guards it.

Regenerate the interface snapshot: run `tests/test_tool_snapshot.py` with env var
`UPDATE_TOOL_SNAPSHOT=1` (it fails by design after writing), rerun without it. Review the diff with
`git diff tests/tool_snapshot.json`: only `annotations` entries may change, for the 57 tools. If any
`inputSchema` changes, write one line to `pr_info/.blocked.txt` and stop.

Slow or integration tests: none (no markers); test 2 runs every schema case twice.

Check the 600-line limit of the tool modules (`dashboards.py`, `filters_worksheet.py`,
`worksheets_manage.py` are close to it).

## Docs

`docs/architecture/architecture.md`: in the `app.py` bullet, name `tool_labels` (all four labels,
`openWorldHint` false). In "Rules", the annotations rule: tools set their labels through
`tool_labels` or a full `ToolAnnotations`; `readOnlyHint` and `idempotentHint` are checked by
`tests/test_tool_labels.py`, `destructiveHint` by the tool snapshot.
