# Step 3: Change the measures of a table (`measure_filter` on `tableau_modify_worksheet`)

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then issue #216 (section "2. Change the
measures of a table" and its table under "Decisions from the analysis"). Step 2 must be in
place (`_measure_groupfilter`, `_measure_sort` in `filter_xml.py`, `_refuse_old_sorts` in
`worksheet_xml.py`); if it is not, write one line to `pr_info/.blocked.txt` and stop.
Implement this step only, test first: write the tests, see them fail, then implement. Finish
with all project checks passing and one commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_modify.py`
- New test file `tests/tools/test_table_measures.py`
- `tests/schema_cases/cases_worksheets.py`, `tests/schema_cases/reply_cases_worksheets.py`,
  `tests/reply_snapshot.json`, `tests/tool_snapshot.json`, `tests/description_snapshot.json`
- `README.md` (line of `tableau_modify_worksheet`), `tests/LLM_TEST_PLAN.md` (WS-10)

## WHAT

- `ModifyWorksheetInput`: `model_config = ConfigDict(extra="forbid")`, and

  ```python
  measure_filter: list[str] | None = Field(
      default=None,
      description="New measures of a Measure Names table, in column order (replaces the list)",
  )
  ```

- Tool description: add "change the measures of a table" (short).
- "No changes specified" message: add `measure_filter`.
- New helper in the module:

  ```python
  def _set_measures(
      root: etree._Element, ws: etree._Element, view: etree._Element, fields: list[str],
      datasource_name: str | None,
  ) -> list[str]:
      """Replace the measures of the sheet's Measure Names filter and their order; return the reply notes.

      The fields are looked up in the datasource the filter's column names.
      """
  ```

## HOW

In `tableau_modify_worksheet`, as a new numbered block before the hide/show block:
`if params.measure_filter is not None:` → `[]` is refused
("measure_filter needs at least one measure."); else `view = table.find("view")`,
`notes += _set_measures(...)`, `changed = True`. Any refusal leaves the workbook unchanged
because the tree is a copy that is stored only on success (`_parse_workbook_for_edit` /
`_store_workbook`), whatever blocks ran before.

The datasource of the measures is the one named in the Measure Names filter's column
(`[ds].[:Measure Names]`), not `_find_ws_datasource(root, ws, params.datasource_name)`:
`_set_measures` finds the filter first, then looks up the top-level `<datasource>` whose
`name` is the column's first bracketed part, so the members always come from the filter's
datasource. A given `datasource_name` that names another datasource (compared by name and
caption, as `_find_ws_datasource` does) is refused, not ignored:
`"measure_filter uses datasource '<filter ds>' of the Measure Names filter, not '<given ds>'."`
`_set_measures` therefore also takes `datasource_name: str | None`.

Imports: `_measure_groupfilter`, `_measure_sort` (`filter_xml`); `_refuse_old_sorts`
(`worksheet_xml`); `_same_field`, `_add_dependencies` (`field_lookup`); `_SORT_TAGS`,
`_VIEW_PRECEDING`, `_insert_after_last`, `_manifest_has`, `_add_manifest_entry`
(`xml_order`); `_instance_columns`, `_instance_label` (`field_reading`).

## ALGORITHM

```
filt = first view filter whose column ends with "[:Measure Names]"
if filt is None: refuse "'<sheet>' has no Measure Names filter. Build the table with tableau_create_worksheet and measure_filter."
ds = the top-level <datasource> whose name is the first bracketed part of filt's column
if datasource_name and datasource_name matches neither ds's name nor its caption: refuse "measure_filter uses datasource '<ds caption>' of the Measure Names filter, not '<datasource_name>'."
infos = resolve each field in ds (_resolve_sheet_field); unknown → "Field '<f>' not found in datasource."; ci_type != quantitative → dimension refusal (as in step 2); drop duplicate refs
old = member refs of filt (groupfilter function='member', quotes stripped) ; plain = filt's first groupfilter has function 'union' or 'member'
if not SortTagCleanup: _refuse_old_sorts(root, ws, filt column); _add_manifest_entry(root, "SortTagCleanup")
replace filt's children by _measure_groupfilter(level of Measure Names, refs); remove view sorts in _SORT_TAGS whose column is the same field (_same_field); _insert_after_last(view, _measure_sort(column, refs), _VIEW_PRECEDING)
notes = _add_dependencies(view, ds, infos); labels via _instance_label after it; build the measure note (DATA)
```

The level is `[:Measure Names]` (the `level` of the existing members, else that literal).

## DATA

One note, readable names from `_instance_label` (`SUM(Amount)`):

- plain list, set changed: `Measures added: SUM(Net Amount). Removed: SUM(Profit).` (each part only when not empty)
- plain list, same set, other order: `Only the order of the measures changed: SUM(Net Amount), SUM(Amount).`
- except or all form before: `Measures now: SUM(Amount), SUM(Net Amount).`
- same list and order: `The measures are unchanged.`

The head stays `Modified worksheet '<name>'.`

## TESTS

`tests/tools/test_table_measures.py` (start from a sheet made by `tableau_create_worksheet`
with `measure_filter`):

- new list → filter members and `<manual-sort>` buckets in the new order; one `<manual-sort>`
  only (the old one replaced); the filter element keeps its attributes (e.g. a `filter-group`)
  and the sheet's `<slices>` entry stays.
- reply names added and removed measures by readable name; order only → "Only the order".
- a new measure gets its column and column instance in the dependencies; a hidden field is
  refused (`_add_dependencies`).
- an except-form Measure Names filter → content replaced, reply "Measures now: …".
- refused, workbook unchanged: `[]`, a dimension, an unknown field, a sheet without a Measure
  Names filter (message names `tableau_create_worksheet` and `measure_filter`).
- duplicates written once.
- the same measures in the same order → reply "The measures are unchanged."
- a sheet with several datasources (e.g. a field of a second datasource on a shelf): without
  `datasource_name` (or with the filter's own one), the new members come from the datasource
  of the Measure Names filter's column; with `datasource_name` naming the other datasource,
  the call is refused, the message names both datasources, and the workbook is unchanged.
- an unknown input (e.g. `measure_filters`) is refused (`extra="forbid"`).
- "No changes specified" message lists `measure_filter`.

Schema case in `cases_worksheets.py` (setup: create with `measure_filter`; call: modify with a
new list; xpath on the new bucket order) and a `ReplyCase` in `reply_cases_worksheets.py`;
update the snapshots.

`tests/LLM_TEST_PLAN.md`, WS-10: after the swap, also change the measures of the table (e.g.
put Net Amount first, or add another measure of the sample); check the Measure Names members and the `<manual-sort>`
order.

Slow or integration tests: none.
