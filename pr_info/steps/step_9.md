# Step 9 — LLM test plan

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_9.md`)
for issue #191. Only `tests/LLM_TEST_PLAN.md` changes.

## WHERE

- `tests/LLM_TEST_PLAN.md`

## WHAT

- **WS-04**: the expectation requires the angle: "Pie: colour Product, angle Amount
  (`<wedge-size>`)" instead of "angle or size Amount".
- **LOOK-02**: "The palette with these colours in this order is assigned to the colour
  field in the datasource's style (`<encoding attr='color' field='[none:Product:nk]'>`)".
- **LOOK-07**: the task names a position, e.g. "Put a note "Stock-taking in June" next to
  Doohickey on Sheet 1 …"; the expectation names the corners tied to that Product value.
- **LOOK-05 / LOOK-08 / LOOK-09** expectations name the measured forms: grid lines in
  `gridline` (`stroke-size='0'`, `line-visibility='off'`), backgrounds in
  `style-rule element='table'`.

## HOW

Edit the table rows in place; keep the column layout and the case ids. The coverage table
at the end stays as it is unless a tool name changes (none does).

## ALGORITHM

None.

## DATA

None.

## TESTS

- None new. Tests that parse `tests/LLM_TEST_PLAN.md` (if any, e.g. a check of case ids)
  must keep passing.
- Slow/integration tests exercising this step: none.
