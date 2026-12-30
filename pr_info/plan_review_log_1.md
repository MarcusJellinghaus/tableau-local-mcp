# review-plan review log 1

## Round 1 — 2026-12-30

**Findings**:

pr_info/steps/step_2.md:62 — medium — The guard test for #245 builds only an inner `vert` container. The issue asks for a test that fails if the planner no longer recognises `vert` or `horz`, so a `horz` rename would go unnoticed. Parametrize the inner container over `vert` and `horz`, for example the inner row with two filter cards that the issue checked in Tableau.
pr_info/steps/step_1.md:56 — medium — The pure-move tests of `_child_boxes` (tests/test_dashboard_sizing.py, `# --- _child_boxes ---` section) and `_move_zone` (tests/test_dashboard_sizing_xml.py) stay in place. The refactoring principles say to map each test to the module it calls and move misplaced tests. Move them to a new `tests/test_dashboard_boxes.py` in this step. The `_plan` + `_child_boxes` combination test can stay.
pr_info/steps/summary.md:62 — medium — The planner adds an accepted limit the issue doesn't have: removing the last blank from `[sized sheet, legend, image, blank]` leaves an unfixed image beside a free worksheet. This goes against issue Expected 6 (an image beside an unsized worksheet is fixed, as today). The summary has no "Open items for the owner" section, so the owner never gets to accept it. List it there.
pr_info/steps/step_4.md:30 — low — The new `_is_free` exception applies to every column, with or without content, but the rule in issue Expected 1 and in `_plan` applies only in a column with unsized content and no free sheet. Removing an unfixed sheetless inner container from a non-even column without content (a file Tableau wrote) no longer frees a sized worksheet. Either limit the exception to such columns or name this in the step.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 62), parametrize the #245 guard test over inner container types `vert` and `horz`, so a rename of either fails the test. For `horz`, use the inner row with two filter cards that the issue checked in Tableau.
- In pr_info/steps/step_1.md (around line 56), add a sub-task that moves the pure-move tests to a new `tests/test_dashboard_boxes.py`. These are the `_child_boxes` tests (the `# --- _child_boxes ---` section of tests/test_dashboard_sizing.py) and the `_move_zone` tests (tests/test_dashboard_sizing_xml.py). Leave the `_plan` + `_child_boxes` combination test where it is.
- In pr_info/steps/summary.md, add an 'Open items for the owner' section. List the accepted limit there: removing the last blank from `[sized sheet, legend, image, blank]` leaves an unfixed image beside a free worksheet, which contradicts issue Expected 6. The owner must accept it or ask for a fix.
- In pr_info/steps/step_4.md (around line 30), limit the new `_is_free` exception to columns with unsized content and no free sheet, as in issue Expected 1 and `_plan`. Removing an unfixed sheetless inner container from a non-even column without content must still free a sized worksheet. Add a test for that case.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-30

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
