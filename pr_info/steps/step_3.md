# Step 3 — workbook I/O → `workbook_io.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (shared rules, done criteria) and this file. Implement step 3 only: move `_resolve_twb_path`, `_mtime_ns`, `_tree_hash`, `_forget_workbook` and `_parse_workbook` from `src/tableau_local_mcp/server.py` to the new `src/tableau_local_mcp/workbook_io.py`. Code moves byte-identical. No test changes. Finish with one commit.

## WHERE

- New: `src/tableau_local_mcp/workbook_io.py`
- Modified: `src/tableau_local_mcp/server.py`

## WHAT

One contiguous block moves, in source order. It runs from `def _resolve_twb_path` to the end of `_parse_workbook`, just before `def _find_datasource`:

```python
def _resolve_twb_path(filepath: str) -> tuple[str, Optional[str]]: ...
def _mtime_ns(path: str) -> Optional[int]: ...
def _tree_hash(tree: etree._ElementTree) -> bytes: ...
def _forget_workbook(filepath: str) -> None: ...
def _parse_workbook(filepath: str) -> etree._ElementTree: ...
```

Module docstring: `"""Locate, parse and cache Tableau workbooks (.twb/.twbx)."""`

## HOW

`workbook_io.py` imports:

```python
import hashlib
import os
import tempfile
import zipfile
from typing import Optional

from lxml import etree

from tableau_local_mcp.state import _workbook_cache, _workbook_disk_state
```

`server.py`:

- Remove `import hashlib`.
- Add `from tableau_local_mcp.workbook_io import ...` with exactly the moved names `server.py` still references. Expected: `_forget_workbook`, `_mtime_ns`, `_parse_workbook`, plus `_resolve_twb_path` / `_tree_hash` if a search shows they are still used.
- `_resolve_hyper_path` (still in `server.py`) keeps using `_mtime_ns` through this import.
- Keep the `state` import of all four caches: the save tool uses the workbook caches and `_resolve_hyper_path` uses the Hyper caches.
- Remove any other import the F401 measurement shows as newly unused.

## ALGORITHM

```
create workbook_io.py: header, docstring, imports, moved block
server.py: delete block, import still-used names from workbook_io, drop hashlib
measure header codes; set workbook_io.py / trim server.py header
format, run all done criteria, commit
```

## DATA

- `_resolve_twb_path` → `(twb_path, original_twbx_path or None)`
- `_mtime_ns` → `int | None`
- `_tree_hash` → sha256 digest `bytes`
- `_parse_workbook` → cached or freshly parsed `etree._ElementTree`

## TESTS

- Change: none. The existing parse, cache, reload and save tests in `tests/test_server.py` and `tests/test_round_trips.py` guard the move.
- Slow/integration: none
