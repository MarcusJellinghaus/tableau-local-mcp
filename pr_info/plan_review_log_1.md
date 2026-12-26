# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

`pr_info/steps/step_6.md:32` — medium — The check "the caption leads back to the same field" uses `_match` on own fields, plus a loosely defined check that "the datasource caption resolves back" for `[Other].[…]` and `[Parameters].[…]`. `_resolve_formula` already uses the full resolution path (whole chain first, datasource by unique caption, parameter rules). The simplest exact check is `_resolve_ref(root, ds, shown) == ref`, catching `ToolFailure`. That removes a second, partial copy of the resolution rules.

`pr_info/steps/step_2.md:71` — medium — The plan doesn't say which datasource `_has_physical_fields` is checked on when a reference names another datasource, e.g. `[Published].[X]` from a local datasource. It should be the datasource being searched, not always `ds`. Without that, the issue rule ("If the datasource lists no physical fields at all: write the formula and add a warning") behaves differently for references to other datasources, and no test in step 2 covers it.

`pr_info/steps/step_5.md:57` — medium — Unlike step 4, step 5 has no "run the full suite and fix existing tests" item. Existing table-calculation tests will see the new formula resolution and naming:
- `tests/schema_cases/cases_datasource.py` (exact stored formula XPath)
- `tests/tools/test_sample_fields.py`
- `tests/tools/test_sample_field_lookups.py`
- `tests/test_schemas.py`

Only `test_field_organization_failures.py` is listed under WHERE/TESTS.

`pr_info/steps/step_6.md:49` — low — "A bin formula shows its field's caption" on the sample proves nothing if the binned field's caption equals its internal name (the raw `Amount`). The bin should be on a field whose caption differs from its internal name, e.g. the calculated field "Amount incl. VAT", so the test can fail.

**Decisions**:

tasks

- In pr_info/steps/step_6.md (around line 32), replace the caption round-trip check (the `_match` on own fields plus the loosely defined datasource and parameter caption check) with one exact check: `_resolve_ref(root, ds, shown) == ref`, catching `ToolFailure` as a failed round trip. Say explicitly that this reuses the full resolution path, so the plan keeps no second, partial copy of the rules.
- In pr_info/steps/step_2.md (around line 71), state that `_has_physical_fields` is checked on the datasource being searched for the reference. For a reference to another datasource such as `[Published].[X]`, that is the named datasource, not the local `ds`. Add a test to step 2 for a cross-datasource reference whose target datasource lists no physical fields: the formula is written and a warning is added.
- In pr_info/steps/step_5.md, add an item like step 4's: run the full test suite and fix the existing tests affected by the new table-calculation formula resolution and naming. List them under WHERE/TESTS: tests/schema_cases/cases_datasource.py (exact stored formula XPath), tests/tools/test_sample_fields.py, tests/tools/test_sample_field_lookups.py and tests/test_schemas.py, next to test_field_organization_failures.py.
- In pr_info/steps/step_6.md (around line 49), change the test 'a bin formula shows its field's caption' to bin a field whose caption differs from its internal name, such as the calculated field 'Amount incl. VAT', not raw `Amount`. The test must fail if the internal name is shown instead of the caption.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

`pr_info/steps/step_2.md:72` — high — Parameter columns always hold a `<calculation>` (see `tools/parameters.py:275`), so under this definition the `Parameters` datasource has no physical fields. An unknown `[Parameters].[Nope]` would then be kept with a warning instead of raising the unknown-field error the issue requires. Exclude `Parameters` from the no-physical-fields rule, so an unknown parameter is always an error.
`pr_info/steps/step_2.md:102` — high — TESTS has no case for an unknown parameter (`[Parameters].[Nope]` → error naming it, similar parameters listed). This is the case the previous finding gets wrong, so the step can't catch it.
`pr_info/steps/step_4.md:38` — medium — DATA defines a `- **Warning:** <text>` reply line, but no step 4 TESTS item adds a field to a datasource without physical fields and checks that the formula is written and the warning shows in the reply.
`pr_info/steps/step_5.md:39` — medium — The table-calculation reply gains `**Internal:**` and `**Warning:**` lines. The step 5 TESTS check the internal name but nothing checks the warning line.
`pr_info/steps/step_2.md:22` — low — No step reads `_Field.elem` (matching, resolving, naming and `_shown_formula` use only `name` and `caption`). Drop it (YAGNI), or name the step that needs it.
`pr_info/steps/step_6.md:55` — low — Passing the listed "Large order" formula back to `tableau_add_calculated_field` under the same name is refused by the duplicate check. The test must use a new field name and compare the stored formulas.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 72), exclude the `Parameters` datasource from the no-physical-fields rule. Parameter columns always hold a `<calculation>`, so under the current definition `Parameters` would count as having no physical fields. Say explicitly that an unknown parameter reference such as `[Parameters].[Nope]` always raises the unknown-field error and is never written with a warning.
- In pr_info/steps/step_2.md TESTS (around line 102), add a case for an unknown parameter: `[Parameters].[Nope]` raises an error that names it and lists similar parameters.
- In pr_info/steps/step_4.md TESTS, add a case that adds a calculated field to a datasource with no physical fields. Check that the formula is written and that the reply contains the `- **Warning:** <text>` line.
- In pr_info/steps/step_5.md TESTS, add a case that checks the `**Warning:**` line in the table-calculation reply, for the no-physical-fields situation, next to the existing `**Internal:**` check.
- In pr_info/steps/step_6.md (around line 55), change the round-trip test so the listed 'Large order' formula is passed to `tableau_add_calculated_field` under a new field name, not the same name, which the duplicate check refuses. Then compare the stored formula of the new field with the original's.

**Changes**:

applied
applied
applied
applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

`pr_info/steps/step_2.md:76` — medium — When the target datasource has no physical fields, an unknown reference "stays as written", datasource part included. The issue says a datasource given by caption is always written with its internal name, so `[Published Caption].[X]` would be saved with the caption and the reference would be broken. The step 2 test (`[Published].[X]`, "reference kept") passes whether or not the prefix is rewritten. Fix: rewrite the datasource prefix to its internal name and keep only the field part as written, and test with a datasource caption that differs from its internal name.

**Decisions**:

dismiss

**Changes**:

dismiss
