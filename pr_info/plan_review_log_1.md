# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_3.md:131 — medium — The "Change" item is too vague. Many tool tests call `schema_errors` (the raw 26.3 schema), which requires `<simple-id>` on worksheets and dashboards. Any such test that creates a worksheet or dashboard in a workbook without a manifest (`MINIMAL_TWB`, `RICH_TWB`, `_twb` helpers) will fail once ids are only written when declared. The step should name these tests, or the way to find them, and say how to change each one: switch to `check_root`/`check_file` (as the summary does for the new tests) or give the workbook a manifest.
pr_info/steps/step_3.md:32 — low — `xml_order.py` gains `_new_uuid`, `_add_simple_id`, the id entry constants and (in step 4) `_declare_marks`. Its module docstring still says it holds only child element order and inserting children, and no step plans to update it.

**Decisions**:

tasks

- In pr_info/steps/step_3.md around line 131, make the 'Change' item specific. Say how to find the affected tests: tool tests that call `schema_errors` (the raw 26.3 schema, which requires `<simple-id>` on worksheets and dashboards) and that create a worksheet or dashboard in a workbook with no manifest (`MINIMAL_TWB`, `RICH_TWB`, the `_twb` helpers). Name the tests found that way, and state the fix for each one: either switch it to `check_root`/`check_file`, as the summary does for the new tests, or give its workbook a manifest so the ids are still written.
- In pr_info/steps/step_3.md (near line 32), add a planned change that updates the `xml_order.py` module docstring. It should cover what the module now holds: uuid/simple-id generation (`_new_uuid`, `_add_simple_id`, the id entry constants) and, from step 4, `_declare_marks`, alongside child element order and inserting children.

**Changes**:

applied
applied
applied
