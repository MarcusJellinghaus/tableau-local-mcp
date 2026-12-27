# Step 2: Replace note in the two add-filter tools

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only.
Step 1 (`_sharing_note` in `src/tableau_local_mcp/filter_groups.py`) is done. Write the tests
first, then the code. One commit: tests, code and the regenerated reply snapshot, with all
project checks passing.

Precondition: `_sharing_note` exists in `src/tableau_local_mcp/filter_groups.py`. If it
doesn't, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Modify `src/tableau_local_mcp/worksheet_xml.py`: `_remove_same_field_filters`
- Modify `src/tableau_local_mcp/tools/filters_worksheet.py`: `tableau_add_worksheet_filter`,
  `tableau_add_relative_date_filter`
- Create `tests/tools/test_shared_filters.py`
- Modify `tests/schema_cases/reply_cases_filters.py`, regenerate `tests/reply_snapshot.json`

## WHAT

```python
# worksheet_xml.py
def _remove_same_field_filters(
    view: etree._Element, column_ref: str
) -> list[etree._Element]:
    """...Returns: the removed ``<filter>`` elements, so callers can remove their
    filter boxes and name the sheets that share them."""
```

In both add tools:

```python
removed = _remove_same_field_filters(view, qualified_ref)
for old in removed:
    column = old.get("column", "")
    if column != qualified_ref:          # qualified in the relative date tool
        _remove_filter_box(root, params.worksheet_name, view, column)
        zones += _remove_filter_zones(root, params.worksheet_name, column)
...
return _reply(
    head,
    _sharing_note(root, params.worksheet_name, removed, replaced=True),
    _also("removed", [_filter_zones_note(zones)]),
    # relative date tool only: _datasource_note(...)
)
```

## HOW

- `from tableau_local_mcp.filter_groups import _sharing_note` in `tools/filters_worksheet.py`.
- The new filter is built as today. It never gets a `filter-group`.
- Update the `Returns:` sections of both tool docstrings: the reply also names the other sheets
  that keep the old shared filter. Don't change the free text of the docstring or the
  `description=` values, so the tool list stays as it is.
- If `tools/filters_worksheet.py` passes 600 lines and the lines added in this step can't be
  shortened to bring it back under, write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
removed = _remove_same_field_filters(view, ref)   # detached <filter> elements
for each old: column = old.get("column"); remove box and zones as today if column != ref
insert new filter as today (no filter-group)
note = _sharing_note(root, sheet, removed, replaced=True)
reply = _reply(head, note, also_removed, [datasource_note])
```

## DATA

- `_remove_same_field_filters` → `list[etree._Element]` (was `list[str]`).
- Reply example:
  `Replaced filter none:Region:nk on 'Sheet 1'. No longer shared; the old filter stays on 'Sheet 2'.`

## TESTS

`tests/tools/test_shared_filters.py`, on `BASE_TWB` (Sheet 1, Sheet 2) with the fixtures
`write_twb`, `run_tool`, `schema_errors`. Helper: add a Region filter through
`tableau_add_worksheet_filter` on a sheet, then set `filter-group` on that sheet's
`./table/view/filter` elements in the cached tree (`state.context.workbooks[_check_path(...)]`,
as in `tests/tools/test_filter_zones.py`).

- Region filter on Sheet 1 and Sheet 2 in group `1`; replace it on Sheet 1 →
  - the reply ends with `No longer shared; the old filter stays on 'Sheet 2'.`
  - Sheet 1's new filter has no `filter-group`
  - Sheet 2's filters are unchanged (`etree.tostring` of its `<view>` before == after), the
    number included
  - `schema_errors(path) == []`
- A filter that isn't shared: replaced as today, no note.
- A number no other sheet has: no note.
- A second replacement on Sheet 1: no note.
- A relative date filter (`tableau_add_relative_date_filter`) replaces a categorical Order Date
  filter (mode `all`) in a shared group → note.
- Both notes in one reply: the same relative date replacement with a filter card of the old
  filter on dashboard `Dash` → `... No longer shared; the old filter stays on 'Sheet 2'. Also
  removed: filter card from dashboard 'Dash'.`

`tests/schema_cases/reply_cases_filters.py`:

- Helper `_shared_region(twb: str) -> str`: inserts
  `<filter class='categorical' column='[federated.sales].[none:Region:nk]' filter-group='2'><groupfilter function='level-members' level='[none:Region:nk]' user:ui-enumeration='all' user:ui-marker='enumerate' /></filter>`
  before each `<aggregation value='true' />` of `BASE_TWB` (assert there are exactly 2, one per
  sheet).
- `ReplyCase("add_worksheet_filter-replaced_shared", *_REGION_FILTER_CALL,
  prepare=_shared_region, expect=("Replaced filter none:Region:nk on 'Sheet 1'. No longer
  shared; the old filter stays on 'Sheet 2'.",))`
- Regenerate `tests/reply_snapshot.json` with `UPDATE_REPLY_SNAPSHOT=1`
  (`env_vars` of the pytest run), check that the diff only adds the new case, then rerun without
  the variable.

Existing tests that cover the changed code: `tests/tools/test_filter_zones.py`,
`tests/tools/test_filters_worksheet.py`, `tests/schema_cases/`. Slow or integration tests: none.
