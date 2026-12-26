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

## Round 2 — 2026-12-26

**Findings**:

`pr_info/steps/step_1.md:95` — medium — All sample cases for steps 1–3 go into one new file, `tests/tools/test_sample_fields.py`. That adds up to about 9 tool cases plus create, prefix, axis and `]` cases in step 1, 8 tool groups plus 7 parametrized #95 tools in step 2, and the duplicate case in step 3. The file could pass the 600-line limit that the issue calls out for `test_actions.py` and `test_field_organization.py`, and the size check would then fail in step 2 or 3. The plan should say to split the file, for example a second file for the step 2 lookup-only and #95 cases, sharing the `sample` fixture through `conftest.py` or a helper module, when it nears 600 lines.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 95), add a rule to the plan: keep `tests/tools/test_sample_fields.py` under the 600-line limit. If it gets close while doing steps 2–3, move the step 2 lookup-only cases and the #95 parametrized tool cases into a second test file. Share the `sample` fixture between the two files through `tests/tools/conftest.py` or a shared helper module. Mention the same split in the step 2 and step 3 plan files where they add cases to that file.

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
