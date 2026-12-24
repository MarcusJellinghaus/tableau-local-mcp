# Summary: Don't overwrite a workbook that changed on disk (#19)

## Problem

Parsed workbooks stay in `_workbook_cache` until they are saved. If the file changes on disk in the
meantime (e.g. in Tableau Desktop), reads show the old content and the next save overwrites the
change, even after a plain read. The Hyper extract of a `.twbx` (`_hyper_extract_cache`) has the same
problem: after the `.twbx` changes, the Hyper tools keep using the old extract.

## Design changes

Every cache entry now remembers the state of the file on disk when it was loaded, and is checked
against the file's current modification time (`st_mtime_ns`, compared with `!=`).

- **Workbook disk state.** `_workbook_disk_state: dict[str, tuple[int, bytes]]` sits next to
  `_workbook_cache` and uses the same keys. It holds `(mtime_ns of the original .twb/.twbx path,
  sha256 of etree.tostring(tree))`, both taken at parse time. Invariant: every key in
  `_workbook_cache` has an entry here. The two are always stored and dropped together.
- **Unsaved edits** are detected by comparing the tree hash with the stored one. The hash is computed
  only when the mtime has changed. The 65 lines that write the tree back into `_workbook_cache` stay
  untouched: they store the same object, which was changed in place.
- **`_parse_workbook`** stats the file before parsing:
  - same mtime → cached tree;
  - mtime changed, no unsaved edits → parse again;
  - mtime changed, unsaved edits → cached tree (the save will refuse);
  - file gone, no unsaved edits → drop the entry and raise the usual `File not found` error;
  - file gone, unsaved edits → cached tree (the save will refuse).

  A re-parse goes into a local variable. The cache is replaced only after it succeeded.
- **`tableau_save_workbook`** checks the mtime of `filepath`, the workbook the edits belong to (not
  `output_path`), before the backup and before any write. If it changed or the file is gone, the save
  refuses, drops the cache entry and returns an error saying the edits were discarded. A successful
  save drops the cache entry and its disk state.
- **Hyper extract.** `_hyper_extract_mtime_cache: dict[str, int]` sits next to `_hyper_extract_cache`.
  `_resolve_hyper_path` extracts again when the `.twbx` mtime differs. All three Hyper tools go through
  it. The old temp folder is left as it is.
- **Helpers** (module level in `server.py`, next to the caches):
  - `_mtime_ns(path) -> Optional[int]`: `None` when the file is gone, so `!=` covers both "changed"
    and "gone".
  - `_tree_hash(tree) -> bytes`: the same hashing at parse time and at compare time.
  - `_forget_workbook(filepath) -> None`: drops a workbook from both dicts.
- No tool schema changes, no new dependencies, no Python 3.11+ APIs.

## Files

| File | Change |
|------|--------|
| `server.py` | `import hashlib`. New dicts `_workbook_disk_state` and `_hyper_extract_mtime_cache`. Helpers `_mtime_ns`, `_tree_hash` and `_forget_workbook`. Changes to `_parse_workbook`, `tableau_save_workbook` and `_resolve_hyper_path`. |
| `tests/conftest.py` | `clear_workbook_cache` also clears `_workbook_disk_state`, `_hyper_extract_cache` and `_hyper_extract_mtime_cache`. |
| `tests/test_server.py` | Helpers `_external_write` and `_list_fields`, plus the new tests. |

No new files or folders besides `pr_info/steps/`.

## Steps

1. Reads see external changes: workbook disk state and `_parse_workbook`.
2. Save refuses when the workbook changed on disk.
3. Hyper tools see a changed `.twbx` extract.

## Constraints (upstream pull request)

- Change only `server.py`. The tests in `tests/` exist only in this fork.
- No reformatting, renaming or other cleanup of unrelated code.
- Don't mention mcp-coder in code or comments.
- Keep Python 3.10 support.
- Tests set mtimes explicitly with `os.utime(path, ns=...)` (+1 s), never with sleeps.
