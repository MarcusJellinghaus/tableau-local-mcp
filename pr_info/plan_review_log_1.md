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
