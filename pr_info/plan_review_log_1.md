# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

`summary.md:70` — medium — The plan puts the six new per-module test files flat in `tests/` (e.g. `tests/test_formatting.py` for `src/tableau_local_mcp/tools/formatting.py`). The knowledge base wants the test path to mirror the source path, so they should go under `tests/tools/`. The same paths appear in each step's WHERE/TESTS (`step_2.md:14`, `step_3.md:13`, `step_4.md:12`, `step_5.md:14`, `step_6.md:13`).
`pr_info/steps/step_1.md:22` — medium — The plan never says what the shared `_build_shelf([])` returns. Today's nested version only returns `""` because it checks the field names first. Once the helper takes refs, a direct port returns `"()"`, and the `_build_shelf(refs) or None` in ALGORITHM (`step_1.md:59`) would then write `()` for `rows=[]`. The plan should require `""` for an empty list and test `rows=[]` in `tableau_reorder_shelves`.
`pr_info/steps/step_4.md:47` — low — The issue says a valid `dashboard_name` without `dashboard_background_color` is ignored (no error, no change), and `step_4.md:30` plans that, but no TESTS item checks it.

**Decisions**:

tasks

- Move the six planned per-module test files from flat `tests/` to `tests/tools/` so they mirror the source path (e.g. `tests/tools/test_formatting.py` for `src/tableau_local_mcp/tools/formatting.py`). Update summary.md:70 and the WHERE/TESTS sections in step_2.md:14, step_3.md:13, step_4.md:12, step_5.md:14 and step_6.md:13.
- In pr_info/steps/step_1.md, state that the shared `_build_shelf([])` must return `""` for an empty list, so that `_build_shelf(refs) or None` (ALGORITHM, step_1.md:59) never writes `()`. Add a TESTS item that runs `tableau_reorder_shelves` with `rows=[]` and checks that no `()` is written.
- In pr_info/steps/step_4.md TESTS, add a test that a valid `dashboard_name` without `dashboard_background_color` is ignored: no error, and the workbook is unchanged.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
