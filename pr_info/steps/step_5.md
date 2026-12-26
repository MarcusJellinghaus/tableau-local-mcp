# Step 5: Hyper

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`):
`hyper_engine.py` and `tools/hyper.py` raise `ToolFailure`, with one
`_hyper_failure` that names the given file and extract and removes temp paths. Follow
the routine in the summary for `tools/hyper.py`. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/hyper_engine.py`
- `src/tableau_local_mcp/tools/hyper.py`
- `tests/test_hyper_engine.py`, `tests/tools/test_hyper.py`,
  `tests/tools/test_hyper_extracts.py`, `tests/test_mcp_client.py`,
  `tests/test_damaged_files.py`, `tests/test_project_dir.py`, `tests/test_tool_failures.py`

## WHAT

`hyper_engine.py`:

```python
def _hyper_failure(
    exc: HyperException, given: str, extract: str | None, *paths: str
) -> ToolFailure:
    """Hyper's message, naming the given file and extract instead of the paths used."""

def _resolve_hyper_path(filepath: str, extract_name: str | None = None) -> tuple[str, str | None]:
    """... Returns: the .hyper path, and the extract entry (None for a .hyper file)."""

def _unpack(filepath: str, stamp: FileStamp, entry: str, given: str) -> str: ...
```

- `_extract_names`: missing file → `ToolFailure`; opening the zip inside
  `except _UNREADABLE as e: raise _unreadable(given, e) from e`, where `given` is the
  caller's spelling kept before `_check_path`; "No .hyper extract found…" →
  `ToolFailure`.
- `_resolve_hyper_path`: the three `ValueError` → `ToolFailure` (several extracts without
  `extract_name`, unknown `extract_name`, `extract_name` for a `.hyper`); passes
  `filepath` as `given` to `_unpack`.
- `_stamp_of`: missing file → `ToolFailure`.
- `_unpack`: folder creation and extraction inside `except _UNREADABLE` →
  `_unreadable(given, e)`.

`tools/hyper.py`:

- List: one `except HyperException` around the `with _get_hyper_process()` block; a
  variable `current: tuple[str | None, str | None]` holds the entry and path being read,
  so the failure names the extract (the whole call fails, as today). `_file_table_lines`
  loses its `try` and its `heading` parameter. "No tables found in this Hyper file." stays
  a normal reply.
- Describe: "No tables found in schema…", "Multiple tables found…", "Table … not found…"
  → `ToolFailure` (keep "Available: …"); one `except HyperException`.
- Query: refused SQL → `ToolFailure(f"Query refused: {reason}")`; the `except Exception`
  becomes `except HyperException`, which keeps the two hints and the
  `SQL Syntax Error:` wording and raises `ToolFailure`; the temp copy path is passed to
  `_hyper_failure`. "Query returned 0 rows." stays a normal reply.
- Docstrings: "the reply is an error that lists the names" stays true; drop "or error"
  promises.

## HOW

`hyper_engine` imports `_UNREADABLE` and `_unreadable` from `workbook_io` (existing layer
direction). `HyperException` is caught only in `hyper_engine` and `tools/hyper.py`.

## ALGORITHM

```
_hyper_failure(exc, given, extract, *paths):
    text = str(exc)
    for p in paths: text = text.replace(p, given).replace(p.replace("\\", "/"), given)
    where = f"'{given}'" + (f", extract '{extract}'" if extract else "")
    return ToolFailure(f"Hyper could not read {where}: {text}")
```

Probe first: how Hyper writes the path in its message (quotes, slashes) for a damaged
`.hyper`, so the replace removes every form of the temp path.

## DATA

`_resolve_hyper_path` returns `(path, entry)`; callers unpack it.

## TESTS

- `tests/test_hyper_engine.py`: `pytest.raises(ValueError)` → `ToolFailure`;
  `_resolve_hyper_path` return value.
- `tests/tools/test_hyper.py`, `tests/tools/test_hyper_extracts.py`: routine; explicit
  tests for describe without tables in the schema, with several tables, with an unknown
  table; several extracts without `extract_name`; unknown `extract_name`;
  `extract_name` for a `.hyper`; list where one of several extracts can't be opened
  (raises, names that extract). Normal replies stay: list without tables, query with 0
  rows.
- `tests/test_damaged_files.py`: a `.twbx` whose extract entry holds garbage bytes →
  describe raises `ToolFailure` naming the given `.twbx` and the extract entry, and not
  containing the server temp folder (`hyper_engine._server_temp_dir()`).
- `tests/test_mcp_client.py::test_log_file_holds_no_tool_parameters`: the failing query
  now gives `isError` true; its message check and the log checks stay.
- `tests/test_project_dir.py`: `test_resolve_hyper_path_keeps_crafted_entry_inside`
  unpacks the tuple (`hyper_path, entry = _resolve_hyper_path(...)`) and asserts the
  entry is the crafted entry name; the `_query` rows of `test_refusals` switch to
  `pytest.raises(ToolFailure)`, with the `_assert_refused` checks on the exception's
  message.
- `tests/test_tool_failures.py`: remove `hyper`; add a row with `{"filepath":
  "missing.hyper"}` for `tableau_list_hyper_tables`, expecting `File not found`.

Slow or integration tests: `tests/test_hyper_engine.py`, `tests/tools/test_hyper.py`,
`tests/tools/test_hyper_extracts.py`, `tests/test_damaged_files.py`,
`tests/test_mcp_client.py` (real Hyper process).
