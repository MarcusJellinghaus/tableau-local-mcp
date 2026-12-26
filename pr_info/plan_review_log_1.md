# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:55 — medium — The ALGORITHM loops over `root.iter("zone")` and removes zones inside that loop, and the comment says "as today". Today's code loops over `findall(".//zone")`, which is a list. Removing elements while lxml's `iter()` is running can skip zones. Collect the matching zones into a list first, then read their dashboards and remove them.
pr_info/steps/step_2.md:108 — medium — The adaptation list leaves out the `_remove_ws` helper in `tests/tools/test_action_refs.py`. It asserts `reply.startswith("✅")`, so every caller fails with the new reply. The suggested search for `✅ Removed worksheet` won't find it. Name the helper and change it to `startswith("Removed worksheet")`.
pr_info/steps/step_1.md:128 — medium — Step 1 changes `_rename_sheet_refs` to count changed actions instead of changed references, but no test separates the two. The only action case is a filter action Sheet 1 → Sheet 2, which may hold just one reference to "Sheet 1". Add a case where one action names the renamed sheet in two places, e.g. a hand-inserted action with source worksheet and target param both "Sheet 4". It must expect "1 action".
pr_info/steps/step_1.md:112 — medium — The issue asks for one test case per row of its table, and one row is `tableau_duplicate_worksheet` (the copy gets no preview). No step tests it. Add a case: duplicate a sheet that has a preview → the copy gets none and the original's preview stays.
pr_info/steps/step_1.md:100 — medium — The new core module `sheet_refs.py` gets no test file of its own (`tests/test_sheet_refs.py`). The knowledge base asks for test files that mirror the source structure. `_count`, `_reply` and the rule that `<thumbnails>` goes only when this call emptied it are tested only through the tool replies. Add small unit tests for the module's contract in that file.
pr_info/steps/step_3.md:98 — low — `test_dashboard_tools_strip_outer_spaces` runs the same assertions for the create and rename tools. Only rename's reply changes, so switching the assertions to `"'New'"` as written breaks the create case. Say that the expected text must depend on the tool.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 55), change the ALGORITHM so it first collects the matching zones into a list (e.g. `list(root.iter("zone"))` or `findall(".//zone")`), then reads their dashboards and removes them. Never remove elements while lxml's `iter()` is running. Fix or drop the "as today" comment to match.
- In pr_info/steps/step_2.md (around line 108), add the `_remove_ws` helper in `tests/tools/test_action_refs.py` to the adaptation list. Tell the implementer to change its assertion from `reply.startswith("✅")` to `reply.startswith("Removed worksheet")`, and note that a search for `✅ Removed worksheet` won't find it.
- In pr_info/steps/step_1.md (around line 128), add a test case where one action names the renamed sheet in two places, e.g. a hand-inserted action whose source worksheet and target param are both "Sheet 4". Renaming that sheet must give a reply that reports "1 action". This shows the count is of actions, not references.
- In pr_info/steps/step_1.md (around line 112), add a test case for `tableau_duplicate_worksheet`: duplicate a sheet that has a preview, then assert the copy gets no thumbnail and the original's thumbnail stays.
- In pr_info/steps/step_1.md (around line 100), add a new test file `tests/test_sheet_refs.py` that mirrors the new `sheet_refs.py` module. Give it small unit tests for `_count`, for `_reply`, and for the rule that `<thumbnails>` is removed only when this call emptied it.
- In pr_info/steps/step_3.md (around line 98), say that in `test_dashboard_tools_strip_outer_spaces` the expected reply text depends on the tool. Only the rename tool's assertion changes to `"'New'"`; the create tool keeps its current expected text.

**Changes**:

applied
applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:92 — low — The three-item branch of `_and_join` ("a, b and c") is never tested: each reply case has at most two preview labels. Add one case where the removed sheet is on both "Dash" and the hand-built story "Story", and expect `preview images of 'Sheet 4', dashboard 'Dash' and story 'Story'`, or drop that branch from the WHAT section.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 92), add a test case that removes a sheet shown on both dashboard "Dash" and the hand-built story "Story". It must expect `preview images of 'Sheet 4', dashboard 'Dash' and story 'Story'`, which tests the three-item "a, b and c" branch of `_and_join`.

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
