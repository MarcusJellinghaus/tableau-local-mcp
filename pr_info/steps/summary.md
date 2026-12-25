# Summary: issue #49 — `tableau_save_workbook` saves the wrong data, format and leftovers

## Goal

A save writes the workbook's own content, in the format its extension promises, and a failed
save leaves no temp files behind.

## Bugs fixed

- **Mixed data:** a `.twbx` save took the archive entries from the backup of the *output* file, so
  saving `A.twbx` over an existing `B.twbx` wrote B's extract and images, under B's `.twb` name; a
  non-ZIP output raised `BadZipFile`.
- **Wrong format:** `.twb` → `.twbx` wrote plain XML; `.twbx` → any other extension wrote plain XML
  and dropped extracts and images; `B.TWBX` was written as plain XML.
- **Leftover files:** a failed `.twbx` save left the temp `.twb`/`.twbx` and a `<filepath>.tmp_save`
  copy; a save without backup overwrote, then deleted, a user's own `<filepath>.tmp_save`.
- **Lost workbooks:** an archive with several `.twb` entries kept only one, under the last one's name.

## Design changes

The changes are in `tableau_save_workbook` and a new module-level helper `_make_backup`, both in
`src/tableau_local_mcp/tools/workbook.py`, and in a new helper `_twb_entry_name` in
`src/tableau_local_mcp/workbook_io.py`, which `_resolve_twb_path` then uses.

1. **Extension check first.** Before the cache lookup, before the backup, before any write:
   `os.path.splitext(output)[1].lower()` must equal `os.path.splitext(filepath)[1]` (the
   `filepath` validator already limits that to lowercase `.twb`/`.twbx`). Otherwise the tool returns
   `Error: output_path must end in '<ext>', like the workbook. Nothing was written.` The cache is
   untouched, so the edits stay. The check is in the tool, not a pydantic validator, because tools
   return errors as `Error ...` text.
2. **ZIP-or-XML is chosen from the source alone:** `filepath.endswith(".twbx")`. After the
   extension check this also covers `OUT.TWBX` without any `.lower()` in the branch.
3. **The archive is rebuilt from `filepath` only**, never from the backup or the old output.
   Entries keep their order; the first `.twb` entry, named by the new shared helper
   `_twb_entry_name` in `workbook_io.py` (also used by `_resolve_twb_path`, so the save replaces the
   entry that was read), is replaced under its own name with `ZipFile.write` from the temp file;
   every other entry, other `.twb` entries included, is copied as is.
4. **New order for `.twbx`:** write temp `.twb` → build temp `.twbx` → backup → `shutil.move`. A
   failed build happens before the backup; a failed move keeps the `.bak` (it may be the only good
   copy).
5. **Clean-up in `finally`:** both temp names are taken up front with `tempfile.mktemp` (kept for
   the permissions reason of #36); `finally` removes each with `contextlib.suppress(OSError)`, so
   the original error still reaches the `except`. The `with` blocks have closed both ZIP files by
   then (Windows locks open files). The `.tmp_save` copy is gone.
6. **Backup as a small module-level helper** `_make_backup(output, enabled) -> str | None`, called
   after the build for `.twbx` and before the direct write for `.twb`.
7. The `.twb` path still writes XML straight to `output` (no temp file + move: that could change
   the file's permissions, #36).
8. The `output_path` description gains "Must have the same extension as filepath."
   `tests/tool_snapshot.json` strips descriptions and stays unchanged.

Dropped: the fallback entry name for an archive without a `.twb`. Such an archive can't be in the
cache (reading it raises, and the mtime check catches a later swap); if it ever were,
`_twb_entry_name` raises `ValueError` during the build, which becomes `Error saving workbook: ...`
with nothing written.

Unchanged: saving over the source, saving to a new path, backup off, the refusal when the source
changed or is missing (#19). Left to #12: atomic save (`os.replace`, temp next to the target),
removing `output_path`.

## Files

| File | Change |
|------|--------|
| `src/tableau_local_mcp/tools/workbook.py` | modify `SaveWorkbookInput.output_path` description, `tableau_save_workbook`; add `_make_backup` |
| `src/tableau_local_mcp/workbook_io.py` | add `_twb_entry_name(archive) -> str`; `_resolve_twb_path` uses it |
| `tests/test_save_workbook.py` | new: tests for all four bugs |
| `docs/architecture/architecture.md` | modify the data-flow line about `tableau_save_workbook` |

Not changed: `tests/tool_snapshot.json`, `tests/conftest.py`.

## Steps

1. [step_1.md](./step_1.md) — extension check (wrong-format bug)
2. [step_2.md](./step_2.md) — rebuild `.twbx` from the source, new order, clean-up (mixed data,
   lost workbooks, leftover files)
