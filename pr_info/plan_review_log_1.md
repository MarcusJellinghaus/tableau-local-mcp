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

## Round 2 — 2026-12-27

**Findings**:

pr_info/steps/step_3.md:96 — medium — The "before" snapshot can't be taken as written. `state.context.workbooks[...]` is only filled when the workbook is first parsed, so before the first tool call that key doesn't exist and the lookup raises `KeyError`. Say how to get the snapshot: parse first with `_parse_workbook(str(path))`, as `tests/tools/test_dashboards.py` does, or compare the cached tree with the file's XML. Also, `_parse_workbook_for_edit` edits a deep copy and only stores it on success, so this assertion can't catch the entry being added before the refusal. Treat it as a smoke check only; the order rule stays covered by placing the code before `view = table.find("view")`.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 96), rewrite how the test takes the 'before' snapshot. `state.context.workbooks[...]` does not exist before the first tool call, so reading it raises KeyError. Parse the workbook first with `_parse_workbook(str(path))`, as `tests/tools/test_dashboards.py` does, or compare against the XML in the file on disk. Also say that this assertion is only a smoke check: `_parse_workbook_for_edit` edits a deep copy and stores it only on success, so the test cannot catch the entry being added before the refusal. The order rule is covered by placing the manifest code before `view = table.find("view")`.

**Changes**:

applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
