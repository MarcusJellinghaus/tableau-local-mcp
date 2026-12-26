# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_4.md:46 — low — The TESTS cover removal only with `encoding_type="label"`. The issue names both `label` and `text` for `tableau_remove_encoding`. Parametrize the remove test over `"label"` and `"text"`, as step 3 does for adding.
pr_info/steps/step_1.md:32 — low — The HOW warns that an lxml element with no children is falsy, so an empty `<style-rule element='mark'/>` could get a duplicate. No TESTS item covers that case. Add one: show on a pane whose `<style>` holds an empty mark rule → one rule, `[("mark-labels-show", "true")]`.
pr_info/steps/step_1.md:39 — low — When clearing a pane whose `<style>` has no mark rule, the ALGORITHM creates a rule and then deletes it again. That also deletes an empty `<style/>` the pane already had. On the clear path, return early when no mark rule exists, so the pane is left unchanged.

**Decisions**:

tasks

- In pr_info/steps/step_4.md (TESTS section, ~line 46), parametrize the tableau_remove_encoding removal test over encoding_type "label" and "text", matching how step 3 parametrizes the add test.
- In pr_info/steps/step_1.md TESTS section, add a test case: showing labels on a pane whose <style> already holds an empty <style-rule element='mark'/> results in exactly one mark rule with formats [("mark-labels-show", "true")] (guards against the lxml falsy-empty-element duplicate described in the HOW).
- In pr_info/steps/step_1.md ALGORITHM (~line 39), change the clear path to return early when the pane has no mark style-rule, so the pane (including any existing empty <style/>) is left unchanged; add a matching TESTS item asserting the pane is unchanged in that case.

**Changes**:

applied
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
