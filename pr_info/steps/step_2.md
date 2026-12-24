# Step 2: Save refuses when the workbook changed on disk

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) for issue #19.
Step 1 must already be in place: `_mtime_ns`, `_forget_workbook` and `_workbook_disk_state` exist in
`server.py`. If they don't, write one line to `pr_info/.blocked.txt` and stop. Write the tests first,
then the code. Change only the files listed under WHERE. Don't reformat or rename unrelated code.
`server.py` is over 9,000 lines: never read it whole; use symbol listing, search and line ranges. The
step is done when the project's checks pass. It produces exactly one commit.

## WHERE

- `server.py`: `tableau_save_workbook` (around line 1144).
- `tests/test_server.py`.

## WHAT

`async def tableau_save_workbook(params: SaveWorkbookInput) -> str`: the signature, schema and
docstring are unchanged. Two edits:

1. Right after the existing `if tree is None: return ...` block, and before `output` is computed and
   any backup or write:

   ```python
   if _mtime_ns(filepath) != _workbook_disk_state[filepath][0]:
       _forget_workbook(filepath)
       return (
           f"Error: '{filepath}' changed on disk since it was read, or was removed. "
           "Nothing was written and the in-memory edits were discarded. "
           "Read the workbook again and redo the changes."
       )
   ```

2. Replace the existing two lines under `# Clear cache for this file`
   (`if filepath in _workbook_cache: del _workbook_cache[filepath]`) with `_forget_workbook(filepath)`.
   Keep the comment.

## HOW

- The check always uses `filepath` (the workbook the edits belong to), whatever `output_path` is.
- It runs whether or not there are unsaved edits.
- A missing file gives `_mtime_ns(...) is None`, so the same `!=` covers it.

## ALGORITHM

```
tree = cache.get(filepath); if tree is None: return existing error
if current mtime of filepath != stored mtime (or file gone):
    forget the workbook; return refusal error        # before backup, before any write
... existing backup and write code unchanged ...
forget the workbook; return success text
```

## DATA

- Refusal: a string starting with `"Error:"`. The workbook is no longer in `_workbook_cache` or
  `_workbook_disk_state`, so the next read parses the file again.
- Success: unchanged text. Both dicts lose the entry.

## TESTS

`tests/test_server.py`:

- Extend `test_external_change_with_unsaved_edits(twb_path)` to the whole flow:
  1. `_add_double`;
  2. `changed = _with_profit(twb_path.read_bytes())`; `_external_write(twb_path, changed)`;
  3. list fields → "Double" present, "Profit" absent (already there from step 1);
  4. `_save(twb_path)` starts with "Error";
  5. `twb_path.read_bytes() == changed`;
  6. `list(twb_path.parent.glob("*.bak")) == []`;
  7. list fields → "Profit" present, "Double" absent.
- New `test_save_after_read_only_refuses_on_external_change(twb_path)`: list fields, then the
  external write, then `_save` starts with "Error", the file's bytes equal what was written, and no
  `*.bak` exists.

The existing `test_change_reaches_disk_only_on_save` and `test_twbx_save_keeps_other_archive_entries`
stay green.

Slow or integration tests: none.
