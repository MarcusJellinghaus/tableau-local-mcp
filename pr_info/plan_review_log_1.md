# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_5.md:34 — medium — If `hide_gridlines` no longer adds a format to the `axis` list, a call that sets only `hide_gridlines` reaches the "No axis changes specified." check in `tableau_set_axis` and fails. It would also create an empty `axis` style-rule. The plan should change that check and create the `axis` rule only when there are axis formats. TESTS (line 69) should add a call with only `hide_gridlines`.

pr_info/steps/step_1.md:55 — medium — `_is_aggregated_ref` counts every non-`none` prefix that has a `qk` part, so continuous dates (`tdy:Date:qk`, `tyr:…:qk`) count as aggregated. A date dimension is then accepted as `angle` (against decision 3) and a Pie `size` with a continuous date becomes `<wedge-size>`. Step 6 (line 57) uses its own aggregation allow-list for the same question. Use one allow-list in a lower-layer module that both steps share, and add a continuous date → False case to the TESTS on line 68.

pr_info/steps/step_3.md:33 — medium — The new `_field_caption(root, field)` repeats `dashboard_layout_xml._field_caption(root, ref)`, which already finds a field's caption in the datasource the ref names. Both modules are in the same import-linter layer, so neither can import the other. Move the existing helper down to `xml_helpers`, extend it there for set captions, and use it from both modules instead of a second copy.

pr_info/steps/step_4.md:49 — low — `_dashboard_style(dash)` runs whenever a dashboard is given, so a theme call with `dashboard_name` and no dashboard or background colour (e.g. only `font_family`) leaves an empty `<style>` on the dashboard. Call it only when `background_color` or `dashboard_background_color` is given.

pr_info/steps/step_1.md:76 — low — The note about a pie without an angle is added to both `tableau_set_mark_type` and `tableau_modify_worksheet`, but the TESTS item only says "set to Pie". It should test both tools.

pr_info/steps/step_3.md:61 — low — Step 3 adds `_ref_datasource` and `_insert_in_ds_order` to `palette_xml`, and maybe `formula_text`, as the summary's import arrows show (summary.md:84). Step 3 doesn't update `docs/architecture/architecture.md` for these; only step 2 does, and step 2 has fewer imports.

**Decisions**:

tasks

- In pr_info/steps/step_5.md (around line 34): `hide_gridlines` no longer adds a format to the `axis` list, so change the plan for `tableau_set_axis` in two ways. First, the "No axis changes specified." check must also count `hide_gridlines`, so a call that sets only `hide_gridlines` does not fail. Second, create the `axis` style-rule only when there is at least one axis format, so no empty rule is written. In the TESTS section (around line 69), add a case that calls `tableau_set_axis` with only `hide_gridlines` and checks that it works and leaves no empty `axis` style-rule.
- In pr_info/steps/step_1.md (around line 55): `_is_aggregated_ref` must not treat continuous dates (e.g. `tdy:Date:qk`, `tyr:...:qk`) as aggregated. Replace the check "any non-`none` prefix with a `qk` part" with an explicit allow-list of aggregation prefixes. Put that allow-list in a lower-layer module and have both step 1 and step 6 (step_6.md around line 57) use it instead of separate lists. Update step 6 to match. In the step 1 TESTS (around line 68), add a case where a continuous date returns False, and say that a date dimension is rejected as `angle` and does not become `<wedge-size>`.
- In pr_info/steps/step_3.md (around line 33): drop the new `palette_xml._field_caption(root, field)`. Plan instead to move the existing `dashboard_layout_xml._field_caption(root, ref)` down to `xml_helpers`, extend it there to handle set captions, and use it from both `dashboard_layout_xml` and `palette_xml`. Note the import change this causes.
- In pr_info/steps/step_4.md (around line 49): call `_dashboard_style(dash)` only when `background_color` or `dashboard_background_color` is given. A theme call with `dashboard_name` and only, say, `font_family` must not leave an empty `<style>` on the dashboard. Add a test for that case.
- In pr_info/steps/step_1.md TESTS (around line 76): test the note about a pie without an angle through both `tableau_set_mark_type` and `tableau_modify_worksheet`, not just a generic "set to Pie".
- In pr_info/steps/step_3.md (around line 61): add an item that updates `docs/architecture/architecture.md` for the imports step 3 adds to `palette_xml` (`_ref_datasource`, `_insert_in_ds_order`, `formula_text` if used, and the shared `_field_caption` from `xml_helpers`). Make sure they match the import arrows in summary.md (around line 84).

**Changes**:

applied
applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

