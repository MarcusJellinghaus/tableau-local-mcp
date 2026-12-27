# Summary: Describe a workbook (#126)

One MCP tool, `tableau_describe_workbook`, and one command, `tableau-local-mcp describe <file>`,
describe what a user sees in a workbook and how it is built. The tool replaces four reading
tools (83 → 80 tools). The command writes the full description as Markdown with a stable order,
so that a pull request diff shows only real design changes.

Issue: #126 (read it in full; its decisions are numbered and referenced below as "D<n>").

## Architectural / design changes

- **New package `src/tableau_local_mcp/describe/`**, one new layer in `.importlinter` between
  `tools` and `hyper_engine | worksheet_view | extract_values`. Its modules import each other
  freely, as `checks/` does. It holds:
  - `sheets.py`: readers of a worksheet's filters (moved from `tools/filters.py`), tooltips
    (moved from `tools/tooltips.py`), shared filters and annotations;
  - `datasources.py`: readers that return data (dataclasses) for fields, calculated fields,
    parameters, sets and custom SQL, taken out of the tools that formatted straight from the
    XML; the connection text and datasource labels of the removed tools; later the new field
    parts (hidden, description, aliases, folder, group members);
  - `markdown.py`: the command's Markdown writer;
  - `command.py`: `run(argv) -> int` of `describe`.
- Reading (data) and writing (text) stay apart (#96): the tools and the Markdown writer call
  the same readers; there is no aggregate "workbook description" object.
- A **forbidden contract** in `.importlinter` keeps `describe` away from `app`,
  `extract_values` and `hyper_engine` (the layers already keep it away from `tools` and
  `server`), so the command starts fast and never loads the Hyper API.
- **`tools/describe_workbook.py`** holds the tool: overview, or details of a named sheet or
  dashboard. Only `_match` and `_fit_overview` move into it from the deleted
  `tools/analysis_visuals.py`. It calls `_overview_line`, `_detail_block` (`worksheet_view.py`),
  `_format_zone_block` and `_read_dashboard` (`dashboard_layout_xml.py`), which stay where they
  are, so the command can use them too.
- **Removed tools:** `tableau_read_workbook_structure`, `tableau_list_worksheets`,
  `tableau_list_dashboards`, `tableau_analyze_visuals` (D1). `ReadWorkbookInput` stays.
- **`datasource_info._shown_link`**: what the command may show of a web zone, image zone or URL
  action link (D15).
- **`__main__._COMMANDS`** gets `"describe": "tableau_local_mcp.describe.command"` (D12). The
  command reads the file with `workbook_io._read_twb_bytes` and `twb_writer.xml_parser` (D16)
  and writes UTF-8 with LF line ends through
  `sys.stdout.reconfigure(encoding="utf-8", newline="\n")` (verified by a probe on Windows).

## Choices this plan makes (open questions answered with the recommended option)

- The command shows an image zone's or link's local absolute path as its file name only
  (`_safe_path`), as connection paths are; http(s) links are shown in full unless D15 hides them.
- The tool's worksheet details also name shared filters ("shared with …"), from the same reader
  the command uses.
- The overview's count line is one workbook-wide line, as in the issue's example.
- If #204 is merged first, the shared-filter lookup goes into its `filter_groups.py` instead
  of `describe/sheets.py`.

## Steps (one commit each, order of D14)

1. `describe/` package and layer; filter and tooltip readers moved into `describe/sheets.py`.
2. Field and calculated-field readers in `describe/datasources.py`.
3. Parameter, set and custom SQL readers in `describe/datasources.py`.
4. Tool `tableau_describe_workbook`; the four tools removed.
5. Command `describe`: file reading, exit codes, output, workbook and datasource sections.
6. Command: worksheet, dashboard and action sections, shared filters, `_shown_link`.
7. Command: the new field parts (hidden, description, aliases, folder, group members).
8. Command: worksheet annotations.

## Files

Created:

- `src/tableau_local_mcp/describe/__init__.py`
- `src/tableau_local_mcp/describe/sheets.py`
- `src/tableau_local_mcp/describe/datasources.py`
- `src/tableau_local_mcp/describe/markdown.py`
- `src/tableau_local_mcp/describe/command.py`
- `src/tableau_local_mcp/tools/describe_workbook.py`
- Only if a module would pass the 600-line limit: `describe/datasource_parts.py` (step 3),
  `describe/markdown_sheets.py` (step 6), `describe/field_parts.py` (step 7)
- `tests/describe_samples.py` (builds the prepared workbooks in `tmp_path`; nothing committed)
- `tests/describe/test_describe_sheets.py`
- `tests/describe/test_describe_datasources.py`
- `tests/describe/test_describe_markdown.py`
- `tests/describe/test_describe_command.py`
- `tests/tools/test_describe_workbook.py`, `tests/tools/test_describe_workbook_details.py`

Modified:

- `.importlinter`, `docs/architecture/architecture.md`, `README.md`, `tests/LLM_TEST_PLAN.md`
- `src/tableau_local_mcp/__main__.py`, `src/tableau_local_mcp/app.py` (`INSTRUCTIONS`),
  `src/tableau_local_mcp/datasource_info.py`
- `src/tableau_local_mcp/tools/`: `filters.py`, `tooltips.py`, `workbook.py`, `calc_fields.py`,
  `parameters.py`, `sets.py`, `custom_sql.py`, `worksheets_manage.py`, `dashboards.py`,
  `dashboard_layout.py`, `dashboard_tree.py`
- Tests: `tests/test_datasource_info.py`, `tests/test_instructions.py`, `tests/test_tool_failures.py`, `tests/test_mcp_client.py`,
  `tests/test_server.py`, `tests/tool_snapshot.json`, `tests/description_snapshot.json`,
  `tests/tools/test_reply_sizes.py`, and the test files that call the removed tools
  (`tests/test_csv_workbook.py`, `tests/tools/test_actions.py`, `test_action_listing.py`,
  `test_calc_fields_compact.py`, `test_dashboards.py`, `test_dashboard_tree.py`,
  `test_dashboard_zones.py`, `test_parameters_compact.py`, `test_workbook.py`,
  `test_workbook_create.py`, `test_worksheets_create.py`, `test_worksheets_manage.py`)

Deleted:

- `src/tableau_local_mcp/tools/analysis_visuals.py`
- `dashboard_layout_xml._format_dashboard_overview` and its tests in
  `tests/test_dashboard_layout_xml.py`
- `tests/tools/test_analysis_visuals.py`, `tests/tools/test_analysis_visuals_compact.py` and
  `tests/tools/test_sheet_lists_compact.py` (their cases move to the two describe-workbook
  test files; the `tableau_list_actions` cases of `test_sheet_lists_compact.py` move to
  `tests/tools/test_action_listing.py`)
