# Summary: Compact replies of the tools that read and list (#96)

## Goal

Every reading tool gives the LLM what it needs for its next step and nothing more:
first an overview, then details on request. A shared stopping point ends a long reply
after a complete entry and says "N of M shown". The limit planned in #89 stays a safety net
that is rarely reached.

The full requirements are in issue #96; this file and the step files are the plan.

## Architectural / design changes

### New core module `reply_stop.py` (the stopping point)

It sits beside `server.py` and imports nothing from the package. It holds:

- the shared constants `STOP_CHARS = 20_000` and `STOP_LINES = 900`, closing line
  included, both below #89's limits (24,000 / 1,000). `LINE_CHARS = 1_000` is the wrap
  width of name and value lists, below #89's 4,000 per line;
- `_fit(entries, ...)`: joins complete entries until the next one would pass the stopping
  point and ends with `N of M shown, filter by <param>`, or `N of M shown` for a tool
  without a filter. The first entry is always shown whole;
- `_fit_groups(groups, ...)`: the same for grouped name lists such as `measures, real
  (201): Amount, …`. Groups keep their order when everything fits. When the stopping
  point is reached, the smallest group comes first, and the reply ends after a complete
  name;
- `_wrap(label, items)`: `label (N): a, b, …`, wrapped over several lines of at most
  `LINE_CHARS`;
- `_quoted(name)`: a name holding a comma is put in double quotes;
- `_matches(needle, *names)`: the `name` filter, a case-insensitive substring match with
  brackets removed on both sides.

Layer in `.importlinter`: the `app | state | xml_helpers | …` layer.

### New core module `worksheet_view.py` (the worksheet reader and formatter)

- `_analyze_worksheet` moves here from `tools/analysis_visuals.py` and keeps its dict;
  the data is still collected separately from formatting it, ready for #14.
- New formatters:
  - `_overview_line`: one line per worksheet, in readable form (`SUM(Amount)` from
    `_instance_label`, Measure Values with its measures from `_measure_values`);
  - `_detail_block`: the details of one sheet. Its header names every datasource the
    sheet depends on, by caption, as today's reply does. Shelves are in short form
    (`sum:Amount:qk`); the long form `[ds].[…]` is kept for table calculations and for
    fields of another datasource; reference line ids are shown;
  - `_short_ref` and `_readable_ref`: used by the formatters and by `tableau_list_filters`.
- Layer in `.importlinter`: `hyper_engine | worksheet_view`, because it imports
  `field_uses` and `field_reading`.

### Input models

- `DatasourceSelector` (`models_common.py`) gets `name: str | None`, used by
  `tableau_list_fields`, `tableau_list_calculated_fields` and `tableau_list_sets`. Its
  `datasource_name` description becomes "Datasource name (auto-selected if only one)".
- `tableau_list_parameters` gets its own `ListParametersInput` (`filepath: WorkbookPath`,
  `name`) in `tools/parameters.py`. `ReadWorkbookInput` stays unchanged for
  `tableau_read_workbook_structure`.

### Reply rules that hold across tools

- Plain lines, no Markdown headings, tables or bold.
- Sheets, dashboards and filters are read as direct children only
  (`./worksheets/worksheet`, `./dashboards/dashboard`), so the copies nested in a story
  are no longer listed.
- No match for `name` is a normal reply. Failures still raise `ToolFailure` and keep their
  "Available: …" lists.
- Value lists (set members, parameter values, filter values) are shown in full in the
  details; no cut at 10 or 5 values.
- Fields with equal captions show their internal names too.

### Simplifications chosen (KISS)

- The worksheet data stays a dict and is moved as it is, with no dataclass conversion.
- `tableau_list_filters`: with `worksheet_name`, the datasource filters shown are those of
  the datasources that sheet uses (its `datasource-dependencies`), with their full values.
- Viz in Tooltip shows in the details of `tableau_list_tooltips` only.
- The Hyper tools get no stopping point: `tableau_query_hyper` has `limit`, and #89 covers
  the rest.
- `set_xml._names` (at most 10 values) stays for the set-changing tools; only
  `tableau_list_sets` stops using it.
- `tableau_list_fields`: its number-format line lists each distinct format with its
  field count. A field's own format is in the details given with `name`.
- One size-budget test file with one shared synthetic workbook, rather than a budget in
  every test file.

## Files and modules

### Created

