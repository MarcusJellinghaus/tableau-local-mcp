# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:66 — medium — The issue requires that zones in phone and tablet layouts (`<devicelayouts>`) still get their titles hidden and shown. The plan only keeps `root.iter("zone")` and adds no test for it, and no existing title test has a device layout. Add a variant with a device-layout copy of the sheet zone: it gets `show-title='false'`, and setting a title removes it again.
pr_info/steps/step_2.md:49 — low — The planned docstring for `tableau_set_worksheet_title` ends with "setting a title restores both". That can be read as restoring the filter cards too, which is exactly what the fix stops. Say instead that setting a title shows the title card and those sheet zones again.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 66), add a planned test variant where the workbook has a device-layout (`<devicelayouts>`) copy of the sheet zone: hiding the title sets `show-title='false'` on that device-layout zone too, and setting a title removes the attribute again. State that `root.iter("zone")` is kept so device-layout zones stay covered.
- In pr_info/steps/step_2.md (around line 49), reword the planned `tableau_set_worksheet_title` docstring ending "setting a title restores both" to say that setting a title shows the title card and those sheet zones again, so it cannot be read as restoring filter cards.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
