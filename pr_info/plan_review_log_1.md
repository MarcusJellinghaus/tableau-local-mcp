# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:58 — high — The "nothing changed" check `_check_path(str(path)) not in state.context.workbooks` can never pass. `_parse_workbook_for_edit` calls `_parse_workbook`, which caches the parsed tree in `context.workbooks` before the lookup fails (`workbook_io.py:124-126`). The test would fail after the fix as well. Instead, assert that the cached tree is unchanged, e.g. that its `etree.tostring` equals that of a fresh parse of `COPIES_TWB`, or that the copy has no `hidden` attribute or `<desc>` and the workbook has no worksheet `New`.
pr_info/steps/step_4.md:51 — medium — The issue decision "Remove compares without brackets … removing a physical column without a caption answers 'is not a calculated field' instead of 'not found'" has no test. Add `remove Quantity` → `Error: 'Quantity' is not a calculated field and cannot be removed.` Today's code answers "not found", so this test fails first, as TDD requires.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 58), replace the 'nothing changed' check `_check_path(str(path)) not in state.context.workbooks`. It can never pass, because `_parse_workbook` caches the tree in `context.workbooks` before the lookup fails. Assert instead that the cached tree is unchanged: compare its `etree.tostring` with that of a fresh parse of `COPIES_TWB`, or assert that the copy has no `hidden` attribute and no `<desc>` and that the workbook has no worksheet `New`.
- In pr_info/steps/step_4.md (around line 51), add a test for the decision that remove compares names without brackets. `remove Quantity` (a physical column with no caption) must return `Error: 'Quantity' is not a calculated field and cannot be removed.` Today's code answers 'not found', so the test fails first, as TDD requires.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

`pr_info/steps/summary.md:53` — medium — All new tests go into one cross-cutting file, `tests/tools/test_field_copies.py`. That file matches no source module, so it breaks the knowledge-base rule "test structure mirrors source structure, one test file per module". The tests cover `workbook.py`, `xml_helpers.py`, `tooltips.py`, `calc_fields.py` and `field_dependencies.py`. Fix: put `COPIES_TWB` in a shared test module (for example next to `BASE_TWB` in `tests/schema_cases/schema_case.py`, or a fixture in `tests/conftest.py`). Then add each step's tests to that module's existing test file: `tests/tools/test_workbook.py`, `tests/test_xml_helpers.py`, `tests/tools/test_tooltips.py`, `tests/tools/test_calc_fields.py` and `tests/tools/test_field_dependencies.py`.

**Decisions**:

tasks

- In pr_info/steps/summary.md (around line 53) and the step files that mention it, drop the single cross-cutting test file `tests/tools/test_field_copies.py`. Move the `COPIES_TWB` sample into a shared test module, either next to `BASE_TWB` in `tests/schema_cases/schema_case.py` or as a fixture in `tests/conftest.py`. Then put each step's tests in the existing test file of the module they cover: `tests/tools/test_workbook.py`, `tests/test_xml_helpers.py`, `tests/tools/test_tooltips.py`, `tests/tools/test_calc_fields.py` and `tests/tools/test_field_dependencies.py`.

**Changes**:

applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
