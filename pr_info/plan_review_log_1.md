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

## Round 2 — 2026-12-27

**Findings**:

pr_info/steps/step_2.md:96 — medium — The hint test for the date filter doesn't give the column of the injected `period-type-v2` filter. The tool only replaces a filter with the same field and derivation (`[DS].[none:Order Date:…]`). Any other derivation leaves the old filter in place, so the `date-filter` finding stays and `_repaired` fails. Name the column `[federated.07fu…].[none:Order Date:qk]` in the test helper.
pr_info/steps/step_3.md:115 — medium — The "undeclared 18.1 sample" helper (id entries and all `<simple-id>` removed) is defined only in `tests/checks/test_check_manifest.py`, but `tests/tools/test_manifest_forms.py` (line 126) needs it too. Put it in the shared `tests/check_samples.py` next to `write_sample`/`sample_xml`, so it isn't duplicated and no test module imports another.
pr_info/steps/step_3.md:62 — low — `_new_uuid` moves to `xml_order.py`, but its test `test_new_uuid_form` stays in `tests/test_worksheet_xml.py`. Move the test to `tests/test_xml_order.py` so tests mirror the source.

**Decisions**:

tasks

- In pr_info/steps/step_2.md around line 96, make the hint test helper name the column of the injected `period-type-v2` date filter. Use `[federated.07fu…].[none:Order Date:qk]`, the same field and derivation as the existing filter, so the tool replaces that filter and `_repaired` passes. Any other derivation leaves the old filter in place and the `date-filter` finding stays.
- In pr_info/steps/step_3.md around line 115, plan the 'undeclared 18.1 sample' helper (id entries and all `<simple-id>` removed) in the shared `tests/check_samples.py`, next to `write_sample`/`sample_xml`, not in `tests/checks/test_check_manifest.py`. Have both `tests/checks/test_check_manifest.py` and `tests/tools/test_manifest_forms.py` import it from there, so the helper isn't duplicated and no test module imports another.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
