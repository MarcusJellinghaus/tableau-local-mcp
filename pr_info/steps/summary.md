# Summary: #245 — rename, join and split the tools in one release; server name `tableau`

Issue #245 (epic #213). Each tool does one job that fits in one sentence, and no two
tools do the same thing. **76 tools become 66** (the SQL tool, off by default, not
counted). Every tool and input gets its final name, the prefix `tableau_` goes, and the
recommended server name becomes `tableau`.

The issue text is the specification. This plan says *how* and *in which order*; where it
is silent, the issue decides.

## Order

Steps follow the issue: **A** worksheets → **B** dashboards → **C** fields → **D** rules
for inputs → **E** mechanical renames. E comes last, so nothing is renamed twice and no
behaviour change hides in snapshots that change completely in E.

| Step | Content | Tools after |
|---|---|---|
| 1 | A1 `tableau_modify_shelves` (joins `reorder_shelves`, `swap_rows_cols`, shelf inputs of `modify_worksheet`) | 75 |
| 2 | A2 `tableau_modify_worksheet` (joins `rename_worksheet`, `set_worksheet_title`, `set_worksheet_size`, `set_mark_type`) | 71 |
| 3 | B1 `tableau_add_dashboard_item` (joins `add_dashboard_object`, `add_dashboard_container`, `add_dashboard_filter`, adding a sheet with `modify_dashboard`) | 69 |
| 4 | B2 `tableau_remove_dashboard_item` (out of `modify_dashboard`) | 70 |
| 5 | B3 `tableau_modify_dashboard_item` (today `set_dashboard_layout`) | 70 |
| 6 | B4 `tableau_modify_dashboard` (joins `rename_dashboard`, `set_dashboard_size`) | 68 |
| 7 | B5 `tableau_modify_dashboard_layout` (today `build_layout_tree`) with the item words | 68 |
| 8 | C1 `tableau_add_calculated_field` joins `add_table_calculation`; `compute_using` | 67 |
| 9 | C2 `compute_using` in `tableau_modify_calculated_field` | 67 |
| 10 | C3 `tableau_list_fields` joins `list_calculated_fields` | 66 |
| 11 | D1 unknown inputs refused in every input model (rule 2) | 66 |
| 12 | D2 explicit `remove_all` in the five remove tools | 66 |
| 13 | D3 "left out keeps": `add_totals`, `apply_theme` | 66 |
| 14 | D4 empty values refused: `set_tooltip`, `modify_parameter`, `set_axis`, `set_legend`, `apply_theme` | 66 |
| 15 | E1 the 17 real tool renames and `query_extract`, at once without `tableau_`; tools recognised without the prefix | 66 |
| 16 | E2 the other tools lose `tableau_`; Python function = tool name; prefix check in `test_server.py` | 66 |
| 17 | E3 `filepath` → `file_path`, `datasource_name` → `data_source_name`: shared models, read, workbook, field, set and parameter tools | 66 |
| 18 | E4 the same for the worksheet and filter tools | 66 |
| 19 | E5 the same for the dashboard and action tools; no old name left in texts and docs | 66 |
| 20 | E6 names of things and inputs without `new_` | 66 |
| 21 | E7 other input words and values; inputs without effect go | 66 |
| 22 | E8 server name `tableau`, old words in texts, documents, tool list limit | 66 |

**Names during A to D:** new and joined tools get their final names and inputs at once
(`columns`, `measure_values`, `item_type`, `container_id`, `title_font_size`,
`compute_using`, `data_type`, `field_name` …). Only the prefix `tableau_`, `filepath`
and `datasource_name` wait for E. Tools that are only renamed keep their old inputs until
E, except the dashboard item and layout tools of B, whose words step B changes anyway.

## Architectural / design changes

### Rules every joined tool follows

1. **Left out means "leave as it is."** No input has a default that changes the
   workbook (`fit` no longer defaults to `standard`, `size_type` no longer to `fixed`).
