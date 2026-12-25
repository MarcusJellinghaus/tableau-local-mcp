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
