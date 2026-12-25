# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/summary.md:80 — medium — The plan groups tests from several modules into a few shared files: `test_field_tools.py` covers 5 modules, `test_filter_tools.py` covers 3 and `test_sort_tools.py` covers sorts, analysis_visuals and field_dependencies. This breaks the knowledge-base rule "one test file per module, at the matching path" (planning_principles.md, python.md). Use one test file per tool module instead, e.g. `tests/tools/test_field_properties.py`, and update the WHERE/TESTS sections of steps 2–12 to match.
pr_info/steps/summary.md:85 — medium — The `_write`/`_run` helpers are copied into every new test file and into `tests/test_schemas.py` (step_3.md:85). With one test file per module that becomes about 12 copies. Define them once as helpers or fixtures in `tests/conftest.py` (DRY).

**Decisions**:

tasks

- In pr_info/steps/summary.md (around line 80) and the WHERE/TESTS sections of steps 2–12, replace the shared test files (test_field_tools.py, test_filter_tools.py, test_sort_tools.py) with one test file per tool module at the matching path, e.g. tests/tools/test_field_properties.py, tests/tools/test_sorts.py, tests/tools/test_analysis_visuals.py, tests/tools/test_field_dependencies.py, so each module's tests live in its own file.
- In pr_info/steps/summary.md (around line 85) and step_3.md (around line 85), replace the copied `_write`/`_run` helpers with a single definition in tests/conftest.py (as fixtures or shared helpers). Update every step that adds a test file, and tests/test_schemas.py, to use them instead of redefining them.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

pr_info/steps/step_3.md:87 — medium — The schema test only covers `addressing="Region"`, which writes a single `ordering-field`. The multi-field form (`<table-calc>` with `<order field=…/>` children, from summary.md and step_3.md:49) is described as schema-valid but no test checks it. Add `addressing="Region,Amount"` to the `schema_errors` check.
pr_info/steps/summary.md:29 — low — The summary says the field name is "resolved once per call", but step_1.md:66 resolves it inside `_ref_matches_field`, so it runs again for every candidate filter or sort. Either change the summary to match, or resolve once in the tool and pass the internal name to the matcher.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 87), add a schema_errors check for the multi-field form `addressing="Region,Amount"`, which writes `<table-calc>` with `<order field=…/>` children, next to the existing single-field `addressing="Region"` case.
- In pr_info/steps/summary.md (around line 29), change the statement that the field name is "resolved once per call" to match step_1.md:66, where `_ref_matches_field` resolves the name for each candidate filter or sort.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-25

**Findings**:

pr_info/steps/step_1.md:91 — medium — The named call `_find_datasource(tree, "Alpha")` already passes today if `Alpha` is the internal `name`: the exact-name match finds the top-level datasource first. It fails today only when `Alpha` is the datasource's `caption`, because the worksheet reference repeats the caption and the caption match then finds two. Issue #48 asks for this case ("also when the caption is passed"). State that `Alpha` is the caption, so the named call is also a test that fails before the fix.

**Decisions**:

dismiss

**Changes**:

dismiss
