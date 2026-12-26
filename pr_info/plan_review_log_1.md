# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_3.md:55 — high — Step 3 converts `tools/workbook.py`, but `_find_datasource` (called at `tools/workbook.py` lines 186, 320 and 475) keeps raising `ValueError` until step 4. Once step 3 removes the `except ValueError`/`except Exception` handlers, these errors escape as plain `ValueError`: unknown datasource, several datasources, no datasources. The routine's `pytest.raises(ToolFailure)` checks then fail, and the step 3 client row (`tableau_set_datasource_caption`, "Nope") passes only because FastMCP wraps any exception. Fix: convert `_find_datasource`/`xml_helpers` before `tools/workbook.py`, either by swapping steps 3 and 4 or by moving the `tools/workbook.py` conversion after step 4.
pr_info/steps/step_2.md:54 — medium — Says the transitional `Error` alternative in `test_failed_calls.py` "goes in step 13". The summary and step_14.md:17 remove it in step 14, and step 13 is annotations/analysis_visuals.
pr_info/steps/step_8.md:25 — high — The list of failures worded differently leaves out `worksheets_create.py:143` "Datasource not found. Available: …". It doesn't start with `Error`, so the scan misses it, and the issue requires an explicit test for it.
pr_info/steps/step_10.md:19 — high — Leaves out `parameters.py:379` and `:480` "Parameter '…' not found. Available: …" (remove and modify parameter). These are not-found failures without an `Error` prefix, so the scan can't find them. They need a raise and an explicit test.
pr_info/steps/step_11.md:21 — high — Leaves out `filters.py:172` "Worksheet '…' not found. Available: …" and `filters_worksheet.py:225` "Datasource not found. Available: …". Neither starts with `Error`; both need a raise and explicit tests.
pr_info/steps/step_12.md:20 — high — Leaves out `tooltips.py:221` "Worksheet '…' not found.\n\n…" and `tooltips.py:355` "Worksheet '…' not found. Available: …". Neither starts with `Error`, so the scan misses both; they need a raise and explicit tests.

**Decisions**:

tasks

- Reorder the plan so `_find_datasource`/`xml_helpers` raise `ToolFailure` before `tools/workbook.py` loses its `except ValueError`/`except Exception` handlers: swap steps 3 and 4, or move the `tools/workbook.py` conversion after the xml_helpers step. Update the summary and step cross-references to match.
- Fix pr_info/steps/step_2.md:54: the transitional `Error` alternative in `test_failed_calls.py` is removed in step 14, not step 13. Make it match the summary and step_14.md.
- In pr_info/steps/step_8.md, add `worksheets_create.py:143` "Datasource not found. Available: …" to the failures that need a raise and an explicit test, because the `Error`-prefix scan does not find it.
- In pr_info/steps/step_10.md, add `parameters.py:379` and `parameters.py:480` "Parameter '…' not found. Available: …" (remove and modify parameter) to the failures that need a raise and explicit tests.
- In pr_info/steps/step_11.md, add `filters.py:172` "Worksheet '…' not found. Available: …" and `filters_worksheet.py:225` "Datasource not found. Available: …" to the failures that need a raise and explicit tests.
- In pr_info/steps/step_12.md, add `tooltips.py:221` "Worksheet '…' not found.\n\n…" and `tooltips.py:355` "Worksheet '…' not found. Available: …" to the failures that need a raise and explicit tests.

**Changes**:

applied
applied
applied
applied
applied
applied
applied
