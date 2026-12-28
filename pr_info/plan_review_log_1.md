# review-plan review log 1

## Round 1 — 2026-12-28

**Findings**:

pr_info/steps/step_1.md:27 — low — The plan asks for examples in the `_inner_name` docstring (`Size [cm]` as `Size (cm)`, `a\r\nb` as `a__b`). planning_principles.md says docstrings carry no examples. The mapping table in the comment above `_INNER_NAME` already covers this, so drop the example line.
pr_info/steps/step_2.md:72 — low — The caption column and the inner names are built in `csv_workbook.py` (`_build_workbook`), but they are tested only through the tool in `tests/tools/test_workbook_create.py`. The rule that tests mirror source structure suggests one direct `_build`-level check in `tests/test_csv_workbook.py`. That file already has a `_build` helper, and `_write_package` and `test_special_names_come_back_unchanged` already sit in it.
pr_info/steps/step_2.md:107 — low — "Check the actual order against the reply" tells the implementer to copy the expected value from the actual output, which goes against writing the test first. The order can be worked out in advance: `_datasource_fields` takes columns with a role first, so `Size [cm]` comes first. State that order as the expected value and drop the instruction.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 27), remove the instruction to put examples (`Size [cm]` -> `Size (cm)`, `a\r\nb` -> `a__b`) in the `_inner_name` docstring. The mapping table in the comment above `_INNER_NAME` already covers them, so the docstring should only say what the function does and why.
- In pr_info/steps/step_2.md (around line 72), add a direct test in tests/test_csv_workbook.py that uses the existing `_build` helper. It should build a workbook from columns with brackets, line breaks and tabs, then check that the caption column holds the original names and that the inner names come out as mapped by `_INNER_NAME`.
- In pr_info/steps/step_2.md (around line 107), replace 'Check the actual order against the reply' with the expected order worked out in advance: `_datasource_fields` takes columns with a role first, so `Size [cm]` comes first. Use that as the test's expected value.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-28

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
