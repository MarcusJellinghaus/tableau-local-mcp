# Summary: small additions to existing tools (#216)

Four inputs on existing tools, no new tool:

1. `tableau_add_worksheet_filter`: `apply_to` = `total` (default) or `rows`.
2. `tableau_create_worksheet` and `tableau_modify_worksheet`: `measure_filter` sets the measures
   of a table and their order (`<manual-sort>` on Measure Names).
3. `tableau_add_action`: `highlight_fields` chooses the fields a highlight uses; the listings
   show them.
4. `tableau_save_workbook`: `discard_edits` drops the unsaved edits without touching the file.

Read issue #216 for the full decisions; this plan follows them, with the simplifications agreed
in the plan discussion (listed under "Design decisions").

## Steps

| Step | Feature | Commit |
|---|---|---|
| 1 | Filter single rows | `feat(filters): filter single rows with apply_to` |
| 2 | Measure order in `tableau_create_worksheet` (shared helpers) | `feat(worksheets): keep the order of measure_filter` |
| 3 | Change the measures of a table in `tableau_modify_worksheet` | `feat(worksheets): change the measures of a table` |
| 4 | Fields of a highlight action | `feat(actions): choose the fields of a highlight` |
| 5 | Discard unsaved edits | `feat(workbook): discard unsaved edits` |

Feature 2 is split into steps 2 and 3: step 2 adds the shared XML helpers and uses them in
create, step 3 adds the new input to modify. Each step updates its own snapshots, README line,
`tests/LLM_TEST_PLAN.md` case and `docs/architecture/architecture.md` lines, and keeps the tool
list under `TOOL_LIST_LIMIT` (`tests/test_mcp_client.py`, 88,000; `main` is at about 86,535).
Steps 1 to 3 add about +470 characters together, step 4 saves about −680 and step 5 shortens
the save description, so any order of merging stays under the limit. Do not raise the limit.

## Architectural / design changes

- **`filter_xml.py`** (stays free of package imports) gets the Measure Names XML shared by
  create and modify:
  - `_measure_groupfilter(level, refs)`: the `<groupfilter function='union' user:op='manual'>`
    with one member per ref, quoted, in the given order.
  - `_manual_sort(column, values, direction="ASC")`: the one `<manual-sort><dictionary>`
    builder, one `<bucket>` per quoted value, in order. Extracted from the manual branch of
    `tableau_add_sort` (or #194's helper, if #194 merged first), used by `tableau_add_sort`
    and `_measure_sort`.
  - `_measure_sort(column, refs)`: `_manual_sort(column, refs)` for the Measure Names order.
- **`_refuse_old_sorts` moves** from `tools/sorts.py` to `worksheet_xml.py` (with
  `move_symbol`), so every tool that writes a sort follows one rule: a workbook without
  `SortTagCleanup` that still holds old-format `<sort>` elements is refused, because Tableau
  opens only one sort format per workbook.
- **`_side_datasource`** (`action_xml.py`) gets a neutral message that fits both field mappings
  and highlight fields ("…use different datasources (…); an action's fields must come from one.").
- **`_describe_action`** (`action_describe.py`) returns a new key `captions`: the items of the
  `field-captions` param of an `<action>`'s command, [] without one. `tableau_list_actions`
  and the describe command show them as `fields Region, MONTH(Order Date)`, only for actions
  without field mappings.
- **`workbook_io.py`** gets `_discard_edits(filepath) -> bool`: tells by `_tree_hash` whether
  the cached tree holds edits, then drops the cache entry through `_forget_workbook`. It never
  checks or touches the file.
- **`ModifyWorksheetInput`** gets `model_config = ConfigDict(extra="forbid")`, so an unknown
  input is refused instead of being ignored.
- No new modules, no new import directions: tools keep importing only core modules
  (`field_reading._instance_columns` / `_instance_label` for readable measure names).

## Design decisions (KISS)

- `apply_to="rows"` refuses every typed prefix, `none:` included; the message says that
  `none:<field>:qk` alone already filters rows. Only a measure changes its reference;
  dimensions, groups, sets and dates stay as they are ("accepted, without effect").
- The reply names the other filter that stays by looking up exactly one other form: the
  default total form (`_field_info(col, ds)`) for a row filter, the row form
  (`_field_info(col, ds, ("none",), "qk")`) for a total filter.
- A measure in `measure_filter` is any field whose resolved form is quantitative
  (`ci_type == "quantitative"`); everything else counts as a dimension and is refused.
  Duplicates (by written reference) are written once.
- `tableau_modify_worksheet` keeps the existing Measure Names `<filter>` element (filter-group,
  slices and cards stay) and replaces its children with `_measure_groupfilter`.
- A highlight's date field must be a date part (`yr`, `qr`, `mn`, `wk`, `dy`), written as
  `YEAR(…)`, `QUARTER(…)`, `MONTH(…)`, `WEEK(…)`, `DAY(…)`. One rule refuses both truncated
  dates and a plain date.
- `_refuse_old_sorts` is reused unchanged for `measure_filter`; trade-off: a table with
  `measure_filter` is now refused in a workbook that still holds old-format sorts.

## Files

Modified (source):

- `src/tableau_local_mcp/tools/filters_worksheet.py`: `apply_to` (step 1)
- `src/tableau_local_mcp/filter_xml.py`: `_measure_groupfilter`, `_manual_sort`, `_measure_sort` (step 2)
- `src/tableau_local_mcp/worksheet_xml.py`: receives `_refuse_old_sorts` (step 2)
- `src/tableau_local_mcp/tools/sorts.py`: imports `_refuse_old_sorts`; manual sort through
  `_manual_sort` (step 2)
- `src/tableau_local_mcp/tools/worksheets_create.py`: order, duplicates, dimensions (step 2)
- `src/tableau_local_mcp/tools/worksheets_modify.py`: `measure_filter`, `extra="forbid"` (step 3)
- `src/tableau_local_mcp/action_xml.py`: `_side_datasource` message (step 4)
- `src/tableau_local_mcp/tools/actions.py`: `highlight_fields`, listing, shorter docstring (step 4)
- `src/tableau_local_mcp/action_describe.py`: `captions` key (step 4)
- `src/tableau_local_mcp/describe/markdown_sheets.py`: `fields …` for highlights (step 4)
- `src/tableau_local_mcp/workbook_io.py`: `_discard_edits` (step 5)
- `src/tableau_local_mcp/tools/workbook.py`: `discard_edits`, shorter docstring (step 5)

Modified (docs and tests):

- `docs/architecture/architecture.md`, `README.md`, `tests/LLM_TEST_PLAN.md`
- `tests/tool_snapshot.json`, `tests/description_snapshot.json`, `tests/reply_snapshot.json`
- `tests/schema_cases/cases_filters.py`, `tests/schema_cases/cases_worksheets.py`,
  `tests/schema_cases/cases_dashboards.py` (or the file holding the action cases),
  `tests/schema_cases/reply_cases_filters.py`, `tests/schema_cases/reply_cases_worksheets.py`
- Existing tests whose expected reply or message changes (found by running the tests)

Created (tests):

- `tests/tools/test_filter_rows.py` (step 1)
- `tests/tools/test_measure_order.py` (step 2)
- `tests/tools/test_table_measures.py` (step 3)
- `tests/tools/test_highlight_fields.py` (step 4)
- `tests/tools/test_save_discard.py` (step 5)
