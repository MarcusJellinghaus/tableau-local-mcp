# Step 4: docs

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`) of issue
#236. Steps 1 to 3 are done. Docs only; one commit.

## WHERE

- `README.md`
- `docs/architecture/architecture.md`
- `tests/LLM_TEST_PLAN.md`
- `tests/llm_test_setups.py`: a `DASH-13` entry in `BEFORE`

## WHAT

`README.md`, the lines of the changed tools:

- `tableau_add_dashboard_filter`: also a sheet's colour, size or shape legend with
  `worksheet_name` and `legend_type`; in a row give `w`
- `tableau_build_layout_tree`: node types `color-legend`, `size-legend`, `shape-legend`
  (`worksheet`); in a row give a pixel size such as `160px`
- `tableau_set_legend`: on the sheet only; a dashboard legend comes from
  `tableau_add_dashboard_filter`
- `tableau_add_encoding`, `tableau_remove_encoding`: the old field's legends go from dashboards
  and from the sheet

`docs/architecture/architecture.md`:

- new bullet `legend_xml.py`: legend types, the type check, the first pane's reference and the
  zone attributes, shared by `tableau_add_dashboard_filter`, the layout tree and
  `tableau_set_legend`; imports nothing from the package
- `dashboard_build.py` bullet: legends among the node types
- `dashboard_xml.py` bullet: `_remove_board_zones` also removes a sheet's legends
- `field_reading.py` / `field_removal.py` bullets: legend zones are places; legends on a
  dashboard are changeable, with the `remove_zone_id` sentence
- import rules: `dashboard_build` → `legend_xml`; `legend_xml` in the lowest-but-one layer

`tests/LLM_TEST_PLAN.md`:

- new row `DASH-13`: "On Overview in demo.twbx, show what the colours of Sheet 1 mean. Save." Check:
  setup DASH-01 with a field on Sheet 1's Color; one zone `type-v2='color'` named Sheet 1 whose
  `param` is the sheet's colour reference; it doesn't cover the chart; level `full`
- Coverage table: add DASH-13 to "Dashboard content and layout" and "Encodings and colours"

`tests/llm_test_setups.py`: a `DASH-13` entry in `BEFORE`, built like the other setups (XML
written by hand, not by the server): the Overview dashboard of DASH-01 (`_dashboards("Overview")`)
plus, on Sheet 1, a `<color column=…>` in the pane's `<encodings>` and its `column-instance` in
the sheet's `datasource-dependencies`. Without it, the case's "Setup:" has no setup.

## TESTS

- `tests/test_llm_test_run.py::test_setups_belong_to_cases_that_ask_for_one` passes with DASH-13
  (its "Setup:" now has a `BEFORE` entry)
- `tests/test_llm_test_run.py::test_prepared_workbook_is_valid` (parametrized over `BEFORE`)
  passes for `DASH-13`
- the whole suite still passes

Slow or integration tests: none.
