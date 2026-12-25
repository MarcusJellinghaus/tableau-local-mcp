# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

`pr_info/steps/step_10.md:15` — medium — The `tableau_analyze_visuals` test (source `tools/analysis_visuals.py`) is put in `tests/tools/test_dashboard_layout.py`. The knowledge base says tests mirror the source, so it belongs in `tests/tools/test_analysis_visuals.py`, and `summary.md` "Files" should list that file.
`pr_info/steps/step_14.md:21` — medium — `tests/tools/test_dashboard_tree.py` is always created, but `tools/dashboard_tree.py` only exists if `dashboard_layout.py` goes above 600 lines (line 53). Step 2 removes about 20 duplicated lines from each of 5 tools, so the module will probably stay under the limit, and then the test file mirrors no module. Decide the layout up front: either always extract `dashboard_tree.py`, or put the tests in `tests/tools/test_dashboard_layout.py`.
`pr_info/steps/step_13.md:58` — medium — The step claims to fix the ordinal-dimension (`ok`) and calculated-measure (`usr:…:qk`) `param` bugs, but the TESTS cover only a nominal dimension (Region) and `sum:Amount:qk`. The issue requires one failing-before-fix test per bug. Add parametrised cases for an ordinal dimension and a calculated measure: each sets a worksheet filter, then checks that `param` equals its `column`.
`pr_info/steps/step_2.md:76` — low — The search is restricted to `dashboard/zones` (no `devicelayouts`) for both `modify_dashboard` and `set_dashboard_layout`, but only `modify_dashboard` gets a test. Add the same devicelayout-only-zone case for `set_dashboard_layout` (zone not found, nothing moved).
`pr_info/steps/step_2.md:69` — low — `test_dashboard_layout.py` is parametrised over `modify_dashboard` cases, which belong to `dashboards.py`. Those cases go in `tests/tools/test_dashboards.py` to keep the mirror rule.

**Decisions**:

tasks

- In pr_info/steps/step_10.md, put the `tableau_analyze_visuals` test in `tests/tools/test_analysis_visuals.py`, because its source is `tools/analysis_visuals.py`, instead of in `tests/tools/test_dashboard_layout.py`. Add `tests/tools/test_analysis_visuals.py` to the "Files" list in pr_info/steps/summary.md.
- In pr_info/steps/step_14.md, settle the test layout now: put the tree tests in `tests/tools/test_dashboard_layout.py` by default. State that if `dashboard_layout.py` goes over 600 lines and `tools/dashboard_tree.py` is extracted, those tests move into `tests/tools/test_dashboard_tree.py` together with the code. Remove the step that always creates `tests/tools/test_dashboard_tree.py`, and update summary.md "Files" to match.
- In the TESTS section of pr_info/steps/step_13.md, add parametrised cases for an ordinal dimension (`ok`) and a calculated measure (`usr:…:qk`). Each case sets a worksheet filter and asserts that `param` equals its `column`. Each must fail before the fix, next to the existing nominal-dimension (Region) and `sum:Amount:qk` cases.
- In pr_info/steps/step_2.md, add a test for `set_dashboard_layout` that targets a zone found only under `devicelayouts`. It must report the zone as not found and leave the workbook unchanged, the same as the existing `modify_dashboard` case.
- In pr_info/steps/step_2.md, move the `modify_dashboard` parametrised cases out of `tests/tools/test_dashboard_layout.py` and into `tests/tools/test_dashboards.py`, since `modify_dashboard` lives in `dashboards.py`. Update summary.md "Files" to match.

**Changes**:

applied
applied
applied
applied
applied
applied
