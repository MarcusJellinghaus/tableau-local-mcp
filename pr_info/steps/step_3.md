# Step 3 – Replacing a filter with another reference removes the old filter's zones

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`)
> test-first: add the replacement tests and reply cases, see them fail, then call the
> step 2 helpers in `tableau_add_worksheet_filter` and `tableau_add_relative_date_filter`.
> Don't change any tool description. One commit.

## Precondition

`_remove_filter_zones` and `_filter_zones_note` exist in
`src/tableau_local_mcp/dashboard_xml.py` (step 2). If not, write one line to
`pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/tools/filters_worksheet.py` – `tableau_add_worksheet_filter`,
  `tableau_add_relative_date_filter`.
- `tests/tools/test_filter_zones.py` – more tests (if the file would pass 600 lines, put
  them in a new `tests/tools/test_filter_zones_replace.py`).
- `tests/schema_cases/reply_cases_filters.py` – two new `ReplyCase`s.
- `tests/reply_snapshot.json` – their lines.

## WHAT

No new functions. Both add tools reuse `_remove_filter_zones` / `_filter_zones_note`
(already imported in step 2).

## HOW

In both tools, inside the existing loop

```python
zones: list[str] = []
for old in removed:
    if old != qualified_ref:          # `qualified` in the relative date tool
        _remove_filter_box(root, params.worksheet_name, view, old)
        zones += _remove_filter_zones(root, params.worksheet_name, old)
```

and add `_also("removed", [_filter_zones_note(zones)])` to the reply:

- `tableau_add_worksheet_filter`: `_reply(f"{verb} filter … on '…'.", _also(...))`
- `tableau_add_relative_date_filter`: `_reply(head, _also(...), _datasource_note(...))`

Update both docstrings' `Returns:` (plus the dashboards and stories whose filter cards of
the replaced filter were removed). The `description=` texts stay as they are.

## ALGORITHM

```
removed = _remove_same_field_filters(view, new_ref)      # unchanged
for old in removed:
    if old != new_ref:                                   # same reference keeps box and zone
        remove filter box of old; zones += _remove_filter_zones(root, ws, old)
insert new filter (unchanged)
reply = head + _also("removed", [_filter_zones_note(zones)]) (+ datasource note)
```

## DATA

Reply examples:

- `Replaced filter none:Order Date:ok on 'Sheet 1'. Also removed: filter card from dashboard 'Dash'.`
- `Replaced relative date filter of 'Order Date' on 'Sheet 1'. Also removed: filter card from dashboard 'Dash'.`
- same reference: `Replaced filter none:Region:nk on 'Sheet 1'.` (as today, zone kept)

## TESTS

In `tests/tools/test_filter_zones.py` (same setup helpers as step 2):

1. Categorical filter on Order Date (`none:Order Date:ok`) with a zone on `Dash`, replaced by
   `tableau_add_relative_date_filter` (`none:Order Date:qk`): zone gone, reply names `Dash`.
2. The reverse: relative date filter with a zone, replaced by a categorical one
   (`tableau_add_worksheet_filter`, `mode='all'`): zone gone, reply names `Dash`.
3. Replacement with the same reference (Region include `East` → include `West`): the zone
   stays, reply has no `Also removed`.
4. Replacing `Sheet 2`'s Order Date filter with another reference leaves the zone of
   `Sheet 1`'s Order Date filter (and that filter) in place.
5. A zone of another derivation of the same field (`yr:Order Date:ok`) stays when the
   `none:` filter is replaced with another reference.

Reply cases in `tests/schema_cases/reply_cases_filters.py`:

- `add_relative_date_filter-replaced_zone`: setup categorical Order Date filter
  (`mode='all'`) + `tableau_add_dashboard_filter` (`Dash`, `Sheet 1`, `Order Date`); call
  `_LAST_3_MONTHS`; expect
  `Replaced relative date filter of 'Order Date' on 'Sheet 1'. Also removed: filter card from dashboard 'Dash'.`
- `add_worksheet_filter-replaced_zone`: setup `_LAST_3_MONTHS` +
  `tableau_add_dashboard_filter` (`Dash`, `Sheet 1`, `Order Date`); call
  `tableau_add_worksheet_filter` on Order Date with `mode='all'`; expect
  `Also removed: filter card from dashboard 'Dash'.`

Regenerate `tests/reply_snapshot.json` with `UPDATE_REPLY_SNAPSHOT` set, review the diff
(only the new lines), rerun without it.

Slow / integration tests: none.
