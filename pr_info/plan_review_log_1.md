# review-plan review log 1

## Round 1 — 2026-12-31

**Findings**:

pr_info/steps/step_2.md:81 — medium — The new cases in `cases_item_content.py` join `CASES`, which `test_reply_snapshot.py` also checks against `tests/reply_snapshot.json`; step 2's TESTS regenerates only the tool snapshots. Add regeneration with `UPDATE_REPLY_SNAPSHOT=1`.
pr_info/steps/step_1.md:36 — low — The new module gets no matching test file in this step: the `modify_dashboard_item`-only tests at the end of `tests/tools/test_dashboard_items.py` stay there, although they belong in `tests/tools/test_dashboard_item_modify.py` (mirrored test layout, `refactoring_principles.md`).

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 81, TESTS section), add regeneration of tests/reply_snapshot.json with UPDATE_REPLY_SNAPSHOT=1, alongside the tool snapshot regeneration, because the new cases in cases_item_content.py join CASES, which test_reply_snapshot.py also checks.
- In pr_info/steps/step_1.md (around line 36), add moving the modify_dashboard_item-only tests from the end of tests/tools/test_dashboard_items.py into a new tests/tools/test_dashboard_item_modify.py, so the test layout mirrors the new module as refactoring_principles.md requires.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-31

**Findings**:

`pr_info/steps/step_1.md:41` — high — The new tool module `tools/dashboard_item_modify.py` fails `test_every_tool_module_has_a_client_case` (`tests/test_tool_failures.py:344`), so step 1 can't end green. TESTS says only imports change in existing tests. Add a `CLIENT_CASES` row, e.g. `("dashboard_item_modify", "modify_dashboard_item", {"dashboard_name": "Nope", "item_id": "1"}, "not found")`, and list the file in WHERE and in `summary.md` under Files.
`pr_info/steps/step_3.md:43` — medium — Step 3 changes the "No changes specified" message again, but its TESTS doesn't include updating the exact-match assertion in `tests/tools/test_dashboard_failures.py` that step 2 rewrites.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 41), add a CLIENT_CASES row in tests/test_tool_failures.py for the new module, e.g. ("dashboard_item_modify", "modify_dashboard_item", {"dashboard_name": "Nope", "item_id": "1"}, "not found"), so that test_every_tool_module_has_a_client_case passes. Include it in TESTS, list tests/test_tool_failures.py in WHERE, and add it under Files in pr_info/steps/summary.md.
- In pr_info/steps/step_3.md (around line 43, TESTS section), add updating the exact-match "No changes specified" assertion in tests/tools/test_dashboard_failures.py to the message as changed by step 3, and list that file in WHERE if it is not already there.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-31

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
