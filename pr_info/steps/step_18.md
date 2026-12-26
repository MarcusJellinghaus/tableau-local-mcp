# Step 18: `tableau_query_hyper`: plain rows, decimals unrounded

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_18.md`). Implement
> step 18 only:
> 1. Write the tests.
> 2. Rewrite the reply of `tableau_query_hyper`:
>    - a header line and pipe-separated rows, without the SQL;
>    - decimals no longer rounded to two places;
>    - cells cut at 50 characters are marked, and the reply says so.
> 3. Update the old Markdown tests, the docstring and `README.md`, and add a row to
>    `tests/tools/test_reply_sizes.py` (50 rows × 3 columns).
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/hyper.py` (`tableau_query_hyper`, `_format_cell`)
- Modified: `tests/tools/test_hyper_compact.py`
- Modified: tests asserting `# Query Results`, `**Rows returned:**`, `**Query:**` or two
  decimal places (`tests/tools/test_hyper.py` and others); `tests/tools/test_reply_sizes.py`;
  `README.md`

## WHAT

```python
_CELL_CHARS = 50

def _format_cell(value: object) -> tuple[str, bool]: ...   # (text, was_cut)
```

## HOW

- Floats are shown with `str(value)`, the shortest exact form; `Decimal` already prints
  unrounded.
- Text goes through `_cut(text, _CELL_CHARS)` from step 17.
- The `limit` parameter and its note stay; #89 rewords the note later.
- `_check_sql`, the failures and their hints stay unchanged.

## ALGORITHM

```
rows empty -> "Query returned 0 rows."
cells = [[_format_cell(v) for v in row] for row in rows]
lines = [" | ".join(col_names), *(" | ".join(text for text, _ in row) for row in cells)]
lines.append(f"{len(rows)} rows" + (f", limited to {limit}; increase limit for more" if len(rows) == limit else ""))
any cut -> lines.append(f"cells longer than {_CELL_CHARS} characters are cut, marked with …")
```

## DATA

```
Credit Limit | ratio | label
1 | 0.3333333333333333 | abc
…
50 rows
```

## TESTS

In `tests/tools/test_hyper_compact.py`:
- the header and rows are pipe-separated, and the SQL is not repeated;
- `SELECT CAST(1 AS DOUBLE PRECISION) / 3` shows more than two decimal places (a float:
  `1.0/3` is NUMERIC, a `Decimal`, which already prints unrounded today);
- a text cell longer than 50 characters ends with `…` and the reply says so;
- the row-limit note when the limit is reached.

Add the `tableau_query_hyper` row to `tests/tools/test_reply_sizes.py`:
- query: `SELECT "Credit Limit", CAST("Credit Limit" AS DOUBLE PRECISION) / 3, 'abc' FROM "public"."t"`, run on
  `credit_limit_hyper`, which gives 50 rows × 3 columns;
- enable it with `hyper.enable_query_tool()`, as the existing query tests do.

Slow or integration tests: none (local Hyper API process, as in the existing tests).
