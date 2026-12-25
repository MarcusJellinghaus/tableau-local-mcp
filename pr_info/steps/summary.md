# Summary — #70 `tableau_save_workbook`: save atomically and remove `output_path`

Part of epic #12 (Phase 2: Safety). Goal: after a save the workbook is either the complete old
version or the complete new one, and a save can only write the file that was read.

## Architectural / design changes

- **One save function in the core.** The whole save flow moves out of the tool into one function
  in `workbook_io.py`, `_save_workbook_to_disk(filepath, create_backup) -> str | None`, backup
  included. The name is clearly different from `_store_workbook` (which only updates the cache).
  The tool `tableau_save_workbook` only resolves the path (`_check_path`), calls it and formats the
  reply.
- **Atomic replace instead of writing in place.** Same flow for `.twb` and `.twbx`:
  1. disk check (`_file_stamp` against `context.disk_state`; mismatch → forget edits, refuse)
  2. refuse a read-only target (`os.access(path, os.W_OK)`)
  3. build the complete temp file with `tempfile.mkstemp` in the workbook's folder
  4. flush + `os.fsync`, then close
  5. `shutil.copymode(original, temp)`
  6. disk check again
  7. backup (optional)
  8. `os.replace(temp, original)` on #69's resolved path
  9. only then `_forget_workbook`

  The temp file is removed in `finally`. `tempfile.mktemp` and its `noqa: S306` comments are gone.
- **`.twbx` build:** the archive is written into the open temp file. Entries come from the source
  workbook (closed before the replace). Only the `.twb` that was read is replaced, and it is added
  with `ZipFile.write` from a file in a `tempfile.TemporaryDirectory(ignore_cleanup_errors=True)`,
  as today, so the entry keeps its permissions (#36, #49). The `.twbx` decision ignores letter case.
- **Backups:** `name.<YYYYmmdd_HHMMSS>.bak`. If that name is taken, `_1`, `_2`, … is added, so an
  existing `.bak` is never overwritten. A backup that fails halfway is deleted. A failed replace
  deletes the backup made by the same call, and no other.
- **Which failures drop the edits:** only a failed disk check (first or second). A read-only
  target, a failed build, a failed backup and a failed replace keep the edits in memory, so the save
  can be repeated.
- **Error routing, no new exception class:** the save function raises `ValueError` with the full
  user text for its refusals (no edits in memory, changed on disk, read-only, replace failed). The
  tool returns `f"Error: {e}"` for `ValueError` and keeps the generic
  `Error saving workbook: <Type>: <msg>` for everything else. #19's "changed on disk" wording stays
  exactly as it is.
- **`output_path` removed** from `SaveWorkbookInput`. `extra="forbid"` turns a call that still
  passes it into a validation error. Everything that only existed for it goes too: its field
  description, the extension check from #49, the "does the output exist" test in the backup helper,
  its docstring mentions, #69's outside-output test.
- **Accepted behaviour changes:**
  - a save can fail while another program has the file open (Windows);
  - a folder where files can't be created can no longer be saved into;
  - on POSIX only the mode is kept, not owner, group or hard links;
  - on Windows an explicit per-file ACL is replaced by the folder's inherited one;
  - a private `.twbx` on POSIX stays private.

  The README documents only the two Windows ones (step 2): a workbook open elsewhere, and file
  permissions.

## Files

| Path | Change |
|---|---|
| `src/tableau_local_mcp/workbook_io.py` | modify: add `_save_workbook_to_disk` and private helpers `_check_unchanged`, `_write_twbx`, `_make_backup` |
| `src/tableau_local_mcp/tools/workbook.py` | modify: drop `output_path`, `_make_backup` and the inline save; tool calls `_save_workbook_to_disk`; drop unused imports |
| `tests/test_save_workbook.py` | modify: remove the `output_path` tests, rewrite the failure tests, add the new ones |
| `tests/test_project_dir.py` | modify: `_save` without `output_path`; remove `test_save_to_outside_output_is_refused_before_backup`; ZIP check in `test_windows_letter_case` |
| `tests/tool_snapshot.json` | modify: `output_path` removed from `tableau_save_workbook` |
| `README.md` | modify: "Save with automatic backup", "Backup Safety", "Save workflow", "Backup by default"; Windows notes |
| `docs/architecture/architecture.md` | modify: "Data flow" describes the atomic save; extension note dropped |

No new modules, packages or dependencies. The import direction is unchanged
(`tools` → `workbook_io` → `state`).

## Steps

1. `step_1.md`: atomic save in `workbook_io.py`, `output_path` removed, tests (one commit).
2. `step_2.md`: README and architecture doc (one commit).

Removing `output_path` and the atomic save are in one step on purpose. Both rewrite the same
function and the same failure tests; split, those tests would be rewritten twice.
