# Step 2 — Formula reader `_is_aggregate`

## LLM prompt

Read `pr_info/steps/summary.md` (design point 3) and this file. Implement step 2 only, test
first: write `tests/test_formula_aggregate.py`, then `_is_aggregate` in `formula_text.py`.
Nothing calls it yet. Commit once all checks pass.

## WHERE

`src/tableau_local_mcp/formula_text.py` (imports nothing from the package; stays so).

## WHAT

```python
def _is_aggregate(formula: str, aggregated_ref: Callable[[str], bool]) -> bool:
    """Tell whether a formula is aggregated: Tableau writes it with usr:, not sum:."""
```

Module constants:
- `_AGGREGATES`: `SUM AVG MIN MAX COUNT COUNTD MEDIAN ATTR STDEV STDEVP VAR VARP PERCENTILE
  CORR COVAR COVARP COLLECT`
- `_TABLE_CALCS`: `INDEX FIRST LAST SIZE LOOKUP PREVIOUS_VALUE TOTAL MODEL_PERCENTILE
  MODEL_QUANTILE`, plus every name starting `RUNNING_`, `WINDOW_`, `RANK`, `SCRIPT_`
- `_CALL_RE = re.compile(r"\b([A-Za-z_]+)\s*\(")`

## ALGORITHM

```
pieces = _split_formula(formula); a ToolFailure (broken stored formula) → return False
flat, refs, depth = "", [], 0
for kind, text in pieces: keep refs seen at depth 0; flat += code as is, a string or ref as "0", a comment as " "; code changes depth by its "{" and "}"
remove every {...} span from flat (LOD expressions are row-level), nested ones included
for each call NAME( in flat: aggregate or table calc → True, except MIN/MAX with more than one top-level argument
return any(aggregated_ref(r) for r in refs)
```

The argument count of `MIN`/`MAX` comes from scanning `flat` from the `(` to its matching
`)` and counting commas at depth 1. Function names are compared in upper case.

## DATA

`bool`. `aggregated_ref` gets a reference chain as written (`[Profit Ratio]`,
`[ds].[x]`) and returns whether that field is aggregated.

## TESTS

`tests/test_formula_aggregate.py` (new), one case each:
- `SUM([Amount])`, `sum ( [Amount] )`, `COUNTD([Id])`, `ATTR([Region])` → True
- `[Amount] * 2`, `MAX([a], [b])`, `MIN(1, [a])` → False; `MAX([a])` → True
- `{FIXED [Region] : SUM([Amount])}` → False; `{FIXED : SUM([a])} / SUM([b])` → True
- `WINDOW_SUM(SUM([a]))`, `RUNNING_AVG(SUM([a]))`, `INDEX()`, `RANK_DENSE(SUM([a]))` → True
- `"SUM(" + [Name]` (string) and `// SUM([a])` (comment) → False
- a reference the callback calls aggregated → True; the callback is not asked about a
  reference inside `{...}`
- an unclosed bracket → False, no exception

Slow or integration tests: none.
