# review-implementation review log 1

## Round 1 — 2026-12-26

**Findings**:

`src/tableau_local_mcp/workbook_io.py:316` — medium — The `except _UNREADABLE_ARCHIVE` around the whole save covers temp file, write, mode copy, disk check, backup and replace, and it includes `RuntimeError` (and so `RecursionError`) and `NotImplementedError`. A bug anywhere in serialising or writing becomes the misleading "Could not read '<file>'" `ToolFailure` instead of an unexpected error. Limit it to the `_read_twb_bytes`/`.twbx` rebuild reads.
`src/tableau_local_mcp/workbook_io.py:318` — low — A `.twbx` damaged at save time is named by the resolved `filepath`, not the path the caller gave. The issue requires the caller's name; `tableau_save_workbook` resolves the path before calling `_save_workbook_to_disk` and does not pass the given path along.
`src/tableau_local_mcp/workbook_io.py:50` — low — For an `OSError`, `_unreadable` uses `str(exc)`, which also holds the resolved absolute path. In `hyper_engine._unpack` that is the server temp folder (e.g. `makedirs` failing). This conflicts with the rule that no temp path reaches the caller; `exc.strerror` would avoid it.
`src/tableau_local_mcp/tools/hyper.py:440` — low — An `OSError` from `TemporaryDirectory`/`shutil.copy` in `tableau_query_hyper` is not turned into `ToolFailure`. It arrives as an unexpected error with the raw temp path, although the issue lists `OSError` as expected in the Hyper tools.
`src/tableau_local_mcp/hyper_engine.py:87` — low — `_hyper_failure` puts "Hyper could not read '<file>'" in front of every `HyperException`, including SQL errors from `tableau_query_hyper`. A syntax or missing-table error then reads as "SQL Syntax Error: Hyper could not read 'x.hyper': syntax error…", which wrongly suggests the file is unreadable.
`tests/test_tool_failures.py:299` — low — The `tableau_query_hyper` branch is dead: no `CLIENT_CASES` row uses that tool. Remove the branch, or add a query-refusal row so the tool registered via `mcp.add_tool` is covered through the client too.

**Decisions**:

tasks

- In src/tableau_local_mcp/workbook_io.py (~line 316), narrow the `except _UNREADABLE_ARCHIVE` in the save path so it wraps only the `_read_twb_bytes`/`.twbx` rebuild reads, not the temp file creation, write, mode copy, disk check, backup and replace. Serialising or writing bugs (including RuntimeError/RecursionError/NotImplementedError) must surface as unexpected errors, not as a "Could not read '<file>'" ToolFailure.
- Make a `.twbx` damaged at save time (src/tableau_local_mcp/workbook_io.py ~line 318) be named by the path the caller gave, not the resolved `filepath`. Pass the caller's path from `tableau_save_workbook` into `_save_workbook_to_disk` and use it in the ToolFailure message. Add or extend a test that asserts the caller's path appears in the message.
- In `_unreadable` (src/tableau_local_mcp/workbook_io.py ~line 50), build the message for an `OSError` from `exc.strerror` (falling back to the exception class name when strerror is None) instead of `str(exc)`, so no resolved or temp path (e.g. the hyper_engine._unpack temp folder) reaches the caller. Add a test asserting the temp path is not in the message.
- In `tableau_query_hyper` (src/tableau_local_mcp/tools/hyper.py ~line 440), catch `OSError` from `TemporaryDirectory`/`shutil.copy` and raise a ToolFailure that names the caller's file and does not include the temp path. Add a test for it.
- In `_hyper_failure` (src/tableau_local_mcp/hyper_engine.py ~line 87), add the "Hyper could not read '<file>'" prefix only to failures from opening/attaching the file. SQL errors from `tableau_query_hyper` (syntax errors, missing tables) should report the Hyper message without suggesting the file is unreadable. Add a test that a SQL syntax error message does not contain "could not read".
- In tests/test_tool_failures.py (~line 299), add a `CLIENT_CASES` row that triggers a `tableau_query_hyper` refusal, so the `mcp.add_tool`-registered tool is covered through the client and the existing `tableau_query_hyper` branch is exercised.

**Changes**:

applied
applied
applied
applied
applied
applied
applied
