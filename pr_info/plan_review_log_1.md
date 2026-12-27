# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_1.md:70 — high — `_kind_notes` finds the "other" filter through `_field_info(col, ds, ("none",), "qk")`. For an aggregated calculation, `_field_info` corrects `none` to `usr`, so the "other" ref is the ref of the filter just inserted. Every total filter on an aggregated calculation would then reply "The filter usr:X:qk on single rows stays." Skip the lookup when the other ref equals the new filter's ref (or when the field is aggregated).
pr_info/steps/step_1.md:88 — high — The TESTS item has no case for a total (default) quantitative filter on an aggregated calculation, which would catch the self-match above. Add it: the reply has "It filters the total per mark." and no "stays" sentence.
pr_info/steps/step_1.md:99 — low — The decision "`rows` on a dimension or date: accepted, without effect" is only tested with a date. Add a non-date dimension or a group with `apply_to="rows"` (same reference as without it, no kind sentence).
pr_info/steps/step_3.md:46 — low — HOW places the block before the hide/show block, after blocks 1–3 have already changed the tree. The next sentence says the empty-list and "no filter" checks run before any other block changes the tree. These contradict each other. Either move the checks to the top or drop the claim; the copy-on-success already covers atomicity.
pr_info/steps/step_3.md:47 — low — The measures are resolved against `_find_ws_datasource(root, ws, params.datasource_name)`, not against the datasource named in the Measure Names filter's column (`[ds].[:Measure Names]`). On a sheet with several datasources, members could be written from another datasource than the filter's. Take the datasource from the filter column.
pr_info/steps/step_3.md:79 — low — DATA defines the reply "The measures are unchanged." (same list and order), but no TESTS item covers it.
pr_info/steps/step_2.md:10 — low — The WHERE list leaves out `README.md`, although step 2 changes the behaviour and description of `measure_filter` in `tableau_create_worksheet` (order, dimensions refused). The issue asks to update the README lines.

**Decisions**:

tasks

- pr_info/steps/step_1.md:70 — In the `_kind_notes` description, skip the lookup of the "other" filter when its ref equals the ref of the filter just inserted, or when the field is an aggregated calculation. `_field_info` corrects `none` to `usr` for aggregated calculations, so without this a total filter on an aggregated calculation would wrongly reply "The filter usr:X:qk on single rows stays."
- pr_info/steps/step_1.md:88 — Add a TESTS item: a total (default) quantitative filter on an aggregated calculation. Its reply contains "It filters the total per mark." and no "stays" sentence.
- pr_info/steps/step_1.md:99 — Add a TESTS item for `apply_to="rows"` on a non-date dimension or a group. It gives the same reference as without `apply_to`, and no kind sentence.
- pr_info/steps/step_3.md:46 — Fix the contradiction in HOW. Move the empty-list and "no filter" checks to the top, before blocks 1–3 change the tree, so the claim that they run before any other block holds. Or drop the claim and rely on copy-on-success for atomicity. Pick one and make the text consistent.
- pr_info/steps/step_3.md:47 — Resolve the measures against the datasource named in the Measure Names filter's column (`[ds].[:Measure Names]`), not `_find_ws_datasource(root, ws, params.datasource_name)`. Add a TESTS item for a sheet with several datasources.
- pr_info/steps/step_3.md:79 — Add a TESTS item for an unchanged list (same measures, same order) that expects the reply "The measures are unchanged."
- pr_info/steps/step_2.md:10 — Add `README.md` to the WHERE list, and add a step to update the README lines on `measure_filter` in `tableau_create_worksheet`: it keeps the given order and refuses dimensions.

**Changes**:

applied
applied
applied
applied
applied
applied
applied
applied
