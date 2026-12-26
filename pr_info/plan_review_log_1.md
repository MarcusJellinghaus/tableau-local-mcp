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
