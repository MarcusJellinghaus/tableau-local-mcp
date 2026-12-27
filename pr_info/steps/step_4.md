# Step 4: Tool `tableau_describe_workbook`; the four replaced tools removed

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 4 only. Add the tool and
remove `tableau_read_workbook_structure`, `tableau_list_worksheets`, `tableau_list_dashboards`
and `tableau_analyze_visuals` in the same commit: the tool list has only 106 characters free,
so the new tool fits only once the four are gone. Issue #126, D1–D4, D7 and "To update",
lists every text and test to change. Tests first. One commit.

## Precondition

If `src/tableau_local_mcp/filter_groups.py` exists (#204 merged), put `_shared_sheets` there
instead of in `describe/sheets.py`, and import it from there.

## WHERE

- Create `src/tableau_local_mcp/tools/describe_workbook.py`.
- Delete `src/tableau_local_mcp/tools/analysis_visuals.py`.
- Change `src/tableau_local_mcp/dashboard_layout_xml.py` (delete
  `_format_dashboard_overview`, see HOW).
- Change `src/tableau_local_mcp/describe/sheets.py` (`_shared_sheets`),
  `src/tableau_local_mcp/describe/datasources.py` (moved `_connection_text`,
  `_datasource_names`).
- Change `src/tableau_local_mcp/tools/workbook.py` (remove `tableau_read_workbook_structure`,
  `_section`; move `_connection_text` to `describe/datasources.py`, `_datasource_lines` to the
  new tool module), `tools/worksheets_manage.py` (remove `ListWorksheetsInput`,
  `_datasource_names` (moved), `_sheet_line`, `tableau_list_worksheets`), `tools/dashboards.py`
  (remove `ListDashboardsInput`, `tableau_list_dashboards`).
- Texts that name a removed tool: `app.py` `INSTRUCTIONS` ("Start with
  tableau_describe_workbook for .twb and .twbx, …"); `tools/calc_fields.py` (description of
  `tableau_list_calculated_fields`, docstring of `_calc_columns`: "as the workbook overview
  counts them"); `tools/dashboards.py` (`tableau_modify_dashboard`, docstring of
  `tableau_create_dashboard`); `zone_id` in `tools/dashboard_layout.py`; the docstring in
  `tools/dashboard_tree.py`. Find all with a search for the four names in `src/`.
- Docs: tool count 83 → 80 and tool names in `README.md` and
  `docs/architecture/architecture.md`; in `tests/LLM_TEST_PLAN.md` the coverage table.

## WHAT

```python
class DescribeWorkbookInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    name: str | None = Field(default=None, description=(
        "A worksheet, dashboard or story to show in detail. If omitted, an overview."))

@mcp.tool(name="tableau_describe_workbook",
          annotations=tool_labels(read_only=True, destructive=False, idempotent=True))
async def tableau_describe_workbook(params: DescribeWorkbookInput) -> str: ...

# describe/sheets.py
def _shared_sheets(root: etree._Element, ws: etree._Element,
                   filt: etree._Element) -> list[str]: ...
# describe/datasources.py (moved)
def _connection_text(conn: ConnectionInfo) -> str: ...
def _datasource_names(root: etree._Element) -> dict[str, str]: ...
```

Tool module helpers: `_match(elems, name)` and `_fit_overview(groups, tail, hint, head="")`
(moved from `analysis_visuals.py`, `head` added: lines always shown first and not counted),
`_datasource_lines(info)` (moved from `tools/workbook.py`), `_dashboard_line(root, db)`,
`_sheet_line(root, ws, info, instances, hidden, labels)`, `_action_phrase(desc)`,
`_count_line(root)`.

## HOW

Overview (no `name`), groups set apart by a blank line:

```
Saved by Tableau 2026.1.0 (file format 18.1)                  <- head, as the removed tool
demo: textscan demo.csv, with extract, 1 calculated field     <- head, _datasource_lines
Dashboard Overview "Sales 2025", 1000×800: Regions, Products; filter Region; click on Regions filters Products
Story Tour, automatic: Overview
Regions: Region × SUM(Amount); Bar; color Product; filters Order Date
Returns (hidden, datasource Returns): …
5 fields, 1 of them calculated; 1 parameter                   <- tail, always shown
```

- Dashboard line: `Dashboard` or `Story`, name, `"title"` only when `_has_title_zone` and the
  title text (`_runs_text` of `layout-options/title`) is not empty, size (`_read_dashboard`),
  then `; `-joined parts left out when empty: sheets (`_dashboard_sheets`), `filter <captions>`
  (filter zones, `_field_caption` of `param`), action phrases.
- `_action_phrase`: `<click|hover|menu> on <sources> <filters|highlights|opens a link|goes to|
  sets a parameter|changes a set> <targets>`, from `_describe_action`; an action belongs to a
  dashboard when one of its sources is the dashboard or one of its sheets.
- Sheet line: `_overview_line`; after the name, in parentheses, `hidden` (`_is_hidden` of its
  worksheet window) and `datasource <label>` (only when the workbook has several datasources
  besides Parameters; label from `_datasource_names`).
- Count line: fields of all datasources but Parameters (`_read_fields`); `, N of them
  calculated` left out when 0; `; N parameter(s)` left out when 0.
- Cut with `_fit_overview(groups, tail, "name", head=…)`; empty workbook: "No worksheets,
  dashboards or actions." as today.
- `dashboard_layout_xml._format_dashboard_overview` loses its only callers
  (`analysis_visuals.py`, `tableau_list_dashboards`), and its form (`<name> W×H, N zones, M
  sheets`) is not the new dashboard line. Delete it, together with its two tests in
  `tests/test_dashboard_layout_xml.py` (the story case and the `Overview 1200×900, 3 zones,
  1 sheets` case), so vulture finds no dead code.

With `name`: `_match` on top-level worksheets and on dashboards (stories included); both when
both match (D4). A worksheet: `_detail_block(root, info, measures)` plus, when its filters are
shared, a line `shared filters: <field> with <sheet>, …`. A dashboard: `_format_zone_block` plus
`actions:` lines (`_action_phrase`). None found → `ToolFailure("'<name>' is no worksheet,
dashboard or story. Worksheets: …; dashboards: …")`. Cut with `_fit(blocks, sep="\n\n",
hint="name")`.

## ALGORITHM

```
_shared_sheets(root, ws, filt):
    group = filt.get("filter-group")
    if not group: return []
    # Equal filter-group numbers meaning one shared filter is Tableau knowledge, not proven here.
    return [o.name for o in root.findall("./worksheets/worksheet") if o is not ws
            and any(f.get("filter-group") == group for f in _sheet_filters(o))]
```

## DATA

The tool returns text. `_shared_sheets` returns sheet names in document order.

## TESTS

- `tests/describe_samples.py` (new helper, used by steps 4–8): builds, from a copy of
  `demo.twbx` in `tmp_path`, a dashboard with nested containers, a filter card and a filter
  action, through the server's tools (`run_tool` fixture: `tableau_create_worksheet`,
  `tableau_create_dashboard`, `tableau_build_layout_tree`, `tableau_add_dashboard_filter`,
  `tableau_add_action`). Nothing is committed.
