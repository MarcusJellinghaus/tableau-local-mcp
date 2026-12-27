# Step 5 — Grid lines in `tableau_set_axis`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`)
for issue #191 (decisions 7 and 8). Write the tests first, then the code. Use the
"set of hidden directions" design from the summary; don't add a branch per case.

## WHERE

- `src/tableau_local_mcp/worksheet_xml.py` — reader `_hidden_gridlines` (step 8 reuses it)
- `src/tableau_local_mcp/tools/formatting.py` — writer and clean-up
- `src/tableau_local_mcp/tools/themes.py` — `_set_fmt` scope fix

## WHAT

```python
# worksheet_xml.py
def _hidden_gridlines(table: etree._Element) -> set[str]:
    """Directions whose grid lines the sheet hides: {'rows', 'cols'} for an unscoped
    gridline format, else the scopes; a format hides with line-visibility='off' or
    stroke-size='0'."""

# formatting.py
def _write_gridlines(table: etree._Element, hidden: set[str]) -> None:
    """Replace the gridline rule's stroke-size/line-visibility formats by the given set."""

def _drop_old_axis_lines(table: etree._Element) -> None:
    """Remove axis line-visibility formats with no stroke-size of the same field and scope."""
```

## HOW

- `tableau_set_axis`: `hide_gridlines` no longer adds `line-visibility` to the `axis`
  formats. When it is given, after all checks:
  `hidden = _hidden_gridlines(table)`; without a field: `{rows, cols}` for `True`, `set()`
  for `False`; with a field: add or discard its `scope` (`_shelf_scope`: Rows first, so a
  measure on both shelves gives `rows`); then `_write_gridlines(table, hidden)` and
  `_drop_old_axis_lines(table)`.
- The "No axis changes specified." check counts `hide_gridlines` too
  (`if not formats and not has_range and params.hide_gridlines is None`), so a call that
  sets only `hide_gridlines` works.
- `_table_style_rule(table, "axis")` is called only when there is at least one axis
  format or a range, so a call with only `hide_gridlines` writes no empty `axis` rule.
- `_write_gridlines`: remove all `stroke-size`/`line-visibility` formats from
  `style-rule element='gridline'`; both directions → one unscoped pair; one → a pair
  with `scope`; none → nothing; a rule left empty is removed.
- Theme: `_set_fmt` adds `[not(@scope)]` to its query when `scope` is not among the
  qualifiers, so an unscoped theme format never overwrites a scoped one.
- Description of `hide_gridlines`: "with field_name only that field's direction (rows or
  columns), else the whole sheet". Shorten to stay under `TOOL_LIST_LIMIT`.

## ALGORITHM

```
hidden = _hidden_gridlines(table)
if field is None: hidden = {"rows", "cols"} if hide else set()
elif hide: hidden.add(scope)
else: hidden.discard(scope)        # whole sheet hidden + False on rows → {"cols"}
_write_gridlines(table, hidden); _drop_old_axis_lines(table)
```

## DATA

- Whole sheet: `<style-rule element='gridline'><format attr='stroke-size' value='0' /><format attr='line-visibility' value='off' /></style-rule>`
- One direction: the same pair with `scope='rows'` or `scope='cols'`.
- `_hidden_gridlines`: `set[str]` ⊆ `{"rows", "cols"}`.
- Reply unchanged.

## TESTS

- `tests/test_worksheet_xml.py`: `_hidden_gridlines` parametrized (none, unscoped,
  `rows`, `cols`, `stroke-size` only, `line-visibility` only).
- `tests/tools/test_formatting.py` (one test per case of decision 7, exact form):
  `True` without field → unscoped pair, scoped ones gone; `True` with a field on Rows →
  `scope='rows'`; field on both shelves → `rows`; `False` without field → no gridline
  format and the old axis `line-visibility` gone; `False` with field while the whole sheet
  is hidden → the other direction's scoped pair; old axis `line-visibility` (with and
  without field) removed, the theme's axis pair (`stroke-size` + `line-visibility`) kept;
  a call with only `hide_gridlines=True` (no other option) succeeds, writes the gridline
  pair and leaves no empty `style-rule element='axis'`.
- `tests/tools/test_themes.py`: `hide_gridlines` on a sheet with a scoped gridline pair
  adds an unscoped pair and leaves the scoped one unchanged.
- `tests/schema_cases/cases_look.py`: the set_axis gridline case xpath on `gridline`.
- Snapshots: `tests/description_snapshot.json`.
- Slow/integration tests exercising this step: `tests/schema_cases/`,
  `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