2. **Unknown inputs are refused.** Joined tools from the start; all others in D1.
3. **"Nothing to change" is judged at the end**, by the existing workbook hash:
   `before = _tree_hash(tree)` after `_parse_workbook_for_edit`; at the end, an equal
   hash gives a `No change: …` reply and nothing is stored. A call without any change
   input is refused at the start. This replaces the per-branch `changed` flags and the
   early return of today's rename.
4. **Rename runs last**, because the other steps find windows and zones by the old name.
5. **Every check runs before the first change**, as today; the copy-and-store of
   `_parse_workbook_for_edit` / `_store_workbook` makes a failed call change nothing.

### One new core module: `sheet_lookup.py`

The one rule for finding a worksheet or dashboard by name in the joined tools: exact
name first, then ignoring case; the refusal lists the names that exist.

```python
def _worksheet_named(root: etree._Element, name: str) -> etree._Element: ...
def _dashboard_named(root: etree._Element, name: str) -> etree._Element: ...
```

Only direct children of `<worksheets>` / `<dashboards>` count (a story holds nested
`<worksheet>`s). Imports only `lxml` and `ToolFailure`; it sits in the layer of
`xml_helpers` in `.importlinter`. It is a new module because `xml_helpers.py`,
`dashboard_xml.py` and `worksheet_xml.py` are near the 600-line limit. Tools not joined
here keep their own lookup; changing them is no part of #245.

### Modules reused rather than created

| Tool module | After the change |
|---|---|
| `tools/worksheets_modify.py` → renamed `tools/worksheet_shelves.py` | `modify_shelves` only (shelf and Measure Values code already lives here) |
| `tools/worksheets_manage.py` | `modify_worksheet` (rename, title, size code already lives here; mark type and tab hiding move in) and `remove_worksheet` |
| `tools/dashboard_objects.py` → renamed `tools/dashboard_items.py` | `add_dashboard_item`, `remove_dashboard_item`, `modify_dashboard_item` |
| `tools/dashboard_layout.py` | deleted (its two tools move to `dashboard_items.py` and `dashboards.py`) |
| `tools/dashboards.py` | `create_dashboard`, `modify_dashboard` (with rename and size), `remove_dashboard` |
| `tools/dashboard_tree.py` | `modify_dashboard_layout` |
| `tools/calc_fields.py` | `add_calculated_field` (with table calculations), `modify_calculated_field`, `remove_calculated_field` |
| `tools/field_organization.py` | loses `add_table_calculation` |
| `tools/workbook.py` | `list_fields` (with formulas, bins and groups) |

### Small shared pieces

- `add_dashboard_item` checks its inputs against one table
  `_ITEM_INPUTS: dict[str, tuple[frozenset[str], frozenset[str]]]` (item type →
  required inputs, allowed inputs) compared with `model_fields_set`; default sizes per
  type in `_DEFAULT_SIZES`. Only the `x/y/w/h` really given go to `_place_zone`.
- `models_common.py`: `ToolInput` (base model with `extra="forbid"`; every input model
  inherits it, D1), `DatasourceInput` (path and data source, the base of the list tools),
  `_removal_target(...)` (the one name-or-`remove_all` rule of the five remove tools, D2).
- `formula_text.py`: `_calls_table_calc(formula) -> bool` (a table-calc call outside
  strings and comments), for the `compute_using` warning.
- E1/E2: the tool name is the Python function name; `@mcp.tool` loses `name=`. Tests find
  tools through the registered tool list, never by a prefix.

### What deliberately does not change

- No aliases or old names (decision 2).
- `add_relative_date_filter`, the remove tools and `modify_worksheet_format` stay apart.
- The fallback `add_dashboard_control` is not built.
- Name lookup of tools not joined here stays as it is.

## Chores of every step that touches a tool

Each step updates everything that names a tool or input it changes:

- `EXPECTED_TOOL_COUNT` in `tests/test_server.py` and `tests/test_mcp_client.py`
- `tests/tool_snapshot.json` and `tests/description_snapshot.json`
  (`UPDATE_TOOL_SNAPSHOT=1`, review the diff, rerun without it)
- `tests/schema_cases/cases_*.py`, `reply_cases_*.py` and `tests/reply_snapshot.json`
  (`UPDATE_REPLY_SNAPSHOT=1`); every new changing tool gets a case and a reply line
