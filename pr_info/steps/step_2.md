# Step 2 — caches → `state.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (shared rules, done criteria) and this file. Implement step 2 only: move the four module-level caches from `src/tableau_local_mcp/server.py` to the new `src/tableau_local_mcp/state.py`, and switch the tests' cache references to `state`. Code moves byte-identical. Finish with one commit.

## WHERE

- New: `src/tableau_local_mcp/state.py`
- Modified: `src/tableau_local_mcp/server.py`, `tests/conftest.py`, `tests/test_server.py`

## WHAT

`state.py` gets the block that sits after the last model before `_hyper_log_dir` today. It moves byte-identical, with each comment directly above its cache:

```python
"""Module-level caches shared by the tools; cleared in place, never rebound."""

from lxml import etree

# In-memory cache of parsed workbooks for multi-step editing workflows
_workbook_cache: dict[str, etree._ElementTree] = {}

# Disk state of each cached workbook when it was parsed: ... (2 comment lines)
_workbook_disk_state: dict[str, tuple[int, bytes]] = {}

# Cache for extracted .hyper file paths from .twbx files
_hyper_extract_cache: dict[str, str] = {}

# st_mtime_ns of each .twbx when its extract in _hyper_extract_cache was taken
_hyper_extract_mtime_cache: dict[str, int] = {}
```

`# Writable temp directory for Hyper engine logs` and `_hyper_log_dir` stay in `server.py` until step 4.

## HOW

`server.py`: add

```python
from tableau_local_mcp.state import (
    _hyper_extract_cache,
    _hyper_extract_mtime_cache,
    _workbook_cache,
    _workbook_disk_state,
)
```

All four are still used in `server.py` in this step. The two Hyper caches are dropped again in step 4.

Tests (prefix only):

- `tests/conftest.py`: the eight `server._…cache/_disk_state.clear()` calls → `state.…`. Import `server, state` (`server` stays for `_get_hyper_process` until step 4).
- `tests/test_server.py`: `server._workbook_cache` → `state._workbook_cache`. Import `app, server, state`.

## ALGORITHM

```
edit tests (prefixes, imports)       -> tests fail: no module state
create state.py with the moved block
server.py: delete block, import the four names from state
measure header codes; set state.py / trim server.py header
format, run all done criteria, commit
```

## DATA

- `_workbook_cache`: `{filepath: parsed tree}`
- `_workbook_disk_state`: `{filepath: (st_mtime_ns, sha256 digest)}`
- `_hyper_extract_cache`: `{twbx path: extracted .hyper path}`
- `_hyper_extract_mtime_cache`: `{twbx path: st_mtime_ns}`

The same dict objects are shared by every importer, so they are only ever mutated (`.clear()`, item set, `.pop()`). If any module rebinds one of these names, write one line to `pr_info/.blocked.txt` and stop.

## TESTS

- Change: `tests/conftest.py`, `tests/test_server.py`
- Slow/integration: none
