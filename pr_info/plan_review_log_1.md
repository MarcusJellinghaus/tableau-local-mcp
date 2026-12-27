# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_3.md:32 — medium — Step 3 writes the "Pixels computed for…" note whenever the plan is not even. The issue says the note appears only when pixels were written. Some uneven plans write no pixels at all, for example a text without a size added to an empty column. The condition should be "the plan fixed at least one child", and the step 3 test should cover the empty-column and text case.
pr_info/steps/step_3.md:51 — medium — The ALGORITHM line `notes = plan.notes + ([ref.note] if not plan.even else [])` has the same wrong condition. Change it together with line 32.
pr_info/steps/step_5.md:19 — medium — The move of the three add tools to `tools/dashboard_objects.py` only happens if the file passes 600 lines, and it happens inside the feature step. That mixes a pure move with logic changes in one commit. Step 7 grows the same file (`parameter_name`, the two-form check, the control branch) but has no matching rule for a split. Either make the move its own pure-move step before step 4, or give step 7 the same rule.
pr_info/steps/step_5.md:102 — medium — Step 5 is too big for one commit: the new `_place_zone` and `_ignored_note`, changes to three add tools and `tableau_set_dashboard_layout`, about 15 tests over decisions 1–4 and 15, new schema and reply cases, and both snapshots. Split it, for example: (a) `_place_zone`, `_ignored_note` and `tableau_add_dashboard_object` with the decision 1–4 tests; (b) the filter and container tools plus the schema and reply cases and snapshots.
pr_info/steps/summary.md:48 — medium — The issue says the tool-list limit holds only if #215 is merged first or descriptions are shortened. #215 is still open (code-reviewing). The plan allows only shortening each step's own new texts, otherwise the run blocks. With 70–170 characters to spare, step 8 or step 9 may block. Allow shortening existing descriptions of the tools these steps touch.
pr_info/steps/step_11.md:39 — medium — The new section "Look at in Tableau before the merge of #214" in `tests/LLM_TEST_PLAN.md` is a manual check for one merge, written into a permanent doc, and it will go stale. The issue already lists these checks, so per the planning principles they belong under "Open items for the owner" in `summary.md`, or nowhere. Drop the section from `LLM_TEST_PLAN.md`.
pr_info/steps/step_9.md:32 — low — `dashboard_build` gets a new import from `xml_helpers`. The import-direction list in `docs/architecture/architecture.md` ("`dashboard_build` → `dashboard_xml`, …") should name `xml_helpers` too, and step 9 doesn't say so.
pr_info/steps/step_2.md:43 — low — Step 2 changes how existing legend and `paramctrl` zones are sized, so a snapshotted reply could change. The TESTS item doesn't say to regenerate `tests/reply_snapshot.json` if one does.

**Decisions**:

tasks

- pr_info/steps/step_3.md:32 and :51 — change the condition for the "Pixels computed for…" note from "plan is not even" to "the plan fixed at least one child (pixels were written)". Update the ALGORITHM line to match, e.g. `notes = plan.notes + ([ref.note] if plan.fixed_any else [])`. Add a step 3 test where a text with no size is added to an empty column: an uneven plan that writes no pixels must produce no note.
- pr_info/steps/step_5.md:19 — keep the move of the three add tools to `tools/dashboard_objects.py` out of the feature commit. If the 600-line limit needs the split, make the move its own pure-move commit before the logic changes. Add the same 600-line split rule to step_7.md, which grows the same file.
- pr_info/steps/step_5.md — split step 5 into two steps and renumber the later steps and references. (a) `_place_zone`, `_ignored_note` and `tableau_add_dashboard_object`, with the tests for decisions 1–4. (b) The filter and container add tools and `tableau_set_dashboard_layout`, with the decision 15 tests, the schema and reply cases, and both snapshots.
- pr_info/steps/summary.md:48 — #215 is still open, so the tool-list limit is at risk. If the limit is exceeded, allow shortening the existing descriptions of the tools the steps touch, not only each step's own new texts, before blocking the run.
- pr_info/steps/step_11.md:39 — drop the planned section "Look at in Tableau before the merge of #214" from `tests/LLM_TEST_PLAN.md`. List those manual checks under "Open items for the owner" in summary.md.
- pr_info/steps/step_9.md:32 — add an item to update the import-direction list in `docs/architecture/architecture.md` so that `dashboard_build` also points to `xml_helpers`.
- pr_info/steps/step_2.md:43 — add to the TESTS item: regenerate `tests/reply_snapshot.json` if the new sizing of legend and `paramctrl` zones changes a snapshotted reply.

**Changes**:

applied
applied
applied: the move is now its own pure-move step (step 4) that always runs, since a single step can't decide to make an extra commit. Steps 6, 7 and 9 each get the 600-line rule.
applied: step 5 became steps 6 (a) and 7 (b), and the later steps are now 8–13. Step 6 also regenerates the tool snapshot, because its new parent_zone_id field changes it and the checks would otherwise fail.
applied
applied
applied: this is now step 11.
applied

