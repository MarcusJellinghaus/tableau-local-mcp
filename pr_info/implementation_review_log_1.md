# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

`tests/tools/test_describe_workbook_visuals.py:281` — low — The describe test takes `place` as a parameter it never uses and throws it away with `del place`. The same `_AMOUNT_USES` list is also copied in `tests/tools/test_field_dependencies.py:150`. Drop the `place` column from the describe copy, or share one list between the two files.

**Decisions**:

tasks

- In tests/tools/test_describe_workbook_visuals.py (around line 281), remove the unused `place` parameter and the `del place` statement. Either share one `_AMOUNT_USES` list between this file and tests/tools/test_field_dependencies.py:150, or give the describe test its own list without the `place` column. Keep every case the describe test covers now.

**Changes**:

applied
applied
