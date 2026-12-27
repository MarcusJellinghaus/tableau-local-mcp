# Step 2: `_write_temp` split, `find_fingerprints` and `strip_fingerprints`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only.
Step 1 is done: `fingerprints.py` and `fingerprint()` in `tests/check_samples.py` exist.
Write the tests first, then the code. One commit: tests, implementation, checks passing.

## WHERE

- Modified: `src/tableau_local_mcp/workbook_io.py`
- New: `tests/test_fingerprint_files.py`

## WHAT

```python
def _write_temp(filepath: str, given: str, tree: etree._ElementTree) -> str:
    """Build the new file for `tree` as a temp file next to `filepath`; return its path.

    Deletes the temp file itself if building it fails. Raises ToolFailure (unreadable source
    archive, content check) or OSError.
    """

def find_fingerprints(path: str | Path) -> list[str]:
    """Names of the fingerprint attributes and manifest entries in a .twb or .twbx, never the values."""

def strip_fingerprints(path: str | Path) -> int:
    """Remove them in place, atomically and without a backup; return how many were removed."""
```

## HOW

- `_write_temp` holds the part of `_save_workbook_to_disk` that runs from reading the source to `shutil.copymode`: `_read_twb_bytes` (inside `_reading_archive(given)`), `workbook_bytes`, `tempfile.mkstemp` in the workbook's folder with the same prefix and suffix, `_write_twbx` or `f.write`, flush, fsync, copymode.
- `_save_workbook_to_disk` keeps everything else, unchanged in behaviour:
  - `tmp = _write_temp(filepath, given, tree)` inside its existing `try`;
  - then `_check_unchanged`, the backup, `os.replace`;
  - the same `except OSError` message and `finally` clean-up.
  - The content check still fails before any temp file exists.
- Path functions:
  - parse with `etree.parse(io.BytesIO(_read_twb_bytes(str(path))), xml_parser())`;
  - no `_check_path`, no cache, no `context`.
- `strip_fingerprints`:
  - checks `os.access(filepath, os.W_OK)` before writing, and otherwise raises `PermissionError(errno.EACCES, "the file is read-only")`;
  - the check exists because on Windows a read-only temp file can't be deleted, and on POSIX `os.replace` would overwrite a read-only file.

## ALGORITHM

```
filepath = str(path); tree = parse(filepath)
removed = remove_fingerprints(tree.getroot())
if not removed: return 0                    # clean file: nothing written
if not os.access(filepath, os.W_OK): raise PermissionError(...)
tmp = _write_temp(filepath, filepath, tree)
try: os.replace(tmp, filepath)  finally: suppress(OSError): os.remove(tmp)
return removed
```

## DATA

- `find_fingerprints` returns `list[str]`.
- `strip_fingerprints` returns `int`.
- Errors propagate: everything in `_UNREADABLE`, `ToolFailure`, `ValueError`, `EOFError`.

## TESTS

`tests/test_fingerprint_files.py`, using the `damage` fixture with `fingerprint(...)` and `write_twb` for a `.twb`:

- `SAMPLE` is clean: `find_fingerprints(SAMPLE) == []`.
- Fingerprinted `.twbx`, plain and prefixed:
  - `find` reports 9 names;
  - `strip` returns 9;
  - afterwards `find` is `[]`, the `.twb` entry parses, and `namelist()` is unchanged.
- Fingerprinted `.twb`: the same, and the line ending of the source is kept.
- Other `_.fcp.*` names in the file survive `strip`.
- `strip` on a clean file returns 0 and leaves the bytes and `st_mtime_ns` unchanged. It runs on a copy of the sample in `tmp_path`, never on `SAMPLE`, so a buggy implementation can't rewrite the tracked `tests/sample_workbooks/basic/demo.twbx`.
- `strip` on a read-only fingerprinted file raises `PermissionError` and leaves no `~*.tmp`.
- `FINGERPRINT_ID` is in no name returned.

The existing `tests/test_save_workbook.py` must still pass unchanged: it covers the split.

Slow or integration tests: none.
