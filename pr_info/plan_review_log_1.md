# review-plan review log 1

## Round 1 — 2026-12-30

**Findings**:

pr_info/steps/step_2.md:57 — medium — The issue requires that a story with no zone for the worksheet also refuses the legend or filter card, but no test covers a story (`tableau_add_dashboard_filter` on a storyboard whose sheet has no worksheet zone). Add a refusal case for a story.
pr_info/steps/step_1.md:39 — medium — The issue's constraint (#177) says that once a blank is free, removing it can clear the worksheet's fixed size in that column. Before this change the blank was fixed, so `_remove_zones` never repaired the container; now it will. Example: removing the blank from [Sheet 1 300px, legend, blank] makes Sheet 1 fill the rest. The plan neither states this expected behaviour nor tests it. Add one test through `tableau_modify_dashboard` `remove_zone_id` that pins the result.
pr_info/steps/step_2.md:66 — low — The tree tests check the refusal only for a filter node. The issue was first seen with legends, so add a legend node whose worksheet isn't in the tree. Also, the tree filter case needs a worksheet filter on that sheet first, or it hits the filter error instead of the refusal.
pr_info/steps/step_1.md:51 — low — The layout-tree test places a color legend of Sheet 1, but `BASE_TWB` has no color encoding on Sheet 1. The test must add one first, or it fails with the encoding error.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 57), add a refusal test case for a story: calling tableau_add_dashboard_filter (and the legend equivalent) on a storyboard whose target sheet has no worksheet zone must be refused with the same error as for a dashboard.
- In pr_info/steps/step_1.md (around line 39), state the expected behaviour when a now-free blank is removed: removing the blank from [Sheet 1 300px, legend, blank] lets _remove_zones repair the container so Sheet 1's fixed size in that column is cleared and it fills the rest. Add a test through tableau_modify_dashboard with remove_zone_id that pins this result.
- In pr_info/steps/step_2.md (around line 66), add a tree test case with a legend node whose worksheet isn't in the tree, and assert the refusal. Also change the existing tree filter case so it first adds a worksheet filter on that sheet. Without that filter, the case hits the missing-filter error and never reaches the refusal.
- In pr_info/steps/step_1.md (around line 51), change the layout-tree legend test so it first adds a color encoding to Sheet 1 (BASE_TWB has none). Otherwise placing the color legend fails with the encoding error.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-30

**Findings**:

pr_info/steps/step_1.md:57 — medium — This test says to first give Sheet 1 a color encoding because "`BASE_TWB` has none". That is wrong: Sheet 1 in `BASE_TWB` already has `<color column='[federated.sales].[none:Region:nk]'/>`, and the existing case `add_dashboard_filter-legend_on_top` places Sheet 1's color legend with no setup. Drop the `tableau_add_encoding` setup and the wrong claim (it came from the round-1 change).
pr_info/steps/step_2.md:60 — medium — In `BASE_TWB`, Sheet 2 has empty `<encodings/>`. So "a color legend of Sheet 2 is refused with … place it on the dashboard first" fails with the encoding error, which is exactly what the next case (line 63) expects. Lines 60, 64 and 66 (refusal, hidden zone accepted, story legend refused) must first give Sheet 2 a color encoding with `tableau_add_encoding`, as the tree cases at lines 70–71 already do.
pr_info/steps/step_2.md:65 — low — Once step 2 is in, the tools refuse an orphan legend, so the "orphan legend already in the file" case can't be set up through them. Say that the setup writes the zone into the XML (for example with `_replace_once` on `BASE_TWB`). The same applies to step_3.md:61 (a legend of Sheet 2 that was never on the board).

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 57), remove the tableau_add_encoding setup step from the layout-tree legend test. Also remove the claim that BASE_TWB has no color encoding on Sheet 1. Sheet 1 already has a color encoding on Region, as the existing add_dashboard_filter-legend_on_top case shows.
- In pr_info/steps/step_2.md, the cases at lines 60, 64 and 66 are: the Sheet 2 color legend refusal, the hidden zone being accepted, and the story legend refusal. Add a setup step to each that first gives Sheet 2 a color encoding with tableau_add_encoding, as the tree cases at lines 70-71 already do. Without it, these cases hit the encoding error instead of the behaviour they are meant to test.
- In pr_info/steps/step_2.md (around line 65), state that the setup for the 'orphan legend already in the file' case writes the legend zone straight into the XML, for example with _replace_once on BASE_TWB. The tools refuse an orphan legend once step 2 is in, so they cannot build this setup. Make the same change in pr_info/steps/step_3.md (around line 61) for the Sheet 2 legend that was never on the board.

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-30

**Findings**:

pr_info/steps/step_1.md:53 — medium — The plan only tests the blank rule by calling `_plan` directly, and the summary says "one change covers both" the layout tree and the add tools. That is not quite true. In the layout tree, `_free_runs` first puts adjacent unsized children (two blanks, or a blank next to an image) into an inner even container of kind `vert`. `_plan` then sees no child of kind `blank`, so nothing gets the rest of the height. That container stays fixed at the full remaining height and still squeezes the legends. The "Two blanks" case passes at the `_plan` level but not when the column is built from a tree. Either state this limit or add a tree-level test with two adjacent blanks that pins the behaviour you want.
pr_info/steps/step_3.md:50 — medium — Sheet 1 in `BASE_TWB` has no worksheet filter. So "removing Sheet 1's only zone removes its color legend and filter card" needs a setup step that first adds a worksheet filter on Sheet 1 with `tableau_add_worksheet_filter`. Without it, building the filter node fails with the filter error. The same setup gap was fixed for step 2 in round 2.

**Decisions**:

dismiss

**Changes**:

dismiss
