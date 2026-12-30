# Step 1 (A1): `tableau_modify_shelves`

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 2 and this file.
Implement step 1 only: write the tests first, then the code, then make every check of
the project pass. One commit.

Joins `tableau_reorder_shelves`, `tableau_swap_rows_cols` and the shelf inputs of
`tableau_modify_worksheet` (`add_rows`, `add_cols`, `clear_rows`, `clear_cols`,
`measure_filter`, `datasource_name`) into one tool. 76 → 75 tools.

## WHERE

- `git mv` `src/tableau_local_mcp/tools/worksheets_modify.py` →
  `src/tableau_local_mcp/tools/worksheet_shelves.py` (module docstring: "MCP tool that
  changes what is on a worksheet's Rows and Columns shelves.")
- `src/tableau_local_mcp/server.py`: import `worksheet_shelves` instead of
  `worksheets_modify`
- New `src/tableau_local_mcp/sheet_lookup.py`; `.importlinter`: add `sheet_lookup` to
  the layer of `xml_helpers`
- `tableau_modify_worksheet` stays in `worksheet_shelves.py` for this step, without its
  shelf inputs and `measure_filter`/`datasource_name`; step 2 moves it
- `checks/report.py`: hint `"shelf"` → `tableau_modify_shelves`
- Every text naming `tableau_reorder_shelves`, `tableau_swap_rows_cols` or the shelf
  inputs of `tableau_modify_worksheet`, plus the chores of the summary

## WHAT

```python
# sheet_lookup.py
def _worksheet_named(root: etree._Element, name: str) -> etree._Element:
    """Exact name, else ignoring case, among ./worksheets/worksheet; refusal lists them."""
def _dashboard_named(root: etree._Element, name: str) -> etree._Element:
    """The same among ./dashboards/dashboard (used from step 3 on)."""

# worksheet_shelves.py
class ModifyShelvesInput(BaseModel):  # extra="forbid"
    filepath: WorkbookPath
    worksheet_name: str
    rows: list[str] | None = None          # replaces the shelf; [] clears it
    columns: list[str] | None = None
    add_rows: list[str] | None = None      # keeps the existing shelf text
    add_columns: list[str] | None = None
    swap: bool = False
    measure_values: list[str] | None = None
    datasource_name: str | None = None     # for fields given without a data source

@mcp.tool(name="tableau_modify_shelves",
          annotations=tool_labels(read_only=False, destructive=True, idempotent=False))
async def tableau_modify_shelves(params: ModifyShelvesInput) -> str: ...
```

`_worksheet_table` uses `_worksheet_named`. `_measure_infos`, `_measure_note`,
`_set_measures` stay; their messages say `measure_values`.

## ALGORITHM

```
refuse rows+add_rows, columns+add_columns, swap with any of the four, no input at all
ws, table = _worksheet_table(root, name); ds, _ = _find_ws_datasource(root, ws, datasource_name)
resolve every field of rows/columns/add_* with _shelf_ref(root, f, ds) before any change
before = _tree_hash(tree)
if swap: exchange texts of <rows>/<cols>; a missing shelf goes in via _insert_in_order
replace: text = _build_shelf(refs) or None; note when the old text held Measure Values
add: text = _build_shelf(pairs, current, table); then _add_dependencies per data source
measure_values: _set_measures(...)  (empty list refused, as today)
if _tree_hash(tree) == before: return "No change: …" without storing
  (e.g. rows set to the fields already on Rows)
```

## DATA

Reply `Modified shelves of '<sheet>'.` plus notes: dependency notes, `_datasource_note`
when the tool picked the data source among several, "Measure Values left Rows/Columns."
when a replaced shelf held them, the measure note.

## TESTS

- New `tests/test_sheet_lookup.py`: exact match wins over a case variant; case-insensitive
  fallback; refusal lists the sheets; a story's nested worksheet doesn't count.
- New `tests/tools/test_modify_shelves.py`: each refused combination; `rows: []` clears;
  replace and add on one call (rows + add_columns); `add_rows` keeps a Tableau-only shelf
  text (`(A + B)`); a quick table calc `pcto:sum:Amount:qk` in `add_rows`; a field of a
  second data source accepted in both forms; `datasource_name` used for bare names;
  swap with a missing `<cols>` puts it at its place; replacing Measure Values gives the
  note; unknown input refused; `datasource_name` naming another data source than
  the one of the Measure Names filter, together with `measure_values`, refused; when
  two data sources hold a measure of the same name, the reply names the data source the
  tool picked (`_datasource_note`); the same `rows` call twice → the second call replies
  `No change` and the workbook hash stays the same.
- Move the shelf cases of `tests/tools/test_worksheets_modify.py`,
  `test_shelf_axes.py`, `test_field_refs_shelves.py`, `test_measure_order.py`,
  `test_measure_chart.py`, `test_table_measures.py` to the new tool and inputs.
- Slow/integration: `tests/test_mcp_client.py` (tool count), `tests/test_server.py`.
