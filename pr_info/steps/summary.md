# Summary: tools that explain themselves (issue #268, epic #262, takes over #261)

## Goal

An LLM that knows nothing about this server finds the right tool, and a person can install and use
it without reading the code. No tool changes what it does to a workbook.

1. Server instructions and the `describe_workbook` description say where to start.
2. Errors that leave the LLM without a next step name one (name taken, groups a to j).
3. The README is reordered and fixed; the tool list moves to `docs/tools.md`.

## Architectural / design changes

- **No new module, layer or tool.** The tool list, the input schemas and `tool_snapshot.json` stay.
- **One shared constant** in `replies.py`: `_FIELD_NAMES_HINT = "list_fields shows the names."`.
  `replies` is in a low import layer, so every module that resolves fields can import it. All other
  hints are plain literals next to their message.
- **Fixed texts, no type detection.** `remove_calculated_field` and `modify_calculated_field` name
  all fitting tools in one sentence instead of finding out what the name is.
- **Fewer duplicate finders.** Private worksheet and dashboard search loops are replaced by
  `sheet_lookup.py`. Effect: these tools now accept a name in another letter case. After the lookup
  the tool sets `params.worksheet_name` / `params.dashboard_name` to the element's own name, so all
  later writes and replies are right without editing each use.
- **`docs/tools.md` is guarded by a test** against `tests/tool_snapshot.json`.

## Rules for every step

- Existing messages keep their wording; each gets an added sentence. Do not rewrite them.
- Many tests compare messages in full or expect them to end there. Search `tests/` for the old text
  and update it.
- Files and several test files are close to 600 lines (`xml_helpers.py` has 596). New tests for
  the errors go into the new file `tests/test_next_steps.py`.
- Do not change the messages in `bin_values.py`, damaged-file messages, pydantic errors,
  "File not found", messages that already name the allowed values, or
  "No parameters found in this workbook.". Normal "no match" replies stay
  (`list_fields` with an unknown name included).
- No description except that of `save_workbook` names `save_workbook`; none names `query_extract`.

## Steps

| Step | Content |
|---|---|
| [1](step_1.md) | Server instructions, `describe_workbook` description, formula example, size limit |
| [2](step_2.md) | Name already taken (sheet, dashboard, story, group g) |
| [3](step_3.md) | Worksheet or dashboard not found (a) |
| [4](step_4.md) | Field not found (b, c) |
| [5](step_5.md) | Set, dashboard item or container not found (d) |
| [6](step_6.md) | Nothing to remove (e) |
| [7](step_7.md) | A field must be on Color, Size or Shape first (f) |
| [8](step_8.md) | Calculated field tools on something else (h, and j for `modify_calculated_field`) |
| [9](step_9.md) | Comma in a name (i) and the other errors of j |
| [10](step_10.md) | `docs/tools.md` with its test |
| [11](step_11.md) | README order and fixes |

## Files created

- `tests/test_next_steps.py`
- `tests/test_tools_page.py`
- `docs/tools.md`

## Files modified

`src/tableau_local_mcp/`:
`app.py`, `replies.py`, `xml_helpers.py`, `worksheet_xml.py`, `dashboard_xml.py`,
`dashboard_build.py`, `formula_fields.py`, `action_fields.py`, `parameter_action.py`,
`action_xml.py`, `value_places.py`, `legend_xml.py`

`src/tableau_local_mcp/tools/`:
`describe_workbook.py`, `calc_fields.py`, `parameters.py`, `actions.py`, `workbook.py`,
`groups_bins.py`, `sets.py`, `sorts.py`, `formatting.py`, `annotations.py`, `encodings.py`,
`color_palette.py`, `themes.py`, `dashboard_tree.py`, `dashboards.py`, `dashboard_items.py`,
`dashboard_item_modify.py`, `field_organization.py`, `field_properties.py`,
`field_dependencies.py`, `filters_datasource.py`, `filters_worksheet.py`,
`worksheet_shelves.py`, `worksheets_combo.py`, `worksheets_create.py`, `tooltips.py`

Tests and docs:
`tests/test_instructions.py`, `tests/test_mcp_client.py` (`TOOL_LIST_LIMIT`),
`tests/description_snapshot.json`, existing tests that compare changed messages, `README.md`,
`docs/architecture/architecture.md`
