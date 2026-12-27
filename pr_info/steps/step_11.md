# Step 11 — README, LLM test plan and the list of things to look at in Tableau

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_11.md`. This step
> changes documentation only. Make sure every text matches the code of steps 1–10, then
> commit once.

## WHERE

- `README.md`
- `tests/LLM_TEST_PLAN.md`
- `docs/architecture/architecture.md`: only what steps 1–10 left out

## WHAT

`README.md`:

- `tableau_add_dashboard_object`: text, title, blank, image, web page. `parent_zone_id`
  puts it at the end of a `horz`/`vert` container; without it, it lies on top of the
  layout.
- `tableau_add_dashboard_filter`: a filter card, or with `parameter_name` a parameter
  control. `parent_zone_id` as above.
- `tableau_add_dashboard_container`: `parent_zone_id` as above.
- `tableau_build_layout_tree`: the node types `title` (at most one; it shows the stored
  title, else the dashboard's name) and `parameter` (`name`).
- `tableau_remove_parameter`: its parameter controls go with it, and any other use still
  refuses.

`tests/LLM_TEST_PLAN.md`:

- Add a case after PAR-05, e.g. `PAR-06 | Show the parameter Threshold on Overview in
  demo.twbx, below the chart. Save. | Setup: Threshold as in PAR-01, DASH-01. One
  paramctrl zone with param [Parameters].[Parameter 1], inside the column, not on top of
  the chart | full |`.
- Add PAR-06 to the Parameters row and the dashboard-content row of the coverage table.
- Revisit the checks of DASH-07 and DASH-08: the headline can be a title node, and the
  filter goes into a container with `parent_zone_id`.
- Add a section "Look at in Tableau before the merge of #214" listing:
  - an object added to a row and to a column
  - an object added to an even column (decision 15)
  - the height of a legend without a size in a column (decision 16)
  - a title in a rebuilt dashboard
  - a parameter control

`docs/architecture/architecture.md`: check that these entries describe the new behaviour:

- `xml_helpers.py`
- `dashboard_sizing.py`
- `dashboard_xml.py` (`_place_zone`, `_ignored_note`, `_remove_board_zones`)
- `dashboard_build.py` (node kinds)
- the tool count, unchanged at 80

## HOW

Documentation only. Keep the README lines as short as the ones around them.

## ALGORITHM

None.

## DATA

None.

## TESTS

- No new tests. If a test reads `README.md` or `LLM_TEST_PLAN.md` (for example a check
  that every LLM case is in the coverage table), it must keep passing.
- Slow or integration tests: none.
