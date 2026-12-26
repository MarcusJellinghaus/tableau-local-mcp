# Summary — #107: SQL results show wrong column names, and years as 2,025

## Goal

`tableau_query_hyper` (in `src/tableau_local_mcp/tools/hyper.py`) has two bugs:

1. It guesses the header names from the SQL text (between the first `SELECT` and the first `FROM`).
   With CTEs, `EXTRACT(… FROM …)`, aliases without `AS`, `DISTINCT` or `SELECT *`, the guessed names are wrong.
2. It formats every `int` and `float` with thousands separators: the year 2025 shows as `2,025`, a
   double year as `2,025.00`. A `bool` is an `int` in Python, so `true` shows as `1`.

## Design changes

- **Names come from the query result.** Hyper reports them in `result.schema.columns`. The tool
  reads `column.name.unescaped` inside the `with conn.execute_query(sql) as result:` block. The SQL
  parser `_extract_column_names_from_sql` is deleted. It has no tests and no other callers.
  - Hyper's own behaviour is accepted as it is: a column without an alias gets Hyper's name (`sum`,
    `3`), names can repeat, and unquoted aliases come back in lower case.
- **One function formats one cell.** The new helper `_format_cell(value: object) -> str` replaces
  the inline `if/elif` chain in the row loop. Values can be tested without Hyper, and #96 has one
  place to change.
  - `None` → `NULL`
  - `bool` → `true` / `false`, checked before `int`
  - `float` → `f"{v:.2f}"` (the two-decimal rounding stays; #96 changes it)
  - `int` → `str(v)`
  - anything else → `str(v)`, cut to 50 characters plus `...`, as today

Nothing else changes in the reply: the title, row count, limit note, the table layout, the
`**Query:**` line, and `Query returned 0 rows.` all stay. No new modules, no new dependencies, no
change to the tool's docstring, input model or tool snapshot.

Facts measured on this branch with a scratch probe (`tests/sample_workbooks/basic/demo.twbx`):

- The extract table is `"Extract"."Extract"`: 4 columns (`Order Date`, `Region`, `Product`,
  `Amount`), 50 rows.
- Hyper returns `true` as Python `bool`, `date_part('year', …)` as `float` (`2025.0`), and
  `EXTRACT(YEAR FROM …)` and `2025` as `int`.

## Out of scope (from the issue)

- `True` in `tableau_describe_hyper_table`.
- Row counts with separators in `tableau_list_hyper_tables` / `tableau_describe_hyper_table`.
- The rounding to two decimals and the table form (#96).
- Escaping `|` or line breaks in names (#96).

## Files

| File | Change |
|---|---|
| `src/tableau_local_mcp/tools/hyper.py` | modify: names from `result.schema.columns`; delete `_extract_column_names_from_sql`; add `_format_cell` |
| `tests/tools/test_hyper.py` | modify: header test on the sample workbook; `_format_cell` test; `test_large_sort_still_works` expects `\| 100000 \|`; module docstring |

No files are created or deleted, apart from the `pr_info/` step files.

## Steps

1. [step_1.md](./step_1.md): column names from the query result.
2. [step_2.md](./step_2.md): cell formatting without thousands separators, booleans as `true` / `false`.
