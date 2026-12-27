# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_3.md:114 — low — The plan says to adjust `test_two_builds_have_different_ids` "only where the describe output or the count of ids changes". But `_build_workbook` gets two new required arguments (`counts`, `created`), so every direct call in `tests/test_csv_workbook.py` must change regardless (lines 328–329 and the replaced extract test). State that these calls move to the new signature.
pr_info/steps/step_3.md:126 — low — `tableau_describe_hyper_table` shows only the first 3 rows (`LIMIT 3`). The round-trip CSV must put the empty cells and the spaces-only cells in its first 3 data rows, or the NULL and kept-spaces assertions can't be seen in the reply. Say so in the test description.
pr_info/steps/step_2.md:77 — low — "holds no folder besides those it held before (`logs` included)" is ambiguous. `_get_hyper_process` creates `logs` when it is missing, so the test should take its "before" snapshot after `logs` exists, or always allow `logs`. Otherwise the result depends on test order within an xdist worker.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 114), state that every direct call to `_build_workbook` in tests/test_csv_workbook.py moves to the new signature with the `counts` and `created` arguments. This covers the calls in `test_two_builds_have_different_ids` (lines 328–329) and the replaced extract test. Keep the existing note about adjusting the describe output and the id count.
- In pr_info/steps/step_3.md (around line 126), say that the round-trip CSV must put its empty cells and its spaces-only cells within the first 3 data rows. `tableau_describe_hyper_table` shows only `LIMIT 3` rows, and the NULL and kept-spaces assertions must be visible in its reply.
- In pr_info/steps/step_2.md (around line 77), make the folder check deterministic. Have the test take its 'before' snapshot after `logs` exists (for example, after one call to `_get_hyper_process`), or always allow `logs` in the after-set. The result must not depend on test order within an xdist worker.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
