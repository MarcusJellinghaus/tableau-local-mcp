# Step 15: `tableau_list_hyper_tables`: one line per table

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_15.md`). Implement
> step 15 only:
> 1. Write the tests.
> 2. Rewrite the lines of `tableau_list_hyper_tables` as plain lines, one per table, with
>    a heading line per extract when a .twbx has several.
> 3. Update the old Markdown tests, the docstring and `README.md`, and add a row to
>    `tests/tools/test_reply_sizes.py`.
>
> No stopping point here. Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/hyper.py` (`tableau_list_hyper_tables`,
  `_table_lines`)
- New: `tests/tools/test_hyper_compact.py` (steps 16 and 17 add to it)
- Modified: `tests/tools/test_hyper.py`, `tests/tools/test_hyper_extracts.py` and others
  asserting `# Tables in`, `## Schema:` or `**Total:**`; `tests/tools/test_reply_sizes.py`;
  `README.md`

## WHAT

`_table_lines(conn) -> tuple[list[str], int]` returns one line per table:
`f"{table}: {cols} columns, {rows:,} rows"`, where `str(TableName)` gives
`"Extract"."Extract"`, the form a query uses.

## HOW

- The schema and table names stay as identifiers.
- With several extracts, a heading `Extract <label>:` comes before its tables, and an
  extract without tables reads `  no tables`.

## ALGORITHM

```
for each extract: [heading if several] + table lines (indented two spaces under a heading)
total == 0 -> "No tables found in this Hyper file."
last line: "Columns: tableau_describe_hyper_table" + ("; SQL: tableau_query_hyper" if context.allow_sql_queries)
```

## DATA

```
"Extract"."Extract": 5 columns, 1,000 rows
Columns: tableau_describe_hyper_table; SQL: tableau_query_hyper
```

## TESTS

`tests/tools/test_hyper_compact.py`:
- one line per table with schema and table name; the name is accepted by
  `tableau_describe_hyper_table` (`schema_name`, `table_name`);
- several extracts: one heading each, holding the `extract_name` to pass;
- the SQL hint only when queries are enabled.

Add the `tableau_list_hyper_tables` row to `tests/tools/test_reply_sizes.py` (use the
`credit_limit_hyper` fixture).

Slow or integration tests: none. The Hyper tests use the local Hyper API process, as the
existing ones do.
