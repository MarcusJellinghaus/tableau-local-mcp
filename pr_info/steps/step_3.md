# Step 3: unknown `layout` in `tableau_create_dashboard`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_3.md`). Implement step 3 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bug fixed

An unknown `layout`, also "Vertical" with a capital, reports success and lists the worksheets but places none.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py` (`tableau_create_dashboard`)
- `tests/tools/test_dashboards.py`

## WHAT / HOW

- `layout = params.layout.lower()` at the start; use `layout` everywhere instead of `params.layout`
  (also in the reply).
- Before any change: if `layout not in ("vertical", "horizontal", "custom")` →
  `"Error: layout must be 'vertical', 'horizontal' or 'custom'."`.
- The `layout` field description stays (it already names the three values).

## ALGORITHM

None beyond the check above.

## DATA

Reply unchanged except that `**Layout:**` shows the lower-case value.

## TESTS

- `tests/tools/test_dashboards.py`:
  - `layout="Vertical"` → a zone with `name="Sheet 1"` exists, `schema_errors == []`;
  - `layout="diagonal"` → reply starts with `Error`, no dashboard in the cached workbook.
- Slow / integration tests: none.
