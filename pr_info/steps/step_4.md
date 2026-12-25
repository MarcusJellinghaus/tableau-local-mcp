# Step 4 — Hyper engine → `hyper_engine.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (shared rules, done criteria) and this file. Implement step 4 only: move `_hyper_log_dir`, `_get_hyper_process` and `_resolve_hyper_path` from `src/tableau_local_mcp/server.py` to the new `src/tableau_local_mcp/hyper_engine.py`, and switch the tests' `server._get_hyper_process` to `hyper_engine._get_hyper_process`. Code moves byte-identical. Finish with one commit.

## WHERE

- New: `src/tableau_local_mcp/hyper_engine.py`
- Modified: `src/tableau_local_mcp/server.py`, `tests/conftest.py`, `tests/test_server.py`

## WHAT

One contiguous block moves, in source order. It runs from `# Writable temp directory for Hyper engine logs` to the end of `_resolve_hyper_path`:

```python
# Writable temp directory for Hyper engine logs
_hyper_log_dir: Optional[str] = None

def _get_hyper_process() -> HyperProcess: ...   # sets _hyper_log_dir via `global`
def _resolve_hyper_path(filepath: str) -> str: ...
```

Module docstring: `"""Start the Hyper engine and resolve .hyper extracts."""`

## HOW

`hyper_engine.py` imports:

```python
import os
import tempfile
import zipfile
from typing import Optional

from tableauhyperapi import HyperProcess, Telemetry

from tableau_local_mcp.state import _hyper_extract_cache, _hyper_extract_mtime_cache
from tableau_local_mcp.workbook_io import _mtime_ns
```

`server.py`:

- Add `from tableau_local_mcp.hyper_engine import _get_hyper_process, _resolve_hyper_path`.
- Never import `_hyper_log_dir` by name.
- Remove `HyperProcess` and `Telemetry` from the `tableauhyperapi` import. `Connection`, `SqlType` and `TableName` stay.
- Drop `_hyper_extract_cache` and `_hyper_extract_mtime_cache` from the `state` import.
- Keep `_mtime_ns` in the `workbook_io` import, since the save tool uses it.
- Header: `PLW0603` fires only in `_get_hyper_process` today, so expect it to move to `hyper_engine.py` and leave `server.py`. The measurement decides.

Tests (prefix only):

- `tests/conftest.py`: `server._get_hyper_process()` → `hyper_engine._get_hyper_process()`. Import `hyper_engine, state`; `server` is no longer imported.
- `tests/test_server.py`: the three `server._get_hyper_process()` → `hyper_engine._get_hyper_process()`. Import `app, hyper_engine, server, state`.

## ALGORITHM

```
edit tests (prefixes, imports)       -> tests fail: no module hyper_engine
create hyper_engine.py: header, docstring, imports, moved block
server.py: delete block, import the two functions, drop HyperProcess/Telemetry and Hyper cache imports
measure header codes; set hyper_engine.py / trim server.py header (PLW0603)
format, run all done criteria, commit
```

## DATA

- `_get_hyper_process()` → a new `HyperProcess`, used as a context manager. The log dir is created once per process.
- `_resolve_hyper_path(filepath)` → path of the `.hyper` file. For a `.twbx`, the cached extract is reused while the `.twbx` mtime is unchanged.

## TESTS

- Change: `tests/conftest.py`, `tests/test_server.py`
- Slow/integration: no groups are defined. The Hyper tests in `tests/test_server.py`, the `credit_limit_hyper` / `session_credit_hyper` fixtures and the Hyper query in `tests/test_round_trips.py` start a local Hyper process through this module.
