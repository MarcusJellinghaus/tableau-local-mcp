# review-plan review log 1

## Round 1 — 2026-12-24

**Findings**:

pr_info/steps/summary.md:35 — medium — Decision "bugs the tests find become issues" (#6) has no owner: the `tableau_create_worksheet` bug issue (`params.measure_filter` missing from `CreateWorksheetInput`) is called "a separate follow-up", but no step or PR item says who files it or when. Add an explicit item, e.g. "file the bug issue and link it in the xfail reason / PR description", so the strict xfail doesn't become the only record.
pr_info/steps/step_1.md:82 — low — The strict xfail on the `worksheet` case has no `raises=AssertionError`. Any exception in that case (a wrong kwarg, a model `ValidationError`, a fixture error) also counts as the expected failure. Narrowing it to the XPath assertion keeps the xfail tied to the known bug.
pr_info/steps/step_2.md:90 — low — The issue's acceptance check "changing one tool's input schema makes the snapshot test fail" is planned as a manual edit of `server.py` followed by a revert. That goes against "No manual tests" (planning_principles) and risks a stray `server.py` change in the commit. A cheaper automated alternative: assert that `_current()` with one schema value changed is not equal to the loaded snapshot. Otherwise keep it, but state that the check is not part of the committed suite.

**Decisions**:

tasks

- In pr_info/steps/summary.md (around line 35), add an explicit owned step for filing the `tableau_create_worksheet` bug issue (`params.measure_filter` missing from `CreateWorksheetInput`). Say when it is filed, for example before step 1's xfail lands, and require the issue number or URL in the strict xfail `reason` string, so the xfail is not the only record of the bug.
- In pr_info/steps/step_1.md (around line 82), change the planned strict xfail on the `worksheet` case to `pytest.mark.xfail(strict=True, raises=AssertionError, reason=...)`, so that only the known XPath-assertion failure counts as expected and other exceptions still fail the test.
- In pr_info/steps/step_2.md (around line 90), replace the manual edit-and-revert of `server.py` with an automated test in the committed suite. The test copies the `_current()` snapshot data, changes one tool's input-schema value, and asserts the result is not equal to the loaded snapshot. Remove the manual `server.py` edit from the plan.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-24

**Findings**:

pr_info/steps/summary.md:68 — high — Step 0 (file the `tableau_create_worksheet` bug issue) has no step file and no TESTS item. The task tracker is filled from `pr_info/steps/*`, so the implementation run never sees step 0, and nothing defines how the issue number reaches step 1. As a result, step 1 always ends in `pr_info/.blocked.txt` (step_1.md:94), unless someone steps in by hand. Fix: file the issue during planning, put its number straight into the xfail `reason` in step_1.md:88, and remove step 0 from the summary.

**Decisions**:

escalate

**Changes**:

escalate

**Escalate reason**: The fix needs the `tableau_create_worksheet` bug issue (`params.measure_filter` missing from `CreateWorksheetInput`) filed on GitHub, and a file-change task can't do that. Please file it in MarcusJellinghaus/tableau-local-mcp and share the number. The next round then puts the number into the xfail `reason` in step_1.md, drops step 0 from summary.md, and removes the `.blocked.txt` path from step 1.
