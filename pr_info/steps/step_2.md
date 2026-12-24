# Step 2: enforce the row limit on the result, not on the SQL

Read `pr_info/steps/summary.md` first. Step 1 is done: `tableau_query_hyper` runs on a temp copy.

## LLM prompt

> Implement step 2 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_2.md`: write the
> test first and confirm it fails. Then remove the code that appends ` LIMIT n`, read at most `limit`
> rows from `conn.execute_query` with `itertools.islice`, and update the docstring's Safety paragraph.
> Change nothing else in `server.py`. Never read `server.py` whole; use line ranges around
> `tableau_query_hyper`.

## WHERE

- `tests/test_server.py`: one new test, one assertion added to the step 1 `.hyper` test
- `server.py`: the import block (around line 52) and `tableau_query_hyper` (around line 2316)

## WHAT

### Tests first

```python
def test_query_hyper_limit_applies_when_sql_mentions_limit(credit_limit_hyper: Path) -> None:
    result = _query(credit_limit_hyper, 'SELECT "Credit Limit" FROM "public"."t"', limit=5)
    assert "**Rows returned:** 5" in result
```

This fails on the current code: it returns 50 rows.

In `test_query_hyper_does_not_change_the_hyper_file`, pin the message for a write statement:

```python
    assert _query(credit_limit_hyper, DELETE_SQL) == "Query returned 0 rows."
```

(This replaces the bare `_query(credit_limit_hyper, DELETE_SQL)` call.)

### Implementation (`server.py`)

1. Add `import itertools` to the import block, after `import json`.
2. In `tableau_query_hyper`, delete:
   ```python
           # Add LIMIT if not present in the query (safety measure)
   ```
   and
   ```python
           sql_upper = sql.upper()
           if "LIMIT" not in sql_upper:
               sql = f"{sql} LIMIT {params.limit}"
   ```
   Keep `sql = params.sql.strip().rstrip(";")`.
3. Replace:
   ```python
                   # Execute the query
                   result = conn.execute_list_query(sql)
                   rows = list(result)
   ```
   with:
   ```python
                   # Execute the query and read at most `limit` rows
                   with conn.execute_query(sql) as result:
                       rows = list(itertools.islice(result, params.limit))
   ```
4. Replace the docstring paragraph:
   ```
       Safety: A LIMIT clause is automatically appended if not present in the query,
       using the 'limit' parameter (default 100) to prevent returning millions of rows.
   ```
   with:
   ```
       Safety: The query runs on a temporary copy of the extract, so the file is never
       changed. At most 'limit' rows (default 100) are returned, even if the query has
       its own larger LIMIT.
   ```

The rest stays as it is: the formatting code, the truncation hint (`len(rows) == params.limit`), the
"Query returned 0 rows." message and the annotations.

## HOW

- `Connection.execute_query` returns a `Result`. It can be iterated row by row and must be closed
  before the connection runs anything else; `with` closes it after the capped read.
- `itertools.islice` stops after `limit` rows, so larger results are never read in full.

## ALGORITHM

```
sql = strip whitespace and trailing ";"           # no LIMIT added
with conn.execute_query(sql) as result:
    rows = first `limit` rows of result
if no rows: return "Query returned 0 rows."
format rows as Markdown (unchanged)
```

## DATA

`rows` is a `list` of row lists, as before. The tool's return value (Markdown text or `Error ...`
text) is unchanged.

If the `DELETE` now returns `Error ...` text instead of "Query returned 0 rows.", write one line to
`pr_info/.blocked.txt` and stop.

## TESTS

- Write: `tests/test_server.py` (the new test and the added assertion above).
- Slow / integration tests: none (the project defines no markers; the Hyper tests run in the normal
  suite).
- Run the whole `tests/` folder; all step 1 tests and the existing `test_query_hyper` must still pass.
