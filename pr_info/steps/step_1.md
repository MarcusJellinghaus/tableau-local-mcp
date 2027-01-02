# Step 1: server instructions and descriptions

## LLM prompt

> Implement step 1 of issue #268. Read `pr_info/steps/summary.md` and `pr_info/steps/step_1.md`.
> Write the tests first, then the change. Change no behaviour. Finish with the project's checks
> passing.

## WHERE

- `src/tableau_local_mcp/app.py` (`INSTRUCTIONS`)
- `src/tableau_local_mcp/tools/describe_workbook.py` (docstring of `describe_workbook`)
- `src/tableau_local_mcp/tools/calc_fields.py` (`formula` description of `AddCalculatedFieldInput`)
- `tests/test_instructions.py`, `tests/test_mcp_client.py`, `tests/description_snapshot.json`

## WHAT

**Instructions**, in this order: start, mission, parts and connections, saving, project folder,
closing Tableau. Keep them short. Do not name `read_xml` or `query_extract`.

```
Start with describe_workbook for .twb and .twbx, and with list_extract_tables for .hyper.
Design and improve Tableau dashboards in local workbook files, the way a person does in Tableau.
Look at data only as far as the design needs it.
A workbook holds data sources with their fields. Worksheets use the fields, and dashboards arrange
worksheets. Parameters hold single values the user can change, and actions connect the sheets of a
dashboard.
Edits stay in memory until save_workbook writes them. create_workbook writes its new file at once.
Files must lie in the project folder. Close the workbook in Tableau before editing it.
```

(One string joined with spaces, as today.)

**`describe_workbook` description** begins with exactly:

> Start here. Shows what is in a workbook: the names of all data sources, worksheets, dashboards
> and stories. Other tools need these names. With `sheet_name`: one sheet in detail. For fields,
> parameters and sets, use `list_fields`, `list_parameters` and `list_sets`.

It replaces the old first line. Keep the details that follow, but cut what the new opening repeats.
Write "data source" in the text you add. Keep the `Returns:` and `Raises:` sections.

**Formula example**: `'[Profit] / [Sales]'` → `'SUM([Profit]) / SUM([Sales])'`.

## HOW

- `TOOL_LIST_LIMIT` in `tests/test_mcp_client.py`: the list is exactly at the limit. Set it to the
  new measured size (the failing assertion of `test_tool_list_size_budget` shows it).
- Regenerate `description_snapshot.json`: run `tests/test_tool_snapshot.py` with the environment
  variable `UPDATE_TOOL_SNAPSHOT=1` (it fails on purpose), then run it again without.
  `tool_snapshot.json` must not change.

## ALGORITHM / DATA

None: text only.

## TESTS

- `tests/test_instructions.py`: replace `startswith(MISSION)` by
  `startswith("Start with describe_workbook for .twb and .twbx, and with list_extract_tables for .hyper.")`
  and `MISSION in instructions`. Keep the four tool names.
- `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`,
  `tests/tools/test_describe_workbook.py`
- Slow or integration tests: none.
