# Step 1 — Atomic save in `workbook_io.py`, `output_path` removed

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` exactly: write the tests
> first, then the code, until all project checks pass. One commit. Precondition: the environment
> has `mcp-coder-utils` installed (`tableau_local_mcp.workbook_io` imports it). If no test can start
> because it is missing, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`: new functions (below)
- `src/tableau_local_mcp/tools/workbook.py`: `SaveWorkbookInput`, `tableau_save_workbook`; delete
  `_make_backup`
- `tests/test_save_workbook.py`, `tests/test_project_dir.py`, `tests/tool_snapshot.json`

## WHAT

In `workbook_io.py` (new imports: `contextlib`, `shutil`, `datetime.datetime`; `tempfile`,
`zipfile` and `os` are already there):

```python
def _check_unchanged(filepath: str) -> None:
    """Refuse when the file's stamp differs from the one stored at parse time; forgets the cached edits first.

    Raises:
        ValueError: With today's #19 text (without the leading "Error: ").
    """

def _write_twbx(filepath: str, tree: etree._ElementTree, out: BinaryIO) -> None:
    """Write the .twbx archive into `out`: all entries from `filepath` in order, only the .twb that was read replaced."""

def _make_backup(filepath: str) -> str:
    """Copy `filepath` to a `.bak` next to it that never overwrites an existing file; a partial copy is deleted.

    Returns:
        The backup path.
    """

def _save_workbook_to_disk(filepath: str, create_backup: bool) -> str | None:
    """Write the cached workbook for `filepath` (a key from `_check_path`) atomically to that file.

    Returns:
        The backup path, or None when `create_backup` is False.

    Raises:
        ValueError: No edits in memory, changed on disk, read-only target, or the replace failed;
            the message is the user-facing text.
    """
```

`BinaryIO` comes from `typing`.

## HOW

- `tools/workbook.py`:
  - Remove the `output_path` field from `SaveWorkbookInput`; keep `extra="forbid"`.
  - Delete `_make_backup`, the extension check and the inline write.
  - Import `_save_workbook_to_disk`.
  - Drop the imports that become unused: `contextlib`, `shutil`, `tempfile`, `zipfile`,
    `datetime`, `_file_stamp`, `_forget_workbook`, `_twb_entry_name` and, if unused, `context`.
- Tool body:

  ```python
  try:
      filepath = _check_path(params.filepath)
      backup_path = _save_workbook_to_disk(filepath, params.create_backup)
  except ValueError as e:
      return f"Error: {e}"
  except Exception as e:
      return f"Error saving workbook: {type(e).__name__}: {e}"
  result = f"Workbook saved to `{filepath}`."
  if backup_path: result += f"\nBackup created at `{backup_path}`."
  return result
  ```

- Tool docstring: say the save is atomic (temp file next to the workbook, then replace). Say it
  makes a timestamped `.bak` by default, and that a failed save leaves the file unchanged with the
  edits still in memory. Args: "Contains filepath and create_backup flag." No `output_path`
  anywhere.
- Messages (raised as `ValueError`):
  - no edits: `No modifications found in memory for this workbook. Use a read or modify tool first, then call save.`
  - changed on disk: today's text, unchanged:
    `'{filepath}' changed on disk since it was read, or was removed. Nothing was written and the in-memory edits were discarded. Read the workbook again and redo the changes.`
  - read-only: `'{filepath}' is read-only. Nothing was written and the edits are still in memory; make the file writable and save again.`
  - replace failed: `Could not replace '{filepath}': it may be open in another program or read-only. The workbook is unchanged and the edits are still in memory; close the other program and save again.`

## ALGORITHM

```
tree = context.workbooks.get(filepath) or raise ValueError(no edits)
_check_unchanged(filepath); if not os.access(filepath, os.W_OK): raise ValueError(read-only)
fd, tmp = mkstemp(dir=dirname(filepath), prefix=f"~{basename}.", suffix=".tmp"); backup = None
try: with os.fdopen(fd, "wb") as f: (_write_twbx(filepath, tree, f) if .twbx (lower) else
         tree.write(f, xml_declaration=True, encoding="utf-8", pretty_print=True)); f.flush(); os.fsync(f.fileno())
     shutil.copymode(filepath, tmp); _check_unchanged(filepath); backup = _make_backup(filepath) if create_backup
     try os.replace(tmp, filepath) except OSError: remove backup (suppress OSError); raise ValueError(replace) from e
finally: with suppress(OSError): os.remove(tmp)
_forget_workbook(filepath); return backup
```

- `_write_twbx`: open `TemporaryDirectory(ignore_cleanup_errors=True)`, write the tree to
  `<dir>/workbook.twb` (same `write` arguments). Then
  `with ZipFile(filepath) as zin, ZipFile(out, "w", ZIP_DEFLATED) as zout`: for each `zin.infolist()`
  entry, `zout.write(tmp_twb, twb_name)` if its name is `_twb_entry_name(zin)`, else
  `zout.writestr(item, zin.read(item.filename))`.
- `_make_backup`: `stamp = f"{datetime.now():%Y%m%d_%H%M%S}"`; `backup = f"{filepath}.{stamp}.bak"`;
  while it exists, `f"{filepath}.{stamp}_{n}.bak"` with n = 1, 2, …. Then `shutil.copy2`; on
  `OSError`, remove `backup` (suppress `OSError`) and re-raise.