- The tests of the new tool are split over two files, so neither passes 600 lines:
  - `tests/tools/test_describe_workbook.py` (new), the overview: `demo.twbx` and the
    prepared dashboard (lines as above, the issue's example form); a hidden sheet; the
    datasource label only with several datasources, the internal name when captions
    repeat; title only with a title zone; a cut overview ends with "filter by name". Ported
    here: the structure cases of `tests/tools/test_workbook.py` (release line, connections,
    extract state, secrets hidden, parameters; removed from that file) and the worksheet
    and dashboard cases of `tests/tools/test_sheet_lists_compact.py`.
  - `tests/tools/test_describe_workbook_details.py` (new), the details: a sheet
    (reference line ids, sorts, short-form fields), a dashboard (zone ids, positions,
    action lines); a sheet and a dashboard of one name both shown; shared filters on two
    sheets; unknown name fails. Ported here: every case of
    `tests/tools/test_analysis_visuals.py` and `tests/tools/test_analysis_visuals_compact.py`.
  - The `tableau_list_actions` cases of `test_sheet_lists_compact.py` (`_action_dashboard`,
    `_filter_action`, `_actions_workbook`, `_actions`, `_REGION`, `_MAPPING`,
    `_FOUR_ACTIONS` and the tests after them, about line 187 to the end) test a tool that
    stays: move them unchanged to `tests/tools/test_action_listing.py` (or, if that file
    would pass 600 lines, to a new `tests/tools/test_action_listing_compact.py`), together
    with the helpers and imports they need (`_workbook`, `_sheet`, the import of
    `action_xml._mapping_expression`); `_workbook` and `_sheet` are then copied, as the
    overview cases need them too. They go
    neither into the describe-workbook tests nor away.
  - Only then delete `test_analysis_visuals.py`, `test_analysis_visuals_compact.py` and
    `test_sheet_lists_compact.py`; the ported cases prove everything the removed tools
    showed is still there.
- `tests/describe/test_describe_sheets.py`: `_shared_sheets` (group shared by three sheets, a
  number only one sheet has, no number, story copies ignored).
- Change the tests that call a removed tool: `tests/test_csv_workbook.py`,
  `tests/tools/test_actions.py`, `test_action_listing.py`, `test_calc_fields_compact.py`,
  `test_dashboards.py`, `test_dashboard_tree.py`, `test_dashboard_zones.py`,
  `test_parameters_compact.py`, `test_workbook.py`, `test_workbook_create.py`,
  `test_worksheets_create.py`, `test_worksheets_manage.py`: call `tableau_describe_workbook`.
- `tests/tools/test_reply_sizes.py`: remove the budgets of `tableau_analyze_visuals`,
  `tableau_list_worksheets`, `tableau_list_dashboards`; add one for
  `tableau_describe_workbook` (measured on the same workbook as the others).
- `tests/test_instructions.py`, `tests/test_tool_failures.py`: the new tool instead of the old.
- `tests/test_mcp_client.py`, `tests/test_server.py`: `EXPECTED_TOOL_COUNT = 80`;
  `TOOL_LIST_LIMIT` stays 88_000.
- Regenerate `tests/tool_snapshot.json` and `tests/description_snapshot.json` with
  `UPDATE_TOOL_SNAPSHOT=1`; review the diff.
- Slow or integration tests: `tests/test_mcp_client.py` and `tests/test_server.py` (they start
  the server).
