# Step 5: Tool texts, snapshots and docs

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step only (`pr_info/steps/step_5.md`).
One commit, with all checks passing. Keep the new texts short: all tool texts share
`TOOL_LIST_LIMIT` (88,000 characters in `tests/test_mcp_client.py`), and about 86,200 are
already used. If the texts don't fit without raising the limit, write one line to
`pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_objects.py`: the description of
  `AddDashboardFilterInput.worksheet_name`
- `src/tableau_local_mcp/tools/dashboard_tree.py`: the description of `BuildLayoutTreeInput.layout_tree`
- `tests/tool_snapshot.json`
- `README.md`, `docs/architecture/architecture.md`, `docs/workbook-structure.md`

## WHAT

Texts:
- `worksheet_name`: "Worksheet on the dashboard with the filter or legend"
- `layout_tree`: "'filter' ('worksheet' and 'field'; the worksheet must filter on the field and
  be in the tree)" and the legend nodes "('worksheet', also in the tree)"

Snapshot: regenerate `tests/tool_snapshot.json` with `UPDATE_TOOL_SNAPSHOT=1`, review the diff,
and rerun without it.

Docs:
- `README.md`:
  - `tableau_add_dashboard_filter`: the worksheet must already be on the dashboard.
  - `tableau_build_layout_tree`: a filter or legend node needs its worksheet in the tree; an
    unsized blank in a column takes only the room that is left.
  - `tableau_modify_dashboard`: removing a sheet's last zone also removes its legends and filter
    cards.
- `docs/architecture/architecture.md`:
  - `dashboard_xml`: `_SHEET_CONTROLS` and `_refuse_off_board`.
  - `dashboard_sizing`: the last unsized blank fills the rest in a column with content and no
    free sheet.
  - `dashboard_build`: the check after the build.
  - `checks/`: the off-board finding.
- `docs/workbook-structure.md`:
  - Remove "a legend as its own zone (#236)" from the things without a tool.
  - The row "Add a filter card or parameter control" names `worksheet_name` with `legend_type`
    and says the worksheet must be on the dashboard.

## TESTS

The snapshot tests (`tests/test_tool_snapshot.py`) and the tool-list size test
(`tests/test_mcp_client.py`) must pass. No new tests.

Slow or integration tests: none.
