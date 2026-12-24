# Summary: `tableau_query_hyper` — enforce read-only access and the row limit (#18)

## Problem

`tableau_query_hyper` is annotated `readOnlyHint: True` but can change data:

- It appends ` LIMIT n` to the SQL unless the text contains "limit" anywhere (case-insensitive
  substring). A column name, literal or comment containing "limit" disables the row limit, and a
  `DELETE` then runs.
- An appended LIMIT does not stop `INSERT INTO t SELECT …` or `CREATE TABLE x AS SELECT …`.
- For a `.twbx`, the extract is cached in a temp folder (`_hyper_extract_cache`). A write changes that
  cached copy for the rest of the server process, and the other Hyper tools see the changed data.

## Design changes

1. **Each query runs on a throwaway copy.** The tool copies the resolved `.hyper` (the original file, or
   the cached extract of a `.twbx`) into a fresh `tempfile.TemporaryDirectory()`, and opens the Hyper
   process and the connection on that copy. One `with` line holds the temp folder and the Hyper
   process. Python closes them right to left, so the connection and the process release the copy
   before the folder is deleted (Windows file locks).
2. **The row limit is enforced on the result, not on the SQL.** The tool no longer edits the SQL. It reads
   at most `limit` rows from `conn.execute_query(sql)` with `itertools.islice`. The result is opened
   with `with`, so it is closed after the capped read.

Unchanged: `_resolve_hyper_path`, `_hyper_extract_cache` (copies are never stored there), the other
Hyper tools, the trailing-`;` strip, the output formatting, the truncation hint, the "Query returned 0
rows." message, the tool annotations and `EXPECTED_TOOL_COUNT = 80`.

Behaviour changes:
- A LIMIT written in the SQL that is larger than `limit` is now capped at `limit`.
- A write statement runs on the copy only and is reported as "Query returned 0 rows.".

Out of scope (Phase 2, #12): statements that act on other files (other databases, copy to file), and
restricting the tool to a single SELECT/WITH.

## Constraints (fork)

- The change goes upstream: only `server.py` changes there. The tests exist only in this fork.
- No reformatting, renaming or other cleanup. Don't mention mcp-coder in code or comments.
- Keep Python 3.10 support.

## Files

| File | Change |
|------|--------|
| `server.py` | Modify `tableau_query_hyper` (temp copy, `islice` row limit, docstring); add `import itertools` |
| `tests/conftest.py` | Add fixture `credit_limit_hyper` |
| `tests/test_server.py` | Add a `_query` helper and three tests |

No new modules or folders.

## Steps

1. [step_1.md](./step_1.md): queries run on a temp copy (the `DELETE` changes neither the `.hyper` nor the cached `.twbx` extract).
2. [step_2.md](./step_2.md): the row limit is enforced on the result, and the LIMIT append is removed.
