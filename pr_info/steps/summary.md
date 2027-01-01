# Summary — #266: go-to-sheet and parameter actions, one filter for several worksheets

The issue is the specification, including the XML Tableau writes, the defaults and the
constraints. Read it first (`github_issue_view(266)`). This file adds the design.

## Goal

1. `add_action` gets the types `go-to-sheet` and `change-parameter`.
2. `add_worksheet_filter` gets `shared_worksheet_names`: one filter for several worksheets.

## Architectural / design changes

| Change | Why |
|---|---|
| Go-to-sheet's `sheet` param is read as a target in **one** place (`action_xml._target_params`) | rename, remove and listing of sheets and dashboards follow without further code; only the checker needs its own line |
| **One** function creates every action element (`action_xml._new_action` takes the tag) | numbering and `<actions>` order are written once |
| New core module `parameter_action.py` | field-on-sheet, type and aggregation rules of change-parameter; above `field_uses`, so it can reuse `_measure_values` |
| New core module `filter_sharing.py` | "replace a sheet's filter" and "put one filter on several sheets"; used by both filter tools |
| Shared filter is **one path**: a template `<filter>` is built or copied, then placed on every named sheet | no second code path for joining |
| List formatting moves from `tools/actions.py` to `action_describe.py` | makes room below the 600-line limit |

Layers (`.importlinter`): `filter_sharing` joins the layer of `dashboard_build`;
`parameter_action` joins the layer of `field_removal`. Tool count stays; no new dependency.

## Rules decided in planning

- **Field on a source sheet:** on Rows, Columns or the marks card, or a measure shown through
  Measure Values. A field used only in a filter doesn't count.
- A plain field name matches the sheet's use of the field in any aggregation. A typed
  `prefix:name:suffix` must be that exact form. Sheets that hold different forms → refused.
- Date parts (year, month, … of a date) can't feed a parameter; date truncations can.
- Aggregation words are those of `add_mark_property`; `none` is written `attr`. Left out:
  the sheet's aggregation, `attr` for a dimension and for an aggregated calculated field.
- Joining copies lists of values only. Top N and condition filters are refused (reading of
  "Shared filters start with lists of values"), so no other field definitions are copied.

## Files

Created:

- `src/tableau_local_mcp/parameter_action.py`
- `src/tableau_local_mcp/filter_sharing.py`
- `tests/tools/test_action_go_to_sheet.py`
- `tests/tools/test_action_parameter.py`
- `tests/tools/test_shared_filter_add.py`
- `tests/tools/test_shared_filter_join.py`

Modified:

- `src/tableau_local_mcp/`: `action_xml.py`, `action_describe.py`, `filter_groups.py`,
  `checks/references.py`, `tools/actions.py`, `tools/filters_worksheet.py`
- `.importlinter`, `docs/architecture/architecture.md`, `docs/workbook-structure.md`, `README.md`
- `tests/`: `schema_cases/cases_dashboards.py`, `schema_cases/cases_filters.py`,
  `schema_cases/reply_cases_dashboards.py`, `schema_cases/reply_cases_filters.py`,
  `reply_snapshot.json`, `tool_snapshot.json`, `description_snapshot.json`,
  `test_mcp_client.py`, `test_action_xml.py`, `test_filter_groups.py`,
  `checks/test_check_references.py`, `LLM_TEST_PLAN.md`, `llm_test_setups.py`,
  `llm_test_sheets.py`

## Notes for every step

- `docs/architecture/architecture.md` is at 600 lines, the file-size limit. Tighten existing
  text when adding; don't allowlist it.
- Snapshots: run pytest once with `env_vars={"UPDATE_TOOL_SNAPSHOT": "1"}` or
  `{"UPDATE_REPLY_SNAPSHOT": "1"}`, check the change, rerun without.
- `TOOL_LIST_LIMIT` (`tests/test_mcp_client.py`): if the size test fails, raise it to the new
  size. Keep descriptions short first.

## Steps

1. [Go-to-sheet action](step_1.md)
2. [Change-parameter action](step_2.md)
3. [Shared filter with values or "all"](step_3.md)
4. [Join an existing filter](step_4.md)
5. [Docs and LLM test cases](step_5.md)

## Open items for the owner

- The "Look in Tableau before the merge" boxes of the issue.
- Not seen in a Tableau file, so try these in Tableau too: a parameter action run from the menu
  (written without `<activation>`), and one on a true/false or date parameter (`clear-option`
  written without `value`).
- Veto if wrong: joining refuses Top N and condition filters.
