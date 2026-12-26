# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_4.md:6 — medium — The LLM prompt says "Write the setup test's expectations first", but TESTS (lines 53–58) adds no expectation. It only relies on the existing parametrised tests, which check that the prepared workbook is valid and has a "Setup:" text. No test checks that the setup leaves Sheet 1's window with `hidden='true'`, so a setup that changes nothing useful would still pass. Either add an assertion that Sheet 1's window is hidden after `_prepare("WS-11")`, or drop the "write expectations first" wording.
pr_info/steps/step_3.md:59 — low — The "no dashboard shows this sheet" note matches any `<zone name=…>`. Filter and legend zones on a dashboard also carry the worksheet's name, so a dashboard that shows only a filter card of the sheet suppresses the note. Restrict the match to the sheet's view zone (no `type-v2`).
pr_info/steps/step_2.md:64 — low — The issue asks for "with hidden=true: set, and shown in the list" for both create and duplicate. The list check here covers only create; add the same assertion for a sheet duplicated with `hidden=true`.

**Decisions**:

tasks

- In pr_info/steps/step_4.md TESTS section (lines 53–58), add a test expectation that after `_prepare("WS-11")` Sheet 1's window has `hidden='true'`, so the step's 'Write the setup test's expectations first' instruction is backed by a real assertion.
- In pr_info/steps/step_3.md (around line 59), restrict the 'no dashboard shows this sheet' check to the sheet's view zone (a `<zone name=…>` without a `type-v2` attribute), so filter and legend zones that carry the worksheet's name do not suppress the note; add a test case for a dashboard that holds only a filter card of the sheet.
- In pr_info/steps/step_2.md (around line 64), add the same 'with hidden=true: set, and shown in the list' assertion for a sheet duplicated with `hidden=true`, not only for a created sheet.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_3.md:83 — medium — The plan only tests showing a sheet that has no window (`hidden=false`). The issue says showing *or* hiding creates the window in the requested state, but nothing tests hiding such a sheet. Add a case: `BASE_TWB` without the `Sheet 2` window, `hidden=true` creates a window with `hidden='true'`. Dashboard `Dash` is visible, so the call is not refused.
pr_info/steps/step_2.md:19 — low — The new helper `_is_hidden` in `worksheet_xml.py` has no unit test in `tests/test_worksheet_xml.py`. The list tool tests cover it only indirectly. Add a parametrized test for `"true"`, `"1"`, `"false"` and a missing attribute.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 83), add a test case for hiding a sheet that has no window: start from `BASE_TWB` with the `Sheet 2` window removed, call with `hidden=true`, and assert a window for `Sheet 2` is created with `hidden='true'` (dashboard `Dash` stays visible, so the call is not refused).

**Changes**:

applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
