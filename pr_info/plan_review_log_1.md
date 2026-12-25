# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/step_2.md:48 — medium — Step 2's TESTS run only the probe and `tests/test_tool_snapshot.py`. Neither one calls `workbook_io` (`_resolve_twb_path`, `_parse_workbook`), so the step proves nothing about the module it changes. Removing `Optional` also changes imports. Add a run of the existing tests that parse workbooks, or the full suite, so this step is known to leave the tests green.
pr_info/steps/step_4.md:94 — low — Epic #9's clean-up rules ask the PR to list every changed client-visible text (old → new). The plan never says the PR description must state that no client-visible text changed, with the `list_tools()` probe as the proof.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (TESTS section, around line 48), add a run of the existing tests that parse workbooks through `workbook_io` (`_resolve_twb_path`, `_parse_workbook`), or the full test suite, so the step shows that changing the module and its imports (removing `Optional`) leaves the tests green.
- In pr_info/steps/step_4.md (around line 94), add a requirement that the PR description must state that no client-visible text changed, citing the `list_tools()` probe as the proof, per Epic #9's clean-up rule to list changed client-visible text (old → new).

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

pr_info/steps/step_1.md:82 — low — The probe's worksheets each reference only one datasource (`Dep` → `federated.b`, `Rows` → `federated.a`), so the branch of `_find_ws_datasource` that handles a worksheet referencing more than one datasource (`len(ws_ds_names) > 1`, the `max` by column count) is never compared before and after. The issue relies on this probe as the main proof for that helper. Add a worksheet that references both `federated.a` and `federated.b`.
pr_info/steps/step_1.md:9 — low — "exactly one commit, containing only `models_common.py`" (repeated in steps 2–4) clashes with the workflow's `pr_info/TASK_TRACKER.md` checkbox updates. An implementer following it literally may leave the tracker unticked or uncommitted. Make the wording "only this module among source files", or say the tracker update is exempt.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (probe description, around line 82), add a worksheet to the probe workbook that references both `federated.a` and `federated.b`, so the before/after comparison covers the `len(ws_ds_names) > 1` branch of `_find_ws_datasource` (the `max` by column count).
- In pr_info/steps/step_1.md (around line 9) and the matching sentences in steps 2–4, reword "exactly one commit, containing only `<module>`" to say the commit holds only that module among source files, and that the `pr_info/TASK_TRACKER.md` checkbox update is exempt and goes into the same commit.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-25

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
