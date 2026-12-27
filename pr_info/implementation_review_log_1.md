# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

`tests/tools/test_describe_workbook_visuals.py:281` — low — The describe test takes `place` as a parameter it never uses and throws it away with `del place`. The same `_AMOUNT_USES` list is also copied in `tests/tools/test_field_dependencies.py:150`. Drop the `place` column from the describe copy, or share one list between the two files.

**Decisions**:

tasks

- In tests/tools/test_describe_workbook_visuals.py (around line 281), remove the unused `place` parameter and the `del place` statement. Either share one `_AMOUNT_USES` list between this file and tests/tools/test_field_dependencies.py:150, or give the describe test its own list without the `place` column. Keep every case the describe test covers now.

**Changes**:

applied
applied

## Round 2 — 2026-12-27

**Findings**:

Diff reviewed; one gap: the "sum or `usr:` first" rule is never exercised by a test.

src/tableau_local_mcp/field_uses.py:227 — medium — The rule that picks the `Sum`, else `User` (`usr:`), instance when every instance of a measure is used (decision 1) has no test. Every repair test has a single used instance, or an unused sum next to it. Dropping `rank` and taking plain file order would still pass the whole suite. Add a unit case to `tests/test_field_uses_measure_values.py` where both are used and `Avg` comes before `Sum` in file order (e.g. `AVG(Amount)` on rows, sort by `SUM(Amount)`); expect `[sum:Amount:qk]`. Add a matching case for `usr:` against another derivation.

**Decisions**:

tasks

- In tests/test_field_uses_measure_values.py, add a unit case for the preference rule at src/tableau_local_mcp/field_uses.py:227. Use one measure where every instance is used and the `Avg` instance comes before the `Sum` instance in file order, e.g. `AVG(Amount)` on rows and the sheet sorted by `SUM(Amount)`. Assert that the repair picks `[sum:Amount:qk]`. Add a second case where a `usr:` instance and another non-sum derivation (e.g. `avg`) are both used, the other derivation comes first in file order, and there is no `sum` instance. Assert that the `usr:` instance is picked. Both cases must fail if the ranking is replaced by plain file order.

**Changes**:

applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