- Comments in the code state the why, once each:
  - the read-only check comes first (Windows can't delete a read-only temp file; POSIX would replace
    a read-only `.twb`);
  - the temp file must be in the same folder (`os.replace` doesn't work across drives);
  - `"wb"` is needed for `fsync` on Windows;
  - close before replace and before clean-up (WinError 32).

## DATA

- `_save_workbook_to_disk` → backup path `str` or `None`.
- Cache after the call:
  - success, or a failed disk check: no entry for `filepath`;
  - any other failure: entry unchanged.
- The `SaveWorkbookInput` schema has the fields `filepath` and `create_backup` only.

## TESTS (written first)

`tests/test_save_workbook.py`:

- Helpers:
  - `_save(path, backup=True)` without `output_path`;
  - `_add_field(path, name, formula)`;
  - `_cached_formulas(path)`: the formulas in `state.context.workbooks[_check_path(str(path))]`;
  - `_disk_formulas(path)`: reads the `.twb`, or the `.twbx`'s `sales.twb` entry;
  - a `workbook_path` fixture parametrized over `twb_path` / `twbx_path`.
- Remove:
  - `test_save_refuses_other_extension`;
  - `test_save_refuses_other_extension_keeps_existing_output`;
  - `test_twbx_saved_to_upper_case_extension_is_a_zip`;
  - `test_twbx_save_over_other_file_keeps_own_entries`;
  - helpers `_extension_error`, `_other_twbx_bytes`.
- Keep: `test_twbx_save_keeps_every_twb_entry`, `test_twbx_save_without_backup_keeps_users_tmp_save_file`.
- `test_failed_save_keeps_original_and_edits`, which replaces `test_failed_twbx_save_leaves_no_files`
  and `test_failed_twbx_build_makes_no_backup`. Parametrized triggers:
  - `fsync` (both formats): `os.fsync` raises `OSError`;
  - `build` (`.twbx` only): `tempfile.tempdir` set to the missing folder `tmp_path / "no_such_dir"`;
  - `backup` (both): `shutil.copy2` writes `b"partial"` to the destination, then raises `OSError`.

  For `fsync` and `backup`, `tempfile.tempdir` points to an existing empty `tmp_path / "temp"`.
  Setup order, as in the current tests: call `_add_field` first, then set `tempfile.tempdir`;
  otherwise the `.twbx` extraction folder from `tempfile.mkdtemp` lands in `temp`.
  Assert:
  - the reply starts with `Error`;
  - the original bytes are unchanged;
  - no `*.bak`;
  - `tmp_path` holds only the workbook (and `temp`, which is empty);
  - `_cached_formulas == ["[Amount] * 2"]`.
- `test_failed_replace_deletes_only_its_own_backup`, which replaces
  `test_failed_twbx_move_keeps_backup`. Both formats.
  - Setup: an earlier backup `f"{name}.20000101_000000.bak"` holding `b"earlier"`; `os.replace`
    patched to raise `PermissionError(13, "Access is denied")`.
  - After the failed save:
    - the reply starts with `Error` and contains "another program" and "read-only";
    - the original bytes are unchanged;
    - the `*.bak` files are only the earlier one, bytes intact;
    - no temp file; edits kept.
  - Then `monkeypatch.undo()`: the save starts with `Workbook saved` and `_disk_formulas` shows the edit.
- `test_second_disk_check_refuses_change`: `shutil.copymode` patched to call the real one, then
  append `b" "` to the workbook. Assert:
  - the reply contains "changed on disk";
  - the file holds the changed bytes;
  - no `*.bak`, no temp file;
  - `_check_path(...)` not in `state.context.workbooks`.
- `test_read_only_target_is_refused` (both formats): `os.chmod(path, stat.S_IREAD)`, restored in
  `finally`. Assert:
  - the reply starts with `Error` and contains "read-only";
  - the bytes are unchanged;
  - no `*.bak`, no temp file;
  - edits kept.
- `test_two_saves_within_one_second_keep_both_backups`: `workbook_io.datetime` patched to a
  `datetime` subclass whose `now()` returns `2026-01-02 03:04:05`.
  - Run: add `Double`, save; add `Triple`, save.
  - Assert:
    - `sales.twb.20260102_030405.bak` holds the original bytes;
    - `sales.twb.20260102_030405_1.bak` holds the bytes after the first save.
- `test_file_mode_is_kept` (skip on `win32`, both formats): `chmod 0o640`, edit, save,
  `stat.S_IMODE(...) == 0o640`.
- `test_output_path_is_rejected`: `SaveWorkbookInput.model_validate({"filepath": "sales.twb", "output_path": "other.twb"})`
  raises `pydantic.ValidationError`.

`tests/test_project_dir.py`:

- `_save(path)` calls `SaveWorkbookInput(filepath=path)`.
- Delete `test_save_to_outside_output_is_refused_before_backup`.
- In `test_windows_letter_case`, after the successful save:
  - `zipfile.is_zipfile(tmp_path / "Sales.TWBX")`;
  - its `sales.twb` entry has the formula `[Amount] * 2`.

`tests/tool_snapshot.json`: remove the `output_path` property of `tableau_save_workbook`, or
regenerate with `UPDATE_TOOL_SNAPSHOT=1` and keep only that change.

Existing tests that must keep passing unchanged:
- `tests/test_server.py`: external change, removed file, change reaches disk only on save,
  `.twbx` keeps entries;
- `tests/test_round_trips.py`: exactly one `.bak`.

Slow / integration tests exercising this step: `tests/test_mcp_client.py`
(`test_write_and_save_through_client`). The project defines no markers; the full suite runs.

Before committing, check with a scratch probe that `tree.write` into an `os.fdopen(fd, "wb")` file
and `ZipFile(fileobj, "w")` leave the file object open for `flush`/`fsync`. Delete the probe file
afterwards.