## Round 2 — 2026-12-27

**Findings**:

pr_info/steps/step_3.md:80 — medium — The `refuse=False` row can't fail without the flag. When a container is "all fixed, full" it has no free child, and its sizes sum to exactly the container's length. `_plan` only refuses there when the sizes overflow (`rest < 0`), so this row passes with `refuse=True` too. Use a full column that also holds a free chart (e.g. one child fixed at 900 px plus a free chart), where `_plan` refuses on a fixed-size dashboard. Assert that `refuse=True` raises and `refuse=False` returns a note.
pr_info/steps/step_6.md:122 — medium — "A text without a size in a full column is added with a note" has the same gap. It only tests decision 4's exception if the full column holds a free chart, because an all-fixed full column is never refused. Say which setup to use, so the test fails when `refuse` is not wired.
pr_info/steps/step_6.md:93 — medium — The "no longer even" note fires where it is false. The plan defines "even before" as `distribute-evenly` or no visible fixed child, so an empty container, or a column with only texts and filters, counts as even. Adding a text without a size to an empty column, or a blank to a text-only column, makes the container uneven. The reply would then say "its children are fixed at their share and the last chart fills the rest", though there is no chart and nothing else was fixed. Limit the note to containers that had a free child holding a sheet before the add, and add a test for the empty-column case.

**Decisions**:

tasks

- pr_info/steps/step_3.md:80 — the `refuse=False` test row can't fail as written. Replace the "all fixed, full" container with a full column that also holds a free chart (e.g. one child fixed at 900 px plus a free chart) on a fixed-size dashboard. Assert that `_plan` with `refuse=True` raises and with `refuse=False` returns a note.
- pr_info/steps/step_6.md:122 — in the test "A text without a size in a full column is added with a note", say which setup to use: a full column that holds a free chart, so the test fails when `refuse` is not wired. An all-fixed full column is never refused.
- pr_info/steps/step_6.md:93 — limit the "no longer even" note to containers that had a free child holding a sheet before the add. Add a test where a text without a size is added to an empty column (and/or a blank to a text-only column): the container ends up uneven, but no "no longer even" note is written.

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

pr_info/steps/step_13.md:32 — high — The new PAR-06 check text contains "Setup:", but step 13 adds no `"PAR-06"` entry to `tests/llm_test_setups.py`, and that file is not in WHERE. `Case.refusal()` in `tests/llm_test_run.py` then returns "needs a setup that llm_test_setups.py doesn't have yet". That makes `test_setups_belong_to_cases_that_ask_for_one` in `tests/test_llm_test_run.py` fail, which contradicts the step's TESTS item ("No new tests … must keep passing"). Fix: add `tests/llm_test_setups.py` to WHERE with a PAR-06 setup (Threshold plus the Overview dashboard, from the existing `_threshold`/`_overview` helpers), and name `tests/test_llm_test_run.py` in TESTS.

**Decisions**:

tasks

- pr_info/steps/step_13.md — add `tests/llm_test_setups.py` to WHERE and plan a `"PAR-06"` setup entry there: the Threshold parameter plus the Overview dashboard, built from the existing `_threshold`/`_overview` helpers. Without it, `Case.refusal()` refuses PAR-06 and `test_setups_belong_to_cases_that_ask_for_one` fails. Name `tests/test_llm_test_run.py` in the TESTS item as a test that must keep passing.

**Changes**:

applied
applied

## Round 4 — 2026-12-27

**Findings**:

pr_info/steps/step_12.md:58 — high — Step 12 rewrites the docstring of `tableau_remove_parameter`, and that docstring is the tool description that `tests/description_snapshot.json` guards. WHERE and TESTS don't say to regenerate the snapshot (`UPDATE_TOOL_SNAPSHOT=1`), so `test_descriptions_match_snapshot` in `tests/test_tool_snapshot.py` fails. The longer description also eats into the tool-list budget, and the step has no `tests/test_mcp_client.py` check and doesn't point to the tool-list rule in `summary.md`. Fix: add `tests/description_snapshot.json` to WHERE, and add the snapshot regeneration plus the `test_mcp_client.py` tool-list check to TESTS, worded as in steps 9–11.

**Decisions**:

tasks

- pr_info/steps/step_12.md — step 12 rewrites the `tableau_remove_parameter` docstring, which is a tool description. Add `tests/description_snapshot.json` to WHERE. Add to TESTS, worded as in steps 9–11: regenerate the description snapshot with `UPDATE_TOOL_SNAPSHOT=1` so `test_descriptions_match_snapshot` passes, and run the `tests/test_mcp_client.py` tool-list check. Point to the tool-list rule in summary.md.

**Changes**:

applied
applied

## Round 5 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