pr_info/steps/step_7.md:72 — high — The TESTS and DATA (line 67) assume a Sheet 1 that has only Product on Rows. That is the issue's Tableau sample, not the test fixtures. In `tests/tools/test_annotations.py` the `workbook` fixture puts Amount on Rows and Region on Columns. The schema-case base workbook has `sum:Amount:qk` on Columns (`cases_annotations.py:41`). Step 6 refuses a shelf that holds a field but gets no position, so every planned call with only `rows_position` and Product values fails. The TESTS item must give a position for both shelves of each fixture: two numbers for the measure axis and Region values for the text shelf. Name the actual fixture values for the "exact corners" tests.

pr_info/steps/step_7.md:79 — high — The schema and reply cases get only `rows_position`. `_ADD_ANNOTATION` (`cases_annotations.py:53`) and `_ANNOTATION_PEAK` (`reply_cases_format.py`) both run on a Sheet 1 that has `sum:Amount:qk` on Columns, so they also need `cols_position` with two numbers. `_ANNOTATION_PEAK` is also the setup of `remove_annotation-count` and `remove_annotation-one`, so those cases fail too. Check the shelves of `build_annotation_sample` (demo.twbx Sheet 1) the same way before choosing its position.

pr_info/steps/step_4.md:23 — medium — From step 4 the sheet background is written to `style-rule element='table'`. `_analyze_worksheet` reads `background-color` only from the `worksheet` rule until step 8, so the describe output drops the sheet background for four commits. The summary's own reason for moving the palette reader into step 3 (no describe regression between commits) applies here as well. Move the `table` background read and its test into step 4.

**Decisions**:

tasks

- In pr_info/steps/step_7.md (TESTS around line 72, DATA around line 67): stop assuming a Sheet 1 with only Product on Rows. Base the planned calls on the real fixtures. The `workbook` fixture in `tests/tools/test_annotations.py` has Amount on Rows and Region on Columns, and the schema-case base workbook in `cases_annotations.py:41` has `sum:Amount:qk` on Columns. Step 6 refuses a shelf that holds a field but gets no position, so give a position for both shelves in every call: two numbers for the measure axis and a Region value for the text shelf. Name the actual fixture values the "exact corners" tests expect.
- In pr_info/steps/step_7.md (around line 79): the schema case `_ADD_ANNOTATION` (`cases_annotations.py:53`) and the reply case `_ANNOTATION_PEAK` (`reply_cases_format.py`) run on a Sheet 1 with `sum:Amount:qk` on Columns. Add a `cols_position` with two numbers to both, alongside `rows_position`. Note that this also fixes the dependent cases `remove_annotation-count` and `remove_annotation-one`, which use `_ANNOTATION_PEAK` as setup. Check which shelves Sheet 1 of `build_annotation_sample` (demo.twbx) actually has before choosing its positions.
- In pr_info/steps/step_4.md (around line 23): move the update to `_analyze_worksheet` that reads `background-color` from the `style-rule element='table'` rule, with its test, from step 8 into step 4. Step 4 starts writing the sheet background there, so the describe output must not lose it between commits. Remove the moved item from step 8.

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

pr_info/steps/step_3.md:86 — high — The plan has the palette tool name a custom palette after the datasource encoding has already been replaced. `tableau_set_color_palette` makes the encoding first (`enc = _palette_encoding(...)`, which removes this field's datasource encoding) and only then calls `_palette_name` (line 86). By then `_palette_name` can no longer see the field's own palette (ALGORITHM line 116). So a second call with custom colours finds `Product` taken, names the palette `Product (<ds label>)` and leaves the first palette behind. That breaks final-round decision 7 and `test_custom_dimension_colors_twice_leave_one_palette` (TESTS line 142). The HOW should say to call `_palette_name` before `_palette_encoding` replaces the encoding. TESTS should also add a check that a second call on the same field keeps the name `Product`.

**Decisions**:

tasks

- In pr_info/steps/step_3.md HOW (around line 86): in `tableau_set_color_palette`, call `_palette_name` before `_palette_encoding` replaces the field's datasource encoding. That way `_palette_name` (ALGORITHM around line 116) still sees the field's own palette and reuses its name. In TESTS (around line 142), extend `test_custom_dimension_colors_twice_leave_one_palette`, or add a test next to it, so it checks that a second call with custom colours on the same field keeps the palette name `Product`, does not create `Product (<ds label>)`, and leaves only one palette.

**Changes**:

applied
applied

## Round 4 — 2026-12-27

**Findings**:

`pr_info/steps/step_6.md:58` — medium — For a measure axis, the plan accepts a field only when its column's datatype is `integer` or `real`. A count of a text dimension (`cnt:Product:qk`, `ctd:…:qk`) is aggregated (decision 1 accepts any aggregated `:qk` measure), but its column is `string`. Such a shelf is refused as "neither a text field nor an aggregated measure", which is the wrong reason. For `cnt`/`ctd`, check the aggregation prefix rather than the column datatype.

**Decisions**:

dismiss

**Changes**:

dismiss
