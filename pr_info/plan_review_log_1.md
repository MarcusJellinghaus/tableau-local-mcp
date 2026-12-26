# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:10 — high — The branch (base `89af8cd`) does not contain #139 (`e2b5520` on origin/main), and `action_describe.py` is missing. As planned, step 1 writes `.blocked.txt` and stops at once. The plan must first rebase the branch onto origin/main, or state that this happens before step 1.
pr_info/steps/step_2.md:52 — medium — The `hidden` pseudo-code has a precedence bug. `zone.get("hidden") or zone.get("hidden-by-user") in (...)` treats `hidden='false'` as hidden and does not yield a `bool` for the frozen `Zone.hidden` field. Each attribute needs its own check against `("true", "1")`, and the step 2 TESTS item should add a `hidden='false'` → not hidden case.
pr_info/steps/step_1.md:72 — low — The `_dashboard_sheets` (`action_xml.py`) and `tableau_list_dashboards` tests go into `tests/tools/test_dashboard_zones.py`, which breaks the "tests mirror source" rule. The `_dashboard_sheets` case belongs in `tests/test_action_xml.py`.
pr_info/steps/step_5.md:43 — low — "vertical, with title" is ambiguous. If the test passes `title=...`, the title text is written to `<layout-options>` and the line reads `title "<text>"`, not `title (dashboard name)`. The step should say "show_title without `title`", and add a separate case for a title with text.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 10), add an explicit prerequisite before step 1: rebase the branch onto origin/main so it contains #139 (e2b5520) and action_describe.py. State that step 1's .blocked.txt check runs only after that rebase.
- In pr_info/steps/step_2.md (around line 52), fix the `hidden` pseudo-code so each attribute is checked on its own and the result is a bool, e.g. `hidden = zone.get("hidden") in ("true", "1") or zone.get("hidden-by-user") in ("true", "1")`. Add a `hidden='false'` → not hidden case to the step 2 TESTS list.
- In pr_info/steps/step_1.md (around line 72), move the planned `_dashboard_sheets` test case from tests/tools/test_dashboard_zones.py to tests/test_action_xml.py so tests mirror source.
- In pr_info/steps/step_5.md (around line 43), change the "vertical, with title" test case to "show_title without `title`", which expects `title (dashboard name)`. Add a separate case where `title=...` is passed, which expects `title "<text>"`.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_4.md:82 — medium — The issue decides that "a story called by its name shows its own zones", and its Tests section lists "A story". Step 4 only tests the story in the no-name overview (direct children only, `(story)` marker). No test calls `dashboard_name=<story name>` and checks for the story's zone block with ` (story)` in the header. Add that case.
pr_info/steps/step_2.md:67 — low — `_field_caption` with a ref that has no derivation, e.g. `[federated.x].[:Measure Names]`: `parts[0]` is `""`. `_find_column_in_ds(ds, "")` then matches the first column with a role and no caption, so the filter shows as ` of Sheet 1` instead of the raw `param`. Treat an empty name as "no matching column", and add a test.
pr_info/steps/step_1.md:78 — low — The `tableau_list_dashboards` test (code in `tools/dashboards.py`) goes into the new `tests/tools/test_dashboard_zones.py`, though `tests/tools/test_dashboards.py` exists. The issue only rules out `test_dashboard_layout.py` (size limit), and tests should mirror source, so put it in `tests/tools/test_dashboards.py`.

**Decisions**:

tasks

- In pr_info/steps/step_4.md (around line 82), add a test case that calls the tool with `dashboard_name=<story name>`. It checks that the output has the story's own zone block and that its header carries the ` (story)` marker.
- In pr_info/steps/step_2.md (around line 67), have `_field_caption` treat an empty name (e.g. `parts[0] == ""` for `[federated.x].[:Measure Names]`) as "no matching column" and fall back to the raw `param`, without calling `_find_column_in_ds(ds, "")`. Add a test for a ref that has no derivation.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