| Path | Purpose |
|---|---|
| `src/tableau_local_mcp/reply_stop.py` | Stopping point, wrapping, quoting, name matching |
| `src/tableau_local_mcp/worksheet_view.py` | Worksheet reader (moved) and its formatters |
| `tests/test_reply_stop.py` | Unit tests of `reply_stop` |
| `tests/test_worksheet_view.py` | Unit tests of the worksheet formatters |
| `tests/compact_workbook.py` | Builder of the synthetic workbook: one datasource with 203 plain and 40 calculated fields, sets, parameters, filters and 10 worksheets |
| `tests/tools/test_reply_sizes.py` | Size budget per reading tool (implemented size plus about 10 %) |
| `tests/tools/test_list_fields_compact.py` | `tableau_list_fields` overview, `name`, stopping point |
| `tests/tools/test_calc_fields_compact.py` | `tableau_list_calculated_fields` |
| `tests/tools/test_sets_compact.py` | `tableau_list_sets` |
| `tests/tools/test_parameters_compact.py` | `tableau_list_parameters` |
| `tests/tools/test_analysis_visuals_compact.py` | `tableau_analyze_visuals` overview, details, identifiers |
| `tests/tools/test_filters_compact.py` | `tableau_list_filters` |
| `tests/tools/test_tooltips_compact.py` | `tableau_list_tooltips` |
| `tests/tools/test_sheet_lists_compact.py` | `tableau_list_worksheets`, `tableau_list_dashboards`, `tableau_list_actions` |
| `tests/tools/test_hyper_compact.py` | The three Hyper tools |

### Modified

| Path | Change |
|---|---|
| `src/tableau_local_mcp/models_common.py` | `name` on `DatasourceSelector`, shorter `datasource_name` text |
| `src/tableau_local_mcp/tools/workbook.py` | `tableau_list_fields` |
| `src/tableau_local_mcp/field_columns.py` | `_datasource_fields` and `_field_labels`, shared by `tableau_list_fields` and `tableau_list_calculated_fields` |
| `src/tableau_local_mcp/tools/calc_fields.py` | `tableau_list_calculated_fields` |
| `src/tableau_local_mcp/tools/sets.py` | `tableau_list_sets` |
| `src/tableau_local_mcp/tools/parameters.py` | `ListParametersInput`, `tableau_list_parameters` |
| `src/tableau_local_mcp/tools/analysis_visuals.py` | Collector moved out, new reply |
| `src/tableau_local_mcp/tools/filters.py` | `tableau_list_filters` |
| `src/tableau_local_mcp/tools/tooltips.py` | `tableau_list_tooltips` |
| `src/tableau_local_mcp/tools/worksheets_manage.py` | `tableau_list_worksheets` |
| `src/tableau_local_mcp/tools/dashboards.py` | `tableau_list_dashboards` |
| `src/tableau_local_mcp/tools/actions.py` | `tableau_list_actions` |
| `src/tableau_local_mcp/tools/hyper.py` | The three Hyper tools |
| `src/tableau_local_mcp/tools/custom_sql.py` | Stopping point |
| `src/tableau_local_mcp/tools/field_dependencies.py` | Stopping point |
| `.importlinter` | Layers of the two new modules |
| `docs/architecture/architecture.md` | One line per new module, and the import rules |
| `README.md` | Tool lines that describe the old replies |
| `tests/tool_snapshot.json` | The `name` parameters (regenerate with `UPDATE_TOOL_SNAPSHOT=1`) |
| Existing tests that check today's Markdown | `test_workbook.py`, `test_sample_fields.py`, `test_calc_fields.py`, `test_calc_field_formulas.py`, `test_sets.py`, `test_parameters.py`, `test_analysis_visuals.py`, `test_filters.py`, `test_tooltips.py`, `test_worksheets_manage.py`, `test_dashboards.py`, `test_dashboard_zones.py`, `test_dashboard_tree.py`, `test_actions.py`, `test_action_listing.py`, `test_action_refs.py`, `test_hyper.py`, `test_hyper_extracts.py`, `test_worksheets_create.py`, `test_mcp_client.py` and others found by searching for the tool names |

New tests go into new files: several existing test files and tool modules are near the
600-line limit. A tool module must stay below 600 lines.

## Steps

1. `reply_stop.py`: the stopping point and its helpers
2. Stopping point in `tableau_list_custom_sql`
3. Stopping point in `tableau_get_field_dependencies`
4. `tableau_list_fields`: overview groups, `name` details; `name` on `DatasourceSelector`; size-budget test file
5. `tableau_list_calculated_fields`: names in groups, bins and groups labelled, `name` details
6. `tableau_list_sets`: one line per set, all members with `name`
7. `tableau_list_parameters`: own input model, one line per parameter, all values with `name`
8. Move the worksheet collector into `worksheet_view.py` (refactor, replies unchanged)
9. Worksheet formatters in `worksheet_view.py` and their unit tests (replies unchanged)
10. `tableau_analyze_visuals` overview and details with the formatters of step 9
11. `tableau_list_filters`
12. `tableau_list_tooltips`
13. `tableau_list_worksheets`
14. `tableau_list_dashboards`
15. `tableau_list_actions`
16. `tableau_list_hyper_tables`
17. `tableau_describe_hyper_table`
18. `tableau_query_hyper`

Every step is one commit: its tests, the code, the docstring and `README.md` lines of the
tools it changes, and all checks passing.
