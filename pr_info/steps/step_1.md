# Step 1: Reads see external changes

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) for issue #19.
Write the tests first, then the code. Change only the files listed under WHERE. Don't reformat or
rename unrelated code, and don't touch the 65 lines that write the tree back into `_workbook_cache`.
`server.py` is over 9,000 lines: never read it whole; use symbol listing, search and line ranges. The
step is done when the project's checks pass. It produces exactly one commit.

## WHERE

- `server.py`: imports (around lines 52-66), cache block (around lines 495-503) and `_parse_workbook`
  (around line 574).
- `tests/conftest.py`: the `clear_workbook_cache` fixture.
- `tests/test_server.py`: new helpers and tests.

## WHAT

In `server.py`:

```python
import hashlib  # alphabetically between the existing `import copy` and `import itertools` lines

# Disk state of each cached workbook when it was parsed: (st_mtime_ns of the
# original .twb/.twbx path, sha256 of the parsed tree). Same keys as _workbook_cache.
_workbook_disk_state: dict[str, tuple[int, bytes]] = {}

def _mtime_ns(path: str) -> Optional[int]:
    """Return the file's st_mtime_ns, or None if it does not exist."""

def _tree_hash(tree: etree._ElementTree) -> bytes:
    """Hash the tree, the same way at parse time and when checking for unsaved edits."""
    # hashlib.sha256(etree.tostring(tree)).digest()

def _forget_workbook(filepath: str) -> None:
    """Drop a workbook from the cache, together with its disk state."""
    # _workbook_cache.pop(filepath, None); _workbook_disk_state.pop(filepath, None)

def _parse_workbook(filepath: str) -> etree._ElementTree:  # signature unchanged
```

- Place `_workbook_disk_state` right after `_workbook_cache`.
- Place the three helpers right before `_parse_workbook`.
- Extend the `_parse_workbook` docstring by one or two sentences on when the cached tree is reused.

## HOW

- `_mtime_ns` uses `os.stat(path).st_mtime_ns` and catches `FileNotFoundError` to return `None`.
- `_parse_workbook` keeps its `os.path.expanduser` key and `_resolve_twb_path` call. The mtime is taken
  from the original path (`.twb`/`.twbx`), never from the temp `.twb` extracted from a `.twbx`.
- `_forget_workbook` is also used by step 2.

## ALGORITHM (`_parse_workbook`)

```
filepath = expanduser(filepath); mtime = _mtime_ns(filepath)        # stat before parsing
if filepath in _workbook_cache:
    cached = _workbook_cache[filepath]; stored_mtime, stored_hash = _workbook_disk_state[filepath]
    if mtime == stored_mtime or _tree_hash(cached) != stored_hash: return cached   # hash only if mtime changed
    if mtime is None: _forget_workbook(filepath)
if mtime is None: raise FileNotFoundError(f"File not found: {filepath}")
tree = etree.parse(twb_path, parser)                                  # local first; failure keeps the old entry
_workbook_cache[filepath] = tree; _workbook_disk_state[filepath] = (mtime, _tree_hash(tree)); return tree
```

## DATA

- `_workbook_disk_state[key] = (mtime_ns: int, sha256_digest: bytes)`.
- `_parse_workbook` returns an `etree._ElementTree` as before. A missing file raises
  `FileNotFoundError("File not found: <path>")`, the same message `_resolve_twb_path` gives.

## TESTS

`tests/conftest.py`: `clear_workbook_cache` clears `server._workbook_disk_state` before and after
each test, next to `_workbook_cache`. Update its docstring to say "caches".

`tests/test_server.py`, new module-level items (`import os` added):

```python
PROFIT_COLUMN = b"<column caption='Profit' datatype='real' name='[Profit]' role='measure' type='quantitative' />"

def _external_write(path: Path, data: bytes) -> None:
    """Replace the file as another program would, with an mtime clearly later than before."""
    # old = path.stat(); path.write_bytes(data)
    # os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns + 1_000_000_000))

def _with_profit(xml: bytes) -> bytes:
    # xml.replace(b"</datasource>", PROFIT_COLUMN + b"</datasource>")

def _list_fields(path: Path) -> str:
    # asyncio.run(server.tableau_list_fields(server.DatasourceSelector(filepath=str(path))))
```

New tests:

- `test_read_sees_external_change(twb_path)`: list fields ("Profit" absent), then
  `_external_write(twb_path, _with_profit(twb_path.read_bytes()))`, then list fields again: "Profit"
  is present.
- `test_external_change_with_unsaved_edits(twb_path)`: `_add_double`, then the external write, then
  list fields: "Double" is present and "Profit" is absent (the in-memory edit is kept). Step 2 extends
  this test.
- `test_read_after_file_removed_reports_not_found(twb_path)`: list fields, `twb_path.unlink()`, then
  list fields again: the result starts with "Error" and contains "File not found", and
  `str(twb_path)` is no longer in `server._workbook_cache`.

The existing tests stay green.

Slow or integration tests: none.
