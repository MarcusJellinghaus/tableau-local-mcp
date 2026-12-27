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
