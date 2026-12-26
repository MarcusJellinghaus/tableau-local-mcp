# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

`pr_info/steps/step_1.md:96` — medium — The `sample(*replacements)` fixture writes its own zip copy-and-replace routine. `tests/llm_test_setups.py` already has `_rewrite`/`_edit` for this, and `_edit` raises when a replacement string isn't found. Copy the sample with `shutil.copyfile` and call `_edit`, or move that helper somewhere shared. Without that guard, a replacement that silently matches nothing (the `version='18.1'` swap, or `name='Amount'` → `name='Size [cm]'`) leaves the copy unchanged without any error.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 96), change the `sample(*replacements)` fixture plan so it doesn't use its own zip copy-and-replace routine. Copy the sample with `shutil.copyfile`, then apply the replacements with the existing `_edit` helper from `tests/llm_test_setups.py`. If importing it from there is awkward, move `_rewrite`/`_edit` into a shared test helper module. Either way, a replacement string that matches nothing (e.g. `version='18.1'` or `name='Amount'` → `name='Size [cm]'`) must raise an error instead of leaving the copy unchanged.

**Changes**:

applied
applied