- `tests/test_tool_labels.py`, `tests/test_project_dir.py` (`EXTRA_ARGS`),
  `tests/test_failed_calls.py` and `tests/test_tool_failures.py` where they name the tool
- hints and errors naming the tool (`checks/report.py`, `field_removal.py`, …),
  descriptions of other tools, `INSTRUCTIONS` in `app.py`
- `docs/workbook-structure.md` (checked by `tests/test_workbook_structure.py`),
  `docs/architecture/architecture.md`, `tests/LLM_TEST_PLAN.md` coverage table,
  `tests/llm_test_run.py` / `tests/llm_test_setups.py` where they name the tool
- tests of removed tools move to the joined tool, not deleted: their cases still hold
- each file stays at or below 600 lines
- `TOOL_LIST_LIMIT` (`tests/test_mcp_client.py`), steps 1–21: if the tool-list size test
  fails in a step, that step sets the limit to the measured size plus 5 % and says so in
  its commit message; step 22 sets the final value

## Files and folders

**Created**

- `src/tableau_local_mcp/sheet_lookup.py`
- `tests/test_sheet_lookup.py`
- `tests/tools/test_modify_shelves.py`, `tests/tools/test_modify_worksheet.py`
- `tests/tools/test_dashboard_items.py`, `tests/tools/test_dashboard_item_remove.py`
- `tests/tools/test_modify_dashboard.py`
- `tests/tools/test_compute_using.py`
- `tests/test_input_models.py`
- `tests/tools/test_remove_all.py`
- `tests/tools/test_left_out_inputs.py`

**Renamed**

- `tools/worksheets_modify.py` → `tools/worksheet_shelves.py`
- `tools/dashboard_objects.py` → `tools/dashboard_items.py`

**Deleted**

- `tools/dashboard_layout.py`

**Modified (main ones)**

- `src/tableau_local_mcp/`: `server.py` (imports of the renamed and deleted tool
  modules), `app.py`, `models_common.py`, `formula_text.py`,
  `dashboard_build.py`, `dashboard_xml.py` (only texts), `field_removal.py`,
  `worksheet_xml.py` (text), `checks/report.py`, `tooltip_refs.py`, `field_lookup.py`,
  `set_xml.py`, `filter_xml.py`, `formula_fields.py`, `extract_values.py`,
  `describe/*` (texts naming tools)
- `src/tableau_local_mcp/tools/`: every module (D1 base model, E renames); in substance
  `worksheet_shelves.py`, `worksheets_manage.py`, `dashboard_items.py`, `dashboards.py`,
  `dashboard_tree.py`, `calc_fields.py`, `field_organization.py`, `workbook.py`,
  `filters_worksheet.py`, `filters_datasource.py`, `sorts.py`, `annotations.py`,
  `themes.py`, `tooltips.py`, `parameters.py`, `formatting.py`, `encodings.py`
- `.importlinter`, `vulture_whitelist.py`
- `tests/`: the snapshots and test files listed in each step
- `README.md`, `docs/scope.md`, `docs/architecture/architecture.md`,
  `docs/workbook-structure.md`, `tests/LLM_TEST_PLAN.md`, `.claude/agents/tableau-tester.md`

**Not in this repository:** `tableau-dashboards` (instructions, agents, skills, settings)
is MarcusJellinghaus/tableau-dashboards#12, which this issue blocks.

## Decisions taken in this plan

- `modify_calculated_field`: `new_formula` becomes optional, so `compute_using` can change
  alone; a call needs at least one of formula, data type and `compute_using`.
- `modify_worksheet` fetches or creates the sheet's window only when `hidden` or `fit`
  is given, and `fit='standard'` on a sheet without a window changes nothing, so a
  call without a real change keeps the workbook hash equal.
- The empty layout (`{}`) of `modify_dashboard_layout` is refused in B5, which rewrites
  that tool anyway.

## Left for the maintainer (not code)

The "Look in Tableau before the merge" list of the issue and the LLM test cases to run
again, listed under "Also affected" in the issue.
