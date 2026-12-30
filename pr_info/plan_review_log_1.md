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
