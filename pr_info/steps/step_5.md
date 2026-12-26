# Step 5: A save without changes writes nothing

> Prompt: Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`)
> with TDD: write the tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`: `_save_workbook_to_disk`
- `src/tableau_local_mcp/tools/workbook.py`: `tableau_save_workbook`
- `tests/test_save_workbook.py`

## WHAT

```python
def _save_workbook_to_disk(filepath: str, create_backup: bool) -> tuple[bool, str | None]:
    """... Returns: (written, backup path or None). written is False when the cached tree is unchanged since the read."""
```

## ALGORITHM

```
tree = context.workbooks.get(filepath); None → ValueError as today (edits may have been lost)
_check_unchanged(filepath)                                   # 1. changed on disk
if _tree_hash(tree) == context.disk_state[filepath][1]: return False, None   # 2. nothing changed
read-only check                                              # 3. read-only
... write as today ...; return True, backup
```

The cache entry is kept when nothing was written.

In `tableau_save_workbook`:

```
written, backup_path = _save_workbook_to_disk(...)
if not written: return "No changes since the workbook was read: nothing written, no backup made."
```

## DATA

`tuple[bool, str | None]`. The reply for no changes does not start with `Error`.

## TESTS

`tests/test_save_workbook.py` (parametrized over `twb_path` / `twbx_path`):

- `test_save_without_changes_writes_nothing`: read with a read tool, then save. The reply starts with `No changes`; bytes and `st_mtime_ns` are unchanged; no `.bak`; no temp file.
- `test_save_without_changes_on_read_only_file_is_not_an_error`: read, `chmod` read-only, save → the `No changes` reply.
- `test_save_without_read_is_still_an_error`: save without any read → `Error` (no modifications in memory).
- `test_changed_on_disk_wins_over_no_changes`: read with a read tool, change the file on disk (no edits in memory), then save → the reply is the `changed on disk` error, not `No changes`.

Slow or integration tests: none.
