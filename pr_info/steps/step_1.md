# Step 1 — Text rules for `tableau_query_hyper`

## LLM prompt

> Read `pr_info/steps/summary.md` and issue #71 (Constraints, Tests), then implement
> `pr_info/steps/step_1.md`: write the tests first, then the code, so they pass. The tool stays
> registered as today; registration changes in step 3. One commit.

## WHERE

- `src/tableau_local_mcp/tools/hyper.py`
- `tests/tools/test_hyper.py` (new)
- `tests/test_server.py`
- `tests/test_project_dir.py`

## WHAT

```python
_FIRST_KEYWORD = re.compile(
    r"(?:\s++|--[^\r\n]*+|(?>/\*.*?\*/))*+(?:select|with)\b", re.IGNORECASE | re.DOTALL
)
_EXTERNAL = re.compile(r"\bexternal\b", re.IGNORECASE)
_UNICODE_ESCAPE = re.compile(r"u&[\"']", re.IGNORECASE)

def _check_sql(sql: str) -> str | None:
    """Return why the query is refused, or None. Docstring states the three rules and why."""
```

## HOW

- In `tableau_query_hyper`, inside the existing `try`, before `_resolve_hyper_path`:
  `sql = params.sql.strip().rstrip(";")`, then `reason = _check_sql(sql)`; if set, return
  `f"Error: query refused: {reason}"`. The same `sql` is executed later (unchanged).
- Rewrite the tool docstring: replace "Supports full SQL ..." with the rules — one SELECT or WITH
  query; refused when it contains the word `external` or a `U&` escape. Keep the copy and row-limit
  sentences and the examples.
- Add the same rules, in one sentence, to the `sql` field description of `HyperQueryInput`.

## ALGORITHM

```
if not _FIRST_KEYWORD.match(sql): return "it must start with SELECT or WITH."
if _EXTERNAL.search(sql): return "it contains the word 'external', which reads files."
if _UNICODE_ESCAPE.search(sql): return "it contains a Unicode escape (U& followed by a quote)."
return None
```

## DATA

- `_check_sql` → `str | None` (reason without the `Error:` prefix).
- Refused reply: `"Error: query refused: <reason>"`, returned before Hyper starts.

## TESTS

New `tests/tools/test_hyper.py`:

- Fixture `outside_dir`: `tmp_path_factory.mktemp("outside")` with `data.csv` (`a,b\nsecret,1\n`).
  Paths go into the SQL with `.as_posix()`.
- `test_refused` — parametrized `(sql, reason fragment)`. Filepath is `tmp_path / "data.hyper"`,
  which does not exist: the refusal must come before the file is opened. Assert the reply starts
  with `"Error: query refused"`, contains the fragment, and `outside_dir` still holds only
  `data.csv`. Cases:
  - Problem statements: `SELECT * FROM external('<csv>', COLUMNS => DESCRIPTOR(a text, b text), FORMAT => 'csv')`,
    `COPY (SELECT 1 AS a) TO '<dir>/c.csv' WITH (FORMAT => 'csv')`, `CREATE DATABASE "<dir>/d.hyper"`,
    `ATTACH DATABASE "<dir>/d.hyper" AS o`.
  - `external` inside a WITH, inside a subquery, with a comment before the bracket, as
    `"external"`, as `pg_catalog.external`; `U&"\0065xternal"` and `u&"\0065xternal"`.
  - The four comment tricks from the issue, each with a `COPY ... TO '<dir>/c.csv'`
    (backtracking, `\r` line end, U+2028, nested block comment).
  - `SELECT 'EU&'` (documents the accepted false refusal).
- `test_accepted` — uses `credit_limit_hyper`; each reply does not start with `Error`:
  `SELECT 1 AS external_id`, `SELECT 'EU&UK'`, `-- note\nSELECT COUNT(*) FROM "public"."t"`,
  `/* note */ WITH x AS (SELECT 1) SELECT * FROM x`,
  `WITH x AS (SELECT 1) DELETE FROM "public"."t" WHERE "Credit Limit" > 10` (→ `"Query returned 0 rows."`),
  `WITH x AS (SELECT 1) INSERT INTO "public"."t" SELECT 99` (→ `"Query returned 0 rows."`).

`tests/test_server.py`:

- `DELETE_SQL` becomes `'WITH x AS (SELECT 1) DELETE FROM "public"."t" WHERE "Credit Limit" > 10'`.
- `test_query_hyper_does_not_change_the_twbx_extract`: assert `_query(twbx, DELETE_SQL) == "Query returned 0 rows."`.

`tests/test_project_dir.py`:

- `EXTRA_ARGS["tableau_query_hyper"] = {"sql": "SELECT 1"}` (the text check now runs before the
  path check).

Slow or integration tests: none.
