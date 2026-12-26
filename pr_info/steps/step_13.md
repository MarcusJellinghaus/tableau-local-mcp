# Step 13: Annotations and analysis visuals

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_13.md`):
convert `tools/annotations.py` and `tools/analysis_visuals.py` following the routine in
the summary, check reference-line formulas with `_check_formula`, and delete the now
empty `_NOT_CONVERTED` set. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/tools/annotations.py`, `analysis_visuals.py`
- `tests/tools/test_annotations.py`, `test_analysis_visuals.py`,
  `tests/test_tool_failures.py`

## WHAT

- Routine in both modules. The two `except ValueError as e: return f"Error: {e}"` in
  `annotations.py` (~130, ~331) go.
- `tableau_add_reference_line`: call `_check_formula(params.formula)` before building
  the element when a formula is given.
- Failures worded differently → raise: "No reference lines found to remove.",
  "No matching annotations found." (remove tools that find nothing).
- Normal reply stays: "No grand totals to remove on '…'." (already the requested state).
- `tests/test_tool_failures.py`: with both modules removed, `_NOT_CONVERTED` is empty —
  delete it and the code that skips its modules; the coverage test then requires a row
  for every tool module.

## HOW

`from tableau_local_mcp.xml_helpers import _check_formula` in `annotations.py`.

## ALGORITHM

None beyond the routine.

## DATA

Unchanged replies on success.

## TESTS

- Routine for both tool test files.
- Explicit tests: a reference-line formula with `\b` → `ToolFailure` naming `\u0008`;
  "No reference lines found to remove." and "No matching annotations found." raise;
  "No grand totals to remove" is a normal reply.
- `tests/test_tool_failures.py`: one row each for `annotations` and
  `analysis_visuals`; the scan now covers every module of the package.

Slow or integration tests: none.
