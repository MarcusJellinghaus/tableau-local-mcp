# Step 3 — Shared filter with values or "all"

## LLM prompt

> Read `pr_info/steps/summary.md`, `pr_info/steps/step_3.md` and issue #266 (section 2,
> defaults and constraints). Implement step 3 only, tests first. Keep the project's checks
> passing.

## WHERE

- New: `src/tableau_local_mcp/filter_sharing.py`
- `filter_groups.py`, `tools/filters_worksheet.py`
- `.importlinter` (same layer as `dashboard_build`), `docs/architecture/architecture.md`

## WHAT

- `filter_groups.py`: `_next_filter_group(root) -> int` — 1 + highest number on any
  `<filter>` of the whole workbook (`root.iter("filter")`: shared views and stories count).
- `filter_sharing.py`:
  - `_replace_filter(root, ws, filt, info, ds, *, legacy_ref="") -> _Replaced`
    (`removed`, `zones`, `repairs`, `notes`) — the block now in both add tools, moved
  - `_check_sheet_datasource(ws, ds) -> None`
  - `_share_filter(root, sheets, template, info, ds, group: int) -> list[_Replaced]`
  - `_sheets_with_card(root, names, column) -> list[str]` — sheets with a filter box
    (window card) or a dashboard filter card on the column
- `filters_worksheet.py`: input `shared_worksheet_names: list[str] | None`.

## HOW

- The shared checks (all refusals below), the placement and the reply sentences live in
  `filter_sharing.py`; the tool module only calls them. `tools/filters_worksheet.py` must stay
  ≤600 lines.
- `add_worksheet_filter` and `add_relative_date_filter` both call `_replace_filter`
  (behaviour unchanged for one sheet).
- `add_worksheet_filter` finds every named sheet with `_worksheet_named`.
- Refused with a shared list: `filter_type` quantitative (so also `apply_to='rows'`); fewer
  than two different sheets; a sheet whose view lists data sources (Parameters aside) but not
  the filter's.
- Filter box (`mode='all'`): only on `worksheet_name`.
- Without `values` and mode not `all`: keep today's "'values' required" refusal (step 4
  replaces it).

## ALGORITHM

```
first = _worksheet_named(root, worksheet_name)
sheets = unique elements([first, *(_worksheet_named(root, n) for n in shared_worksheet_names)])
refuse fewer than two; check datasources
template = _categorical_filter(...); group = _next_filter_group(root)
for ws in sheets: copy template, set filter-group, _replace_filter
note = _sharing_note(root, first.get("name"), all removed, replaced=True)
cards = _sheets_with_card(root, names of sheets after first, column)
```

Duplicates are dropped by resolved worksheet, not by input text, so `A` plus `a` is one
sheet. `_sharing_note`, the card lookup and the reply use the worksheets' real names, so the
note never names the edited sheet.

## DATA

Reply, per sheet:
`Shared filter none:Region:nk: added on 'B', 'C'; replaced on 'A'.`, then the field notes,
the `_sharing_note` sentence (sheets of an old group not named), `Filter cards on 'B' stay.`,
and the removed board cards and repairs as today.

## TESTS

- `tests/tools/test_shared_filter_add.py`: two and three sheets; one already filtered on the
  field; mode `all` (box only on the first sheet); a second shared filter gets another number,
  also above one in `shared-views` or a story; old group partly named → note; existing cards
  named; each refusal leaves the workbook unchanged; names match in any case; `A` plus `a`
  is refused as fewer than two sheets; `worksheet_name` in another case, on a sheet of an old
  group, is never named by the note; replacing or
  removing one sheet's filter afterwards still gives the sharing note; `duplicate_worksheet`
  keeps the number.
- `tests/test_filter_groups.py`: `_next_filter_group` (none, several, set `ui-builder`
  ignored).
- `tests/schema_cases/cases_filters.py`, `reply_cases_filters.py` + snapshots.
- Slow or integration tests: none.
