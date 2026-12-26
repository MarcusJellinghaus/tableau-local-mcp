# Summary — #180: `tableau_list_custom_sql` hides Initial SQL, lists each query once, reads `one-time-sql`

## Goal

- Initial SQL (attributes `one-time-sql` and `initial-sql`) is reported by default with its
  length only, because it may hold passwords. Its text comes only with
  `show_initial_sql=true`.
- Each Custom SQL query is listed once, even when `<object-graph>` repeats it.
- Custom SQL queries stay in full: showing them is the tool's purpose.
- No attempt is made to find and mask passwords inside SQL text.

## Architectural / design changes

All the code changes are in one module, `src/tableau_local_mcp/tools/custom_sql.py`. No new
module and no new data classes.

| Topic | Before | After |
|---|---|---|
| Datasources read | `.//datasource`, so the copies in worksheets were read too | `./datasources/datasource`, as `tableau_read_workbook_structure` does |
| `Parameters` datasource | Skipped by name | No special case: it has no relation or connection, so it produces nothing |
| Connections for Initial SQL | Every `.//connection` | `_real_connections(ds)` from `datasource_info.py`: the inner connections of the named connections, or the datasource's own connection |
| Initial SQL attributes | `initial-sql` only, printed in full | `one-time-sql` and `initial-sql`, under the same rule: length by default, text only with `show_initial_sql` |
| Duplicates | None removed | An ordered dict per datasource, keyed by (`connection`, `name`, stripped text); first occurrence wins |
| `<object-graph>` | Read | Still read (`ds.iter("relation")`): some Tableau versions write the connection's relation as `<_.fcp.ObjectModelEncapsulateLegacy.false...relation>`, which leaves the query only in `<object-graph>` |
| Reply | Markdown headings, "Query N", "Table alias" | Compact plain text, see below |
| Tool description | Long docstring | "List the Custom SQL queries of a workbook in full, per datasource. Initial SQL, which Tableau runs when it connects, is listed with its length only." |

### Reply format

Datasources are separated by a blank line. Within a datasource: the label line, then each query,
then each Initial SQL line.

```
Sales:
Custom SQL Query (db1):
```sql
SELECT 1
```
Initial SQL (db1): 15 characters, may hold passwords; show_initial_sql=true shows it
```

- Datasource label: caption, else name.
- Connection label: the named connection's caption, else its name. A connection that isn't in a
  named connection gets no brackets.
- A query shows its `name`. It also shows `(<connection label>)` when the datasource has more
  than one real connection. A `connection` value that matches no named connection is shown as it
  is.
- Initial SQL: one line per connection. Its text is the distinct non-empty stripped values of
  `one-time-sql` and `initial-sql`, joined by a newline, and the length shown is that text's
  length. With `show_initial_sql=true` the line becomes `Initial SQL (db1):` followed by a
  ```` ```sql ```` block.
- Nothing found anywhere: `No Custom SQL or Initial SQL found.`

### Input

`CustomSqlInput` gets
`show_initial_sql: bool = Field(False, description="Show the text of Initial SQL, which may hold passwords")`.
`TOOL_LIST_LIMIT` stays: the parameter adds about 125 characters and the shorter description
saves about 187.

## Files

| File | Change |
|---|---|
| `src/tableau_local_mcp/tools/custom_sql.py` | Modified: new parameter, docstring and reply |
| `tests/tools/test_custom_sql.py` | Created: tests of the reply |
| `tests/tool_snapshot.json` | Modified: regenerated, the new parameter only |
| `README.md` | Modified: the `tableau_list_custom_sql` line |
| `tests/LLM_TEST_PLAN.md` | Modified: the CONN-04 check |

Unchanged: `datasource_info.py` (`_real_connections` is reused as it is),
`tests/test_tool_failures.py` (the "File not found" case stays), `TOOL_LIST_LIMIT` in
`tests/test_mcp_client.py`.

## Steps

1. `step_1.md`: the tool's new behaviour, its tests, the regenerated snapshot and the two doc
   lines in `README.md` and `tests/LLM_TEST_PLAN.md` (one commit, because the snapshot test
   fails as soon as the parameter exists, and the doc lines are too small for a step of their
   own).
