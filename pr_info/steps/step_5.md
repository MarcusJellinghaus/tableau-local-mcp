# Step 5: Discard unsaved edits (`discard_edits` on `tableau_save_workbook`)

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then issue #216 (section "4. Discard unsaved
edits" and its table under "Decisions from the analysis"). Implement this step only, test
first: write the tests, see them fail, then implement. Finish with all project checks passing
and one commit.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`: `_discard_edits`
- `src/tableau_local_mcp/tools/workbook.py`: input, branch, shorter docstring
- New test file `tests/tools/test_save_discard.py`
- `tests/tool_snapshot.json`, `tests/description_snapshot.json`, `tests/reply_snapshot.json`
  (if a save reply is in it)
- `README.md` (line of `tableau_save_workbook`, "Save workflow" bullet),
  `tests/LLM_TEST_PLAN.md` (new SAVE case), `docs/architecture/architecture.md` (data flow:
  one bullet on discarding)

## WHAT

```python
# workbook_io.py
def _discard_edits(filepath: str) -> bool:
    """Drop the cached tree of a workbook and tell whether it held unsaved edits.

    The file is never read or checked, so a changed or removed file is discarded too.
    """
```

- `SaveWorkbookInput.discard_edits: bool = Field(default=False, description=…)`, about 120
  characters, e.g. "True: drop all edits since the last save instead of saving; the file is
  not touched and create_backup is ignored."
- Docstring of `tableau_save_workbook`: shorter free text. Keep, word for word, the sentence
  "If the file was changed or removed on disk since it was read, the save is refused and the
  edits are discarded." (`test_save_description_names_changed_or_removed_file`). Keep: atomic
  write, `.bak` by default, nothing written without changes, fingerprint removed. Drop the
  details of the XML style and the `.twbx` entries from the description (they stay in
  `docs/architecture/architecture.md` and the README).

## HOW

At the start of `tableau_save_workbook`, after `filepath = _check_path(params.filepath)`:

```python
if params.discard_edits:
    if _discard_edits(filepath):
        return _reply("Discarded all edits since the last save.")
    return "No unsaved edits."
```

`_discard_edits` takes the key from `_check_path`, as `_forget_workbook` needs it.

## ALGORITHM

```
cached = context.workbooks.get(filepath)
edited = cached is not None and _tree_hash(cached) != context.disk_state[filepath][1]
_forget_workbook(filepath)
return edited
```

## DATA

- `Discarded all edits since the last save.` / `No unsaved edits.` (not an error)
- After the call the cache has no entry for the path; the next tool call reads the file.

## TESTS

`tests/tools/test_save_discard.py`:

- edit (e.g. add a calculated field), then `discard_edits=True` → reply "Discarded…"; the
  file's bytes and mtime are unchanged; no `.bak` exists; the next read (a listing tool) shows
  the file's state without the edit.
- `discard_edits=True` with `create_backup=True` → still no `.bak`.
- nothing cached, or cached without edits → "No unsaved edits."
- the file changed on disk (rewritten) or removed after an edit → discarded anyway, no error.
- `discard_edits=False` (default) → the save works as before (existing save tests pass).
- the save description still contains the sentence the existing test checks.

`tests/LLM_TEST_PLAN.md`: new case in the SAVE table, e.g. SAVE-08: "Add a field Tax as 19 %
of Amount to demo.twbx. Then: forget that, throw the change away." Check: the file is
unchanged, no `.bak`, the reply says the edits are gone; a following read shows no Tax.
Add SAVE-08 to the tool table row of `tableau_save_workbook`.

Update the snapshots; check the tool list stays under `TOOL_LIST_LIMIT`.

Slow or integration tests: none.
