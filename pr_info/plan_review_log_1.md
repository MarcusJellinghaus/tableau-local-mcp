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
