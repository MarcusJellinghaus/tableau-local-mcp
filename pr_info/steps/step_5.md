# Step 5: Zone lines in the replies of `tableau_create_dashboard` and `tableau_build_layout_tree`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_5.md` (issue #99). Write the
tests first, then the code, and make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_create_dashboard`
- `src/tableau_local_mcp/tools/dashboard_tree.py`: `tableau_build_layout_tree`

## WHAT

No new functions. Both replies include `_format_zone_block(_read_dashboard(root, dash))`.

## ALGORITHM

```
tableau_create_dashboard: replace the line f"**Zones created:** {zone_id_counter - 2}\n\n"
    with the zone block followed by a blank line; the other lines stay
tableau_build_layout_tree: "Successfully built layout tree for dashboard '<name>'.\n\n"
    + zone block + "\n\n" + the save reminder as today
```

## HOW

- Import `_format_zone_block` and `_read_dashboard` from `tableau_local_mcp.dashboard_xml` in
  both modules.
- Build the block after the zones are written, before `_store_workbook`'s return.
- The first line of the layout-tree reply stays, so `tests/test_name_lookups.py` and
  `tests/tools/test_dashboard_tree.py` (`startswith`) keep passing unchanged.
- The add tools and `tableau_modify_dashboard` don't change.

## DATA

`str` replies, as before, now with the zone lines.

## TESTS

`tests/tools/test_dashboard_zones.py` (on `sheet_workbook` / `dashboard_workbook`):

- `tableau_create_dashboard` (vertical, `show_title` without `title`): the reply holds the zone
  block, including the automatic title's line `title (dashboard name) 0,0 100000×6000`; custom
  layout: the title at `0,0 100000×6000`
- `tableau_create_dashboard` with `title='My heading'`: the title's line reads
  `title "My heading" 0,0 100000×6000`
- the worksheet zone id read from the create reply (regex on its zone line) works in
  `tableau_set_dashboard_layout` and as `remove_zone_id` in `tableau_modify_dashboard`
- `tableau_build_layout_tree`: the reply lists the new zones; an id from it works in
  `tableau_set_dashboard_layout` and `tableau_modify_dashboard`

Slow or integration tests: none.
