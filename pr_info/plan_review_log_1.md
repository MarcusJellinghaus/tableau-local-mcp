# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:83 — medium — The TESTS item has no unit tests for the new `field_columns.py` (no `tests/test_field_columns.py`, although tests should mirror the source layout), and none for `_unbracket` or `_dimension_type`. Three `_editable_column` outcomes are only tested through the tools: unknown field → `None`; field that already has its own column → that column, unchanged; raw field → one new `<column>` before `<column-instance>`. `_unbracket` lacks a direct test of `[[x]]]` → `[x]`, which the step-2 field list depends on. `_dimension_type` lacks one for `integer`/`real` → `ordinal`.
pr_info/steps/step_1.md:1 — medium — Step 1 is very large: 2 helpers, a new module, 7 tools in 3 modules, `.importlinter`, `architecture.md` and about 8 tests in 4 files. One part could be its own earlier step: `_dimension_type` plus the type rule in `tableau_convert_field_role` (schema case `convert_field_role-to_dimension`: `nominal` → `ordinal` for `Amount`). That part works on fields that already have their own column and doesn't need column creation.

**Decisions**:

tasks

- In pr_info/steps/step_1.md TESTS section (around line 83), add a new tests/test_field_columns.py that mirrors the new field_columns.py module, with direct unit tests for: `_editable_column` returning None for an unknown field; `_editable_column` returning the existing column unchanged for a field that already has its own column; `_editable_column` creating exactly one new `<column>` placed before `<column-instance>` for a raw connection-only field; `_unbracket` turning `[[x]]]` into `[x]`; and `_dimension_type` mapping `integer`/`real` to `ordinal`.
- Split pr_info/steps/step_1.md: move `_dimension_type` and the type rule in `tableau_convert_field_role` (schema case `convert_field_role-to_dimension`: `nominal` -> `ordinal` for `Amount`) into a new, earlier step with its own tests. That step works on fields that already have their own column. Renumber the later step files and update any cross-references in pr_info/steps/ and the summary so the column-creation work follows it.

**Changes**:

applied
applied — all five unit tests were added, but in two files: the three _editable_column tests are in tests/test_field_columns.py (step 2). The _unbracket test (step 2) and the _dimension_type test (step 1) are in tests/test_xml_helpers.py, because those helpers live in xml_helpers.py.
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:117 — low — The plan never mentions the issue's #88 constraint ("whichever comes second adapts"). This test and `_run_ok` decide failure by checking whether the reply starts with `Error`. If #88 merges first, the tools raise `ToolFailure` instead, so this assertion and the tool changes have to be adapted. Add one line naming that adaptation.

**Decisions**:

dismiss

**Changes**:

dismiss
