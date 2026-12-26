# Step 14: `tableau_list_dashboards`: the overview line from #99

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_14.md`). Implement
> step 14 only:
> 1. Write the tests.
> 2. Rewrite `tableau_list_dashboards`:
>    - read the direct dashboards only;
>    - one line each from `_format_dashboard_overview(_read_dashboard(root, db))`;
>    - the stopping point without a hint.
> 3. Update the old Markdown tests, the `description=` text and `README.md`, and add a row
>    to `tests/tools/test_reply_sizes.py`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/dashboards.py` (595 lines: the new code must be
  shorter than the old; remove imports it no longer needs, such as `_zone_kind`, if
  nothing else uses them)
- Modified: `tests/tools/test_sheet_lists_compact.py`
- Modified: `tests/tools/test_dashboards.py`, `tests/tools/test_dashboard_zones.py`,
  `tests/tools/test_dashboard_tree.py` and others asserting `**Dashboards (`;
  `tests/tools/test_reply_sizes.py`; `README.md`

## WHAT

`tableau_list_dashboards` only; no new functions.

## HOW

- Import `_format_dashboard_overview` and `_read_dashboard` from `dashboard_layout_xml`.
- Import `_fit` from `reply_stop`.

## ALGORITHM

```
dashboards = root.findall("./dashboards/dashboard"); none -> "No dashboards found."
lines = [_format_dashboard_overview(_read_dashboard(root, db)) for db in dashboards]
return _fit(lines, head=f"{len(dashboards)} dashboards")
```

## DATA

```
2 dashboards
Overview 1300×800, 31 zones, 12 sheets
Story 1 (story) 1016×964, 3 zones, 0 sheets
```

## TESTS

In `tests/tools/test_sheet_lists_compact.py`:
- every dashboard and story is named once; the dashboards nested in a story are not
  listed;
- above the stopping point (many dashboards): `N of M shown` with no hint.

Add the `tableau_list_dashboards` row to `tests/tools/test_reply_sizes.py`.

Slow or integration tests: none.
