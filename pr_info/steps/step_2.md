# Step 2: `ServerContext` and `_file_stamp` — one context object; the disk check includes size

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` exactly: replace
> the four module-level caches in `state.py` with one `ServerContext` instance, and replace
> `_mtime_ns` with `_file_stamp` (mtime and size) in the parse, the save and the Hyper extract
> cache. Write the two size tests first. Cache keys stay `os.path.expanduser(path)` in this
> step. One commit.

## WHERE

- `src/tableau_local_mcp/state.py`: rewritten
- `src/tableau_local_mcp/workbook_io.py`: `_file_stamp`, `_forget_workbook`, `_parse_workbook`,
  `_store_workbook`
- `src/tableau_local_mcp/hyper_engine.py`: `_resolve_hyper_path`
- `src/tableau_local_mcp/tools/workbook.py`: `tableau_save_workbook`
- `tests/conftest.py`: `clear_workbook_cache`, `schema_errors`
- Tests that use `state._workbook_cache` and the other caches (list in the summary)

## WHAT

```python
# state.py
"""The server context: the caches shared by the tools; one instance, cleared in place, never rebound."""

FileStamp = tuple[int, int]  # (st_mtime_ns, st_size)

@dataclass
class ServerContext:
    """The caches; one instance, `context`."""
    # Parsed workbooks, by cache key
    workbooks: dict[str, etree._ElementTree] = field(default_factory=dict)
    # Stamp of the .twb/.twbx when it was parsed, and sha256 of the parsed tree; same keys as workbooks
    disk_state: dict[str, tuple[FileStamp, bytes]] = field(default_factory=dict)
    # .twbx -> (path of its extracted .hyper, stamp of the .twbx when extracted)
    hyper_extracts: dict[str, tuple[str, FileStamp]] = field(default_factory=dict)

    def clear(self) -> None:
        """Empty all caches in place."""

context = ServerContext()

# workbook_io.py
def _file_stamp(path: str) -> FileStamp | None:
    """Return (st_mtime_ns, st_size) of the file, or None if it does not exist."""
```

## HOW

- Modules import `context` (`from tableau_local_mcp.state import context`) and use
  `context.workbooks`, `context.disk_state` and `context.hyper_extracts`. Nobody rebinds `context`.
- `_mtime_ns` is removed. Every caller uses `_file_stamp`:
  - `_parse_workbook`;
  - `tableau_save_workbook`: `_file_stamp(filepath) != context.disk_state[filepath][0]`;
  - `_resolve_hyper_path`.
- Tests use `state.context.workbooks[...]` where they used `state._workbook_cache[...]`.
  Fixture `clear_workbook_cache` calls `state.context.clear()` before and after each test.

## ALGORITHM

```
_resolve_hyper_path(filepath):
    filepath = expanduser(filepath); stamp = _file_stamp(filepath)
    if stamp is None: raise FileNotFoundError        # one existence check, replaces os.path.exists
    if filepath ends with ".hyper": return filepath
    cached = context.hyper_extracts.get(filepath)
    if cached and cached[1] == stamp and os.path.exists(cached[0]): return cached[0]
    extract the first .hyper entry to a new temp folder; store (hyper_path, stamp); return hyper_path
```

`_parse_workbook` keeps its logic, with `stamp` in place of `mtime`.

## DATA

- `FileStamp = tuple[int, int]`.
- `context.disk_state[key] == (stamp, sha256 digest)`.
- `context.hyper_extracts[key] == (extract path, stamp)`.

## TESTS

Write these first, in `tests/test_server.py`:

- `test_read_sees_size_change_with_same_mtime(twb_path)`: list the fields; write
  `_with_profit(...)` bytes; `os.utime` back to the old `st_mtime_ns`; list again → "Profit" is shown.
- `test_query_hyper_sees_size_change_with_same_mtime(credit_limit_hyper, tmp_path)`: like
  `test_query_hyper_sees_changed_twbx_extract`, but the replaced `.twbx` gets its old mtime back.
  - The archives are stored uncompressed and Hyper allocates in blocks, so 10 rows instead of
    50 need not change the size. Force it: `new.twbx` also gets an extra entry
    (`archive.writestr("pad.txt", "x" * 1000)`).
  - Before the second query, assert `new_twbx.stat().st_size != <old .twbx size>` and that
    `twbx.stat().st_mtime_ns` equals the old value.
  - Then the query shows `| 10 |`.

Change the existing tests to `state.context` (no behaviour change).

Slow or integration tests: the Hyper tests in `tests/test_server.py` start the Hyper process.
