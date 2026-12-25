# Step 5: Clean up `hyper.py`; final verification

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_5.md`).
> Remove the exception header from `src/tableau_local_mcp/tools/hyper.py` and fix its
> findings as described below, without changing behaviour or client-visible text.
> Verify with the scratch probe from step 1, then run the final verification of the
> whole branch. Run the formatter, make exactly one commit containing only `hyper.py`,
> then delete the scratch files listed below.

## Precondition

- `.scratch/probe_31/baseline.txt`, `.scratch/probe_31/test_count.txt` and
  `.scratch/test_probe_31.py` exist. If not, write one line to `pr_info/.blocked.txt`
  and stop.

## WHERE

`src/tableau_local_mcp/tools/hyper.py`

## WHAT

- Delete the three header lines.
- `from mcp.types import ToolAnnotations`; 3 decorators → `ToolAnnotations(...)`, same values.
- `Optional[str]` → `str | None` (2×); drop `from typing import Optional`.
- Validator docstrings (3× `validate_filepath`): summary line, `Returns:`, `Raises:`
  (`ValueError` when the path is not `.hyper` / `.twbx`).
- SIM117 (2×, `tableau_list_hyper_tables`, `tableau_describe_hyper_table`), merged by hand:

```python
with (
    _get_hyper_process() as hyper,
    Connection(endpoint=hyper.endpoint, database=hyper_path) as conn,
):
    ...  # former inner body, dedented one level
```

- S608, three real queries: inline suppression on the line of the f-string itself:

```python
f"SELECT COUNT(*) FROM {table}"  # noqa: S608  # TableName escapes the name
```

  Same for `f"SELECT COUNT(*) FROM {target_table}"` and
  `sample_query = f"SELECT * FROM {target_table} LIMIT 3"`. After formatting, check
  that each comment still sits on the f-string line, not on the `execute_scalar_query(` line.
- S608, the "SQL Syntax Error" hint in `tableau_query_hyper`: not a query. Move the
  hint into a plain string, same output, no suppression:

```python
syntax_hint = (
    "**Hint:** Use double-quoted identifiers for names: "
    '`SELECT "Column" FROM "Schema"."Table"`'
)
return f"SQL Syntax Error: {error_msg}\n\n" + syntax_hint
```

- F541 (2×): `f"\n## Sample Data (first 3 rows)\n"` and `f"# Query Results\n"` → plain strings.
- `_extract_column_names_from_sql` docstring (D205, D212, DOC201):

```python
"""Best-effort extraction of column names/aliases from a SELECT statement.

Falls back to generic Col_1, Col_2, etc.

Returns:
    One name per result column.
"""
```

- Fix anything else that fires once the header is gone.

## ALGORITHM

None (mechanical edits).

## DATA

Unchanged: all tool output strings, including the syntax error hint.

## TESTS

- Test files to write or change: none (scratch probe only).
- Tests exercising this step: `tests/test_server.py` and `tests/test_round_trips.py`
  (`tableau_query_hyper`), `tests/test_tool_snapshot.py`. They start Hyper.
- Probe passes against the baseline. On "Failed to start a new Hyper instance", rerun
  before treating it as a regression.

## Final verification (after the module is clean, before the commit)

- mypy, ruff and pylint green for all five modules; none of them carries a header line.
- Full test suite green; passed-test count equals `.scratch/probe_31/test_count.txt`.
- `tests/test_tool_snapshot.py` passes on its own.
- All five modules under 600 lines.

## Clean-up (after the commit)

- `delete_this_file(".scratch/test_probe_31.py")`
- `delete_directory(".scratch/probe_31", recursive=True)`
