# Step 1 — Column names from the query result

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only.
> Write the test first and see it fail, then change the code until it passes. Keep the change
> minimal. This step produces exactly one commit: test + implementation, all checks passing.

## WHERE

- `src/tableau_local_mcp/tools/hyper.py`: `tableau_query_hyper`; delete `_extract_column_names_from_sql`.
- `tests/tools/test_hyper.py`: new test `test_header_names_come_from_the_result`.

## WHAT

No new functions. In `tableau_query_hyper`:

```python
with conn.execute_query(sql) as result:
    col_names = [column.name.unescaped for column in result.schema.columns]
    rows = list(itertools.islice(result, params.limit))
```

- Delete the call `_extract_column_names_from_sql(params.sql, len(rows[0]))` and the three comment
  lines above it ("Try to get column names … from the SQL SELECT clause").
- Delete the function `_extract_column_names_from_sql`.
- Use `.unescaped`. `column.name` alone prints with double quotes.
- Leave `import re` in place, since `_check_sql`'s patterns still use it.

## HOW

- `result.schema` is a `tableauhyperapi.ResultSchema`. Its `columns` have a `name` of type `Name`
  with the property `unescaped`. No new import is needed.
- Read the names inside the `with` block, before the result is closed.
- The `if not rows: return "Query returned 0 rows."` line stays where it is and unchanged.

## ALGORITHM

```
open result of sql
names = unescaped name of each column in result.schema
rows = first `limit` rows of result
if no rows: return "Query returned 0 rows."
header line = "| " + " | ".join(names) + " |"   (unchanged)
```

## DATA

`col_names: list[str]`, one entry per result column, in result order. Duplicates are possible
(Hyper's own names such as `sum`).

## TESTS

`tests/tools/test_hyper.py`:

- Add a module constant for the sample workbook:
  `SAMPLE = Path(__file__).parents[1] / "sample_workbooks" / "basic" / "demo.twbx"`.
  Add `TABLE = '"Extract"."Extract"'`.
- `test_header_names_come_from_the_result(sql, header, tmp_path, run_tool)`, parametrized:
  copy `SAMPLE` to `tmp_path / "demo.twbx"` (`shutil.copyfile`; `tmp_path` is the project folder),
  run `tableau_query_hyper` with `sql.format(table=TABLE)`, and assert
  `header in reply.splitlines()`. The test compares the whole header line, because the reply
  repeats the SQL.

| sql | header |
|---|---|
| `WITH t AS (SELECT "Region", SUM("Amount") AS total FROM {table} GROUP BY "Region") SELECT "Region" AS r, total AS s FROM t` | `\| r \| s \|` |
| `WITH t AS (SELECT "Region", "Amount" FROM {table}) SELECT COUNT(*) AS n FROM t` | `\| n \|` |
| `SELECT EXTRACT(YEAR FROM "Order Date") AS yr, SUM("Amount") AS total FROM {table} GROUP BY 1` | `\| yr \| total \|` |
| `SELECT "Region" AS from_region, "Amount" AS a FROM {table}` | `\| from_region \| a \|` |
| `SELECT DISTINCT "Region", "Product" FROM {table}` | `\| Region \| Product \|` |
| `SELECT "Region" r, "Amount" amt FROM {table}` | `\| r \| amt \|` |
| `SELECT * FROM {table}` | `\| Order Date \| Region \| Product \| Amount \|` |

- In the module docstring, add one line: the query reply takes its header from the result.
- Existing tests that assert `| 50 |`, `| 10 |` or `| 42 |` are unaffected.

Slow or integration tests: none (the project defines no markers). Every test here starts a local
Hyper process, as the existing tests in this file do.
