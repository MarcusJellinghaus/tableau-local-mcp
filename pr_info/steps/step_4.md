# Step 4: remove the five old field property tools

Read `pr_info/steps/summary.md` first. Step 3 added `tableau_set_field_properties`; the server
has 81 tools. After this step it has 76.

Removing a tool breaks every test, count, message and snapshot that names it, so they all
change in this one step.

## LLM prompt

> Implement step 4 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_4.md`:
> remove the five old tools from `tools/field_properties.py`, update the messages that name
> `tableau_hide_field`, and adapt every test, count, schema case and snapshot that names the
> old tools. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/tools/field_properties.py`
- `src/tableau_local_mcp/field_lookup.py` (`_check_sheet_fields` message)
- `src/tableau_local_mcp/checks/report.py` (`HINTS["hidden-field"]`)
- Tests: the files listed under TESTS.

## WHAT

Removed: `tableau_hide_field`, `tableau_set_field_description`,
`tableau_set_default_aggregation`, `tableau_convert_field_role`, `tableau_set_geo_role` and
their input models. The `ignore_case` keyword of `_target_column` goes: its only caller always
ignores case. Kept: `_target_column`, `_sheets_using`, `_MAX_SHEETS`, the hidden refusal
helper, the aggregation and geographic maps. The module docstring names the one tool.

## HOW

- Messages: `_check_sheet_fields` → `Unhide it first with tableau_set_field_properties
  (hidden=false).`; `HINTS["hidden-field"]` → `tableau_set_field_properties with hidden=false`.
- Search `src/` and `tests/` for each old tool name before finishing; none may remain outside
  `README.md`, `docs/` and `tests/LLM_TEST_PLAN.md` (step 5).

## ALGORITHM

none

## DATA

Nothing changes shape.

## TESTS (write first)

Adapt (replace old tool calls by the new tool, same checks):

- `tests/tools/test_field_properties.py`: remove the old-tool tests; a check they make that
  the step 3 tests of `tableau_set_field_properties` in the same file don't, is rewritten for
  the new tool. The file stays: it mirrors `tools/field_properties.py`.
- `tests/tools/test_sample_fields.py`, `tests/tools/test_sample_field_lookups.py`,
  `tests/tools/test_hidden_fields.py` (message text), `tests/tools/test_measure_prefixes.py`
- `tests/test_mcp_client.py` (`EXPECTED_TOOL_COUNT = 76`, the `description` property check now
  on `tableau_set_field_properties`), `tests/test_server.py` (`EXPECTED_TOOL_COUNT = 76`),
  `tests/test_xml_helpers.py`, `tests/test_tool_failures.py`, `tests/describe_samples.py`
- `tests/checks/test_check_hints.py`, `tests/checks/test_check_field_forms.py`
- Schema cases: remove the hide, description, aggregation, role and geo role cases from
  `tests/schema_cases/cases_datasource.py`; any check they make that the cases of step 3 in
  `cases_field_properties.py` don't, moves there. `reply_cases_fields.py`: the role reply and
  the two save cases use the new tool.
- Snapshots: regenerate `tests/tool_snapshot.json`, `tests/description_snapshot.json`
  (`UPDATE_TOOL_SNAPSHOT=1`) and `tests/reply_snapshot.json` (`UPDATE_REPLY_SNAPSHOT=1`), then
  review the diff (only the removed tools and the changed cases) and rerun without the
  variables.
- `TOOL_LIST_LIMIT` (`tests/test_mcp_client.py`): if step 3 raised it, set it back to
  88,000 and remove step 3's comment. `test_tool_list_size_budget` then checks that the
  76-tool list fits under 88,000.

Slow or integration tests: `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`,
`tests/schema_cases/` (schema, pair and reply snapshot tests).
