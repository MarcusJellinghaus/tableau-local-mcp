# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/step_1.md:72 — medium — The probe's only `tableau_analyze_visuals` setup is a bare worksheet (no colour encoding, sort, filter, dashboard or action), so the changed `"\n**Sorts:**"` line, `_analyze_dashboard`, `_analyze_actions` output and the encodings/filters branches in `analysis_visuals.py` never run. With a single mark type, the `PYTHONHASHSEED` safeguard also checks nothing. Fix: create the setup worksheet with `color="Region"` and a non-automatic `mark_type`, then add `tableau_add_sort` and `tableau_create_dashboard` setup calls before call 15.
pr_info/steps/summary.md:83 — medium — The per-step done criteria cover checks, the probe and file size, but not a full test-suite run or `tests/test_tool_snapshot.py`. Steps 1–4 can be committed without running the tests they list under TESTS; only step 5 runs the full suite and compares the test count. Fix: add "full test suite green (count unchanged) and `tests/test_tool_snapshot.py` passes on its own" to the per-step criteria.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 72), extend the probe's `tableau_analyze_visuals` setup so the changed code paths run: create the setup worksheet with `color="Region"` and a non-automatic `mark_type`, and add `tableau_add_sort` and `tableau_create_dashboard` setup calls before call 15. This exercises the `"\n**Sorts:**"` line, `_analyze_dashboard`, `_analyze_actions` and the encodings/filters branches, and gives the `PYTHONHASHSEED` check more than one mark type to compare.
- In pr_info/steps/summary.md (around line 83), add to the per-step done criteria: "full test suite green (test count unchanged) and `tests/test_tool_snapshot.py` passes on its own". This applies to every step, not only step 5.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

pr_info/steps/step_1.md:79 — low — The plan says "Sheet 1" (automatic) plus "By Region" (Bar) give the `PYTHONHASHSEED` check more than one mark type. That is wrong: `mark_type` is built from a separate set for each worksheet, so two sheets with one mark type each never test set ordering. Setting `PYTHONHASHSEED=0` is still correct; only this justification should be reworded or dropped.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 79), remove the claim that "Sheet 1" (automatic) plus "By Region" (Bar) give the `PYTHONHASHSEED` check more than one mark type. Each worksheet builds `mark_type` from its own set, so two sheets with one mark type each never test set ordering. Keep `PYTHONHASHSEED=0` and either drop its justification or reword it to say only that it pins hash-dependent ordering.

**Changes**:

applied
applied

## Round 3 — 2026-12-25

**Findings**:

Review done: I found nothing at `critical` or `high` severity for round 3. I checked the plan against issue #31, epic #9's clean-up rules, the five source modules and the test fixtures. The per-module finding counts, the `S608` handling, the `with` merge and the probe design all match the issue. Every step has a TESTS item that fits it. I edited no files.

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
