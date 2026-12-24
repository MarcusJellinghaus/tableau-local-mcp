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
