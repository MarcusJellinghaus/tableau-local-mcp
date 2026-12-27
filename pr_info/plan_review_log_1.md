# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_1.md:94 — high — When a column has no kept free child (all children sized, plus an unsized headline or filter), each headline or filter still gets an extra `_CONTENT_PX` of 50. Nothing absorbs it, so `sum(extents)` exceeds `length`. Example: headline + 450px + 450px on a 900px dashboard. `_child_boxes` then puts the last child past the container's edge (w/h above 100000), and the existing "computed" `_check_zone` in `_build_zone` refuses valid decision-4 input. The extents must be clamped or normalised to the container.
pr_info/steps/step_1.md:88 — medium — In the decision-4 rounding case (the percentages add up to between 98 % and 102 %), the plan doesn't say what extent the kept largest child gets. It should be `rest`, so the extents fill the container exactly; otherwise the boxes overshoot or leave a gap.
pr_info/steps/step_5.md:73 — medium — Nested children are built with `plan.extents[i]` as the parent length. For the kept child of a column, that extent already has `_CONTENT_PX` taken off. A percentage or share inside it is then computed against length − 50. Decision 2 says an unsized text or filter counts as 0, "also for a percentage inside a container whose height depends on it". This also contradicts summary.md:20-21, which uses `_CONTENT_PX` only for the w/h share.
pr_info/steps/step_1.md:104 — medium — TESTS has no `_plan` case for the "approximate" note (a computed px value next to a content child), and no `_plan` outcome for `[chart, filter, chart]` in `vert` (first chart fixed at its share, last chart kept free). Only `_free_runs` is tested for that input. Both behaviours are in the ALGORITHM (lines 92-95) and in issue decisions 1 and 2.
pr_info/steps/step_5.md:91 — medium — The "headline + two charts" case doesn't check the fit of the sheets in the inner even container. No test combines a sized child with two adjacent free charts (inner even container plus `fit-width`/`fit-height`). The issue's Tests list asks for exactly that: "Some children with a size: the inner even container and the fit of the free sheets".
pr_info/steps/summary.md:37 — medium — `dashboard_sizing.py` collects the planner, reference size, boxes, writers, viewpoint/zoom, fits, `_in_flow`/`_set_child_size`, removal/repair and the resize note over steps 1, 2, 7, 8 and 9. With docstrings it is likely to pass the 600-line limit, and no step plans a split, for example planner and XML writers in separate modules.

**Decisions**:

tasks

- In pr_info/steps/step_1.md ALGORITHM (around line 94): when a column has no kept free child (all children sized, plus unsized headlines/filters), specify that the extents are normalised to the container so sum(extents) == length (e.g. take the headline/filter _CONTENT_PX from the sized children proportionally, or clamp the last extent), so _child_boxes never places a child past the container edge and _check_zone accepts valid decision-4 input. Add a TESTS entry for headline + 450px + 450px on a 900px dashboard asserting sum(extents) == length and all boxes within the container.
- In pr_info/steps/step_1.md (around line 88), state that in the decision-4 rounding case (percentages sum to 98-102 %) the kept largest child gets extent `rest`, so the extents fill the container exactly; add a TESTS entry checking sum(extents) == length for that case.
- In pr_info/steps/step_5.md (around line 73), build nested children against the kept child's full container extent (not the extent with _CONTENT_PX subtracted), so a percentage or share inside it follows decision 2 (unsized text/filter counts as 0) and matches summary.md:20-21, where _CONTENT_PX is used only for the w/h share. Make the plan say explicitly which length is passed and add a test with a percentage child inside such a container.
- In pr_info/steps/step_1.md TESTS (around line 104), add _plan cases for (a) the 'approximate' note: a computed px value next to a content child, and (b) [chart, filter, chart] in vert: first chart fixed at its share, last chart kept free.
- In pr_info/steps/step_5.md TESTS (around line 91), add a case combining a sized child with two adjacent free charts that checks the inner even container and the fit-width/fit-height of the free sheets, as the issue's Tests list requires.

**Changes**:

applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

pr_info/steps/step_5.md:73 — medium — For a child that isn't the kept one, the length passed to its nested children is `plan.extents[i]`. After the normalisation in step_1.md:98, that value is scaled, while the child's `fixed-size` stays at its computed pixels (step_1.md:100). Example: headline + `vert '450px'[chart '50%', chart]` + `'450px'` on a fixed 900px dashboard. The scaled extent is about 426, so the 50% chart gets about 213 px instead of 225. This contradicts decision 2 (an unsized text counts as 0, also for a percentage inside a container whose height depends on it). Nested children of a fixed child should be built against `plan.fixed[i]`, and a test case is needed for it.
pr_info/steps/step_8.md:36 — low — `_resize_note` makes `dashboard_sizing` import `replies._count`. But summary.md:37 says the module imports only `xml_order`, and step_1.md:15 documents only `dashboard_sizing` → `xml_order` in architecture.md. Step 8 doesn't update the documented import rule.
pr_info/steps/step_1.md:74 — low — `_reference_size` treats `min == max` as fixed whatever `sizing-mode` says. The existing `_fixed_dimension` in `dashboard_xml.py` returns None for `sizing-mode` `automatic`/`range`. So a range dashboard with equal bounds would be refused (exact) here, while elsewhere it counts as not fixed. The plan should state the same `sizing-mode` check.
pr_info/steps/step_9.md:35 — low — `_repair_container` "acts only when the container is in flow". But `_in_flow` (step_7.md:24) tests the zone's parent, not the zone itself. The check needed is that the container is a `horz`/`vert` flow outside `is-pixels` zones. As worded, the implementer may call `_in_flow(container)` and skip valid repairs.

**Decisions**:

tasks

- In pr_info/steps/step_5.md (around line 73), build the nested children of a fixed (not kept) child against `plan.fixed[i]` (its computed pixels), not the normalised `plan.extents[i]`, so a percentage inside follows decision 2. Add a test: headline + vert '450px'[chart '50%', chart] + '450px' on a fixed 900px dashboard, asserting the 50% chart gets 225 px.
- In pr_info/steps/step_8.md (around line 36), either avoid importing `replies._count` from `dashboard_sizing` or add a step that updates the documented import rule (summary.md:37 and the architecture.md entry from step_1.md:15, plus .importlinter if it constrains this) to allow `dashboard_sizing` → `replies`.
- In pr_info/steps/step_1.md (around line 74), make `_reference_size` apply the same `sizing-mode` check as `_fixed_dimension` in dashboard_xml.py (automatic/range are not fixed even when min == max), and add a test for a range dashboard with equal bounds.
- In pr_info/steps/step_9.md (around line 35), reword the condition for `_repair_container`: it acts when the container itself is a horz/vert flow container outside is-pixels zones; state explicitly that this is not `_in_flow(container)` (which tests the parent).

**Changes**:

applied
applied
applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
