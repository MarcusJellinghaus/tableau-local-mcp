# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/step_1.md:81 — medium — The `tableau_add_relative_date_filter` cases (lastn, current, todate, `Two`, `NoTable`, `NoView`) have no case for a worksheet in a workbook with no datasources (fixture C). Step 5 deletes the `if ds is None` branch, so the path where `_find_ws_datasource` raises `ValueError` is the one behaviour risk in that tool, and the probe never runs it. The issue asks for "one, two and no datasources". Add a relative-date-filter case on a fixture C worksheet. Also say explicitly that fixture C contains a worksheet, which the "datasource count 0" case on line 79 already needs.
pr_info/steps/step_1.md:84 — low — `tableau_add_sort` also calls `_find_ws_datasource`, but has no no-datasources case. Add one on fixture C, as for the relative date filter.
pr_info/steps/step_8.md:30 — medium — If a diff value does not match the client-visible table, the step says to correct `summary.md` "so the PR lists the real texts". The issue fixes these 13 texts exactly, so a mismatch means the source is wrong. Fix the module docstring and rerun the probe; don't change the summary to match.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 79-81), state explicitly that fixture C (workbook with no datasources) contains a worksheet, and add a `tableau_add_relative_date_filter` probe case that targets a fixture C worksheet so the `_find_ws_datasource` ValueError path (left after step 5 removes the `if ds is None` branch) is exercised.
- In pr_info/steps/step_1.md (around line 84), add a `tableau_add_sort` probe case on a fixture C worksheet (no datasources), mirroring the relative-date-filter no-datasources case.
- In pr_info/steps/step_8.md (around line 30), change the mismatch instruction: if a diff value does not match the client-visible table fixed by the issue, fix the module docstring in the source and rerun the probe; do not edit summary.md to match the source.

**Changes**:

applied
applied
applied
applied
