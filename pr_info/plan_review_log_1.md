# review-plan review log 1

## Round 1 — 2026-12-29

**Findings**:

pr_info/steps/step_2.md:61 — medium — The issue says both encoding tools also remove the sheet's own legend card for the old field, but only the remove-colour test (line 59) checks the card. Add a card check to the replace test, i.e. a colour legend card shown with `tableau_set_legend` goes when `tableau_add_encoding` replaces the field.
pr_info/steps/step_3.md:49 — low — The issue says a legend "in a phone layout or a story" behaves as filter cards do. The refusal tests cover only the phone layout; add a legend in a story, which should give "no tool can change it".
pr_info/steps/step_1.md:115 — low — The layout-tree tests have no case for a legend node whose sheet lacks that encoding. That case should give the same "Worksheet 'X' has no … encoding." error as `tableau_add_dashboard_filter`.

**Decisions**:

tasks

- In pr_info/steps/step_2.md near line 61, add a test to the replace-encoding tests: show a colour legend card with `tableau_set_legend`, then replace the colour field with `tableau_add_encoding`, and assert the sheet's legend card for the old field is gone.
- In pr_info/steps/step_3.md near line 49, add a refusal test for a legend in a story. It should behave like filter cards and give the "no tool can change it" message, alongside the existing phone-layout case.
- In pr_info/steps/step_1.md near line 115, add a layout-tree test where a legend node names a sheet that lacks that encoding. Assert it raises the same "Worksheet 'X' has no … encoding." error as `tableau_add_dashboard_filter`.

**Changes**:

applied
applied
applied
applied
