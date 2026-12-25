# review-implementation review log 1

## Round 1 — 2026-12-25

**Findings**:

`tests/test_failed_calls.py:345` — low — No test checks the issue's "the copy saves byte-identically" constraint on a workbook whose root has siblings, such as the `<!-- build … -->` comment Tableau writes before `<workbook>` in every real file. `MINIMAL_TWB` and `RICH_TWB` have none, so if `deepcopy` dropped that comment, the existing tests would still pass and saved files would lose it. Add one case: copy a parsed workbook that has a top-level comment and assert the `etree.tostring` / `tree.write` bytes are unchanged.

**Decisions**:

tasks

- In tests/test_failed_calls.py, add a test that parses a workbook whose root has a sibling, e.g. a top-level `<!-- build ... -->` comment before `<workbook>`. Copy it with the same copy mechanism the modifying tools use (deepcopy of the tree), serialize both the original and the copy the way the save path does (`etree.tostring` / `tree.write`), and assert the bytes are identical, so a copy that drops root siblings fails the test.

**Changes**:

applied
applied

## Round 2 — 2026-12-25

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
