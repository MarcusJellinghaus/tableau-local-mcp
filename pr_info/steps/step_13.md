# Step 13 — README and LLM test plan

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_13.md`. This step
> changes documentation only. Make sure every text matches the code of steps 1–12, then
> commit once.

## WHERE

- `README.md`
- `tests/LLM_TEST_PLAN.md`
- `tests/llm_test_setups.py`: the setup of the new case PAR-06
- `docs/architecture/architecture.md`: only what steps 1–12 left out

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
- No section for the manual checks in Tableau: they are open items for the owner
  (`summary.md`).

`tests/llm_test_setups.py`:

- PAR-06 says "Setup:", so it needs an entry in `BEFORE`; without one, `Case.refusal()`
  refuses it and `test_setups_belong_to_cases_that_ask_for_one` fails. Add
  `"PAR-06": _with(THRESHOLD, _fields(_BIG_ORDER), *_dashboards("Overview"))`, the
  Threshold parameter of `_threshold` plus the Overview dashboard of `_overview`, next to
  the other `PAR-*` entries.

`docs/architecture/architecture.md`: check that these entries describe the new behaviour:

- `xml_helpers.py`
- `dashboard_sizing.py`
- `dashboard_xml.py` (`_place_zone`, `_ignored_note`, `_remove_board_zones`)
- `dashboard_build.py` (node kinds) and its import line (`xml_helpers`)
- the tool modules, `tools/dashboard_objects.py` included (step 4)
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
- `tests/test_llm_test_run.py` must keep passing, in particular
  `test_setups_belong_to_cases_that_ask_for_one` (PAR-06 has its setup).
- Slow or integration tests: none.
