# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_3.md:81 — medium — Nothing tests decision 3, or the case where the entry is already there: a workbook with `<ManifestByVersion />` or `<SortTagCleanup />` plus an old `<sort>` on another sheet must not be refused. An implementation that calls `_refuse_old_sorts` outside the `_manifest_has` branch would still pass every planned test. Add a case to `test_old_sort_elsewhere_is_refused`, or a sibling test, that expects success.
pr_info/steps/step_2.md:92 — low — The assertion "the tags are in sorted order (the sample's manifest is alphabetical)" depends on the unchecked claim that the 18.1 sample's manifest is already alphabetical. Check the claim while writing the test. If it is false, assert only that `SortTagCleanup` sits between its alphabetical neighbours, which is what decision 5 asks for.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 81), add a test case to `test_old_sort_elsewhere_is_refused`, or a sibling test, covering decision 3. Use a workbook whose manifest already holds `<ManifestByVersion />` or `<SortTagCleanup />` and that has an old-format `<sort>` on another sheet. Expect tableau_add_sort to succeed, not refuse. This catches an implementation that calls `_refuse_old_sorts` outside the `_manifest_has` branch.

**Changes**:

applied
applied
