# Step 2: The order of `measure_filter` in `tableau_create_worksheet`

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then issue #216 (sections "2. Change the
measures of a table" and "Measured in Tableau", order of the measures). Implement this step
only, test first: write the tests, see them fail, then implement. Finish with all project
checks passing and one commit.

## WHERE

- `src/tableau_local_mcp/filter_xml.py`: the new helpers (the module keeps importing nothing
  from the package)
- `src/tableau_local_mcp/worksheet_xml.py`: receives `_refuse_old_sorts`
- `src/tableau_local_mcp/tools/sorts.py`: imports `_refuse_old_sorts` from there; the manual
  branch of `tableau_add_sort` builds its `<manual-sort>` with the shared `_manual_sort`
- `src/tableau_local_mcp/tools/worksheets_create.py`
- New test file `tests/tools/test_measure_order.py`
- `tests/schema_cases/cases_worksheets.py`, `tests/reply_snapshot.json` (if a reply changes),
  `tests/tool_snapshot.json`, `tests/description_snapshot.json`
- `docs/architecture/architecture.md`: `filter_xml.py` entry (the new helpers),
  `worksheet_xml.py` entry (`_refuse_old_sorts`)
- `README.md`: the line on `measure_filter` of `tableau_create_worksheet`

## WHAT

```python
# filter_xml.py
def _measure_groupfilter(level: str, refs: list[str]) -> etree._Element:
    """Build the detached <groupfilter function='union' user:op='manual'> of a Measure Names filter."""

def _manual_sort(column: str, values: list[str], direction: str = "ASC") -> etree._Element:
    """Build a detached <manual-sort> on column with one quoted <bucket> per value, in order."""

def _measure_sort(column: str, refs: list[str]) -> etree._Element:
    """Build the detached <manual-sort> that shows the measures in the order of refs."""
```

- **One `<manual-sort>` builder.** First check whether #194 has merged (its commit on
  `origin/main`, read with the `git` tool, or the issue state with `github_issue_view`).
  - Merged: reuse #194's manual-sort helper. If it lives in a tool module, move it with
    `move_symbol` into `filter_xml.py` as `_manual_sort` (it must import nothing from the
    package), since tool modules can't import each other.
  - Not merged: extract `_manual_sort` from the manual branch of `tableau_add_sort` in
    `tools/sorts.py` (the inline `manual-sort` / `dictionary` / `bucket` code with
    `f'"{val}"'`) into `filter_xml.py`, and call it there:
    `sort_elem = _manual_sort(qualified, params.manual_order, direction)`.
  - Either way `_measure_sort` only calls `_manual_sort(column, refs)`; no second copy of the
    bucket code.

- Move `_refuse_old_sorts(root, ws, qualified)` from `tools/sorts.py` to `worksheet_xml.py`
  with the refactoring tool (`move_symbol`), unchanged. `worksheet_xml` already imports
  `ToolFailure`.
- `CreateWorksheetInput.measure_filter` description: add that the list is the order of the
  columns and that it takes measures only; keep it short (net about +60 characters).
- `README.md`: update the line(s) on `measure_filter` in `tableau_create_worksheet`: the
  columns keep the given order, and dimensions are refused.

## HOW

In `tableau_create_worksheet`:

- After the fields are resolved, build `measure_filter_refs` without duplicates and refuse
  dimensions (see ALGORITHM).
- Replace the inline member loop with
  `filter_elem.append(_measure_groupfilter(mn["qualified_name"], refs))`.
- Right after the Measure Names filter: `view.append(_measure_sort(mn["qualified_ref"], refs))`
  (the view holds only that filter at this point; `_add_dependencies` puts `<datasources>` and
  `<datasource-dependencies>` before it, `<aggregation>` comes after), then
  `if not _manifest_has(root, "SortTagCleanup"): _refuse_old_sorts(root, ws, ""); _add_manifest_entry(root, "SortTagCleanup")`.
  Call `_refuse_old_sorts` before anything is inserted into the workbook, so a refused call
  changes nothing (`ws` is the new, still detached worksheet).

## ALGORITHM

```
refs = []
for name in params.measure_filter:
    info = resolved[name]
    if info["ci_type"] != "quantitative": refuse "'<label>' is a dimension; measure_filter takes measures."
    if info["qualified_ref"] not in refs: refs.append(info["qualified_ref"])
```

`_measure_groupfilter`: `union` groupfilter with `user:op='manual'`, then per ref a child
`groupfilter function='member' level=<level> member='"<ref>"'` (lxml escapes the quotes).

`_manual_sort`: `<manual-sort column=<column> direction=<direction>>`, child `<dictionary>`,
per value a `<bucket>` with text `"<value>"`. `_measure_sort(column, refs)` returns
`_manual_sort(column, refs)`.

## DATA

The form measured in Tableau, after the Measure Names `<filter>`:

```xml
<manual-sort column='[ds].[:Measure Names]' direction='ASC'><dictionary><bucket>"[ds].[sum:Calculation_Net_Amount:qk]"</bucket><bucket>"[ds].[sum:Amount:qk]"</bucket></dictionary></manual-sort>
```

and `<SortTagCleanup />` in the manifest (not added with `<ManifestByVersion />`, as
`_add_manifest_entry` already handles).

## TESTS

`tests/tools/test_measure_order.py`:

- `measure_filter=["Net Amount", "Amount"]` writes members and buckets in that order; the
  `<manual-sort>` comes right after the Measure Names filter; the manifest holds
  `SortTagCleanup` (on an 18.1 workbook without `ManifestByVersion`).
- duplicates (`["Amount", "Amount"]` and `["Amount", "sum:Amount:qk"]`) → one member, one bucket.
- a dimension (`Region`) is refused, nothing changes.
- a workbook with an old-format `<sort>` and no `SortTagCleanup` → refused with the message
  of `_refuse_old_sorts`, nothing changes.
- `tableau_add_sort` still refuses old sorts (existing tests in `tests/tools/test_sorts.py`
  pass after the move).
- `tableau_add_sort` with a manual order writes the same `<manual-sort>` as before through
  `_manual_sort` (column, direction, quoted buckets in the given order; existing manual-sort
  tests in `tests/tools/test_sorts.py` pass unchanged).

Schema case in `cases_worksheets.py`: create with `measure_filter` on an old manifest
(`_old_manifest`-style prepare), xpath on the `<manual-sort>`; it must pass the schema and the
checker. Update existing tests and snapshots whose expected XML of a `measure_filter` sheet
changes.

Slow or integration tests: none.
