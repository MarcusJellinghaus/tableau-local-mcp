# Step 3: `tableau_save_workbook` strips the fingerprint

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) only.
Steps 1 and 2 are done: `fingerprints.py` and `_write_temp` exist.
Write the tests first, then the code. One commit: tests, implementation, checks passing.

## WHERE

- Modified: `src/tableau_local_mcp/workbook_io.py` (`_save_workbook_to_disk`)
- Modified: `src/tableau_local_mcp/tools/workbook.py` (`tableau_save_workbook`)
- Modified: `tests/description_snapshot.json` (regenerate)
- Modified, only if needed: `tests/test_mcp_client.py` (`TOOL_LIST_LIMIT`)
- New: `tests/test_save_fingerprint.py`

## WHAT

```python
def _save_workbook_to_disk(
    filepath: str, create_backup: bool, given: str
) -> tuple[bool, str | None, int]:
    """... Returns (written, backup path, fingerprint entries removed)."""
```

## HOW

- In `_save_workbook_to_disk`, after the read-only check:
  - `stripped = copy.deepcopy(tree)` and `removed = remove_fingerprints(stripped.getroot())`;
  - pass `stripped` to `_write_temp`;
  - the "nothing changed" check stays before this: it compares the cached tree, so a save without edits returns `(False, None, 0)` and writes nothing.
  - The cached tree is never changed, so a failed save keeps the fingerprint in memory.
- Update the `Returns:` section of the docstring.
- `tableau_save_workbook`:
  - unpack the 3-tuple;
  - build the reply with `_reply("Workbook saved.", backup note, "Tableau's fingerprint was removed." if removed else "")`;
  - add one sentence to the free text of the docstring: "A save that writes also removes Tableau's device and author fingerprint.";
  - mention the note in `Returns:`.
- Regenerate the snapshots with env var `UPDATE_TOOL_SNAPSHOT=1` (`tests/test_tool_snapshot.py`), review the diff, then rerun without it.
- If the tool-list size test in `tests/test_mcp_client.py` fails, raise `TOOL_LIST_LIMIT` by the added text, rounded up to the next 100. `EXPECTED_TOOL_COUNT` stays.

## ALGORITHM

```
tree = cached; _check_unchanged
if hash unchanged: return False, None, 0
read-only check
stripped = deepcopy(tree); removed = remove_fingerprints(stripped.getroot())
tmp = _write_temp(filepath, given, stripped); check again; backup; os.replace
return True, backup, removed
```

## DATA

- `_save_workbook_to_disk` returns `tuple[bool, str | None, int]`.
- The reply gets one extra sentence when `removed > 0`. It never holds ID values.

## TESTS

`tests/test_save_fingerprint.py`: the `damage` fixture with `fingerprint()` writes `copy.twbx` into the project folder. Edit the copy through a modifying tool, e.g. `tableau_add_calculated_field`, as in `tests/test_save_workbook.py`.

- **Save with edits:** `find_fingerprints` is `[]` afterwards, the edit is in the file, the reply names the removal, and `FINGERPRINT_ID` is not in the reply.
- **Save without edits** (read only, then save): "No changes" reply; file bytes and `st_mtime_ns` unchanged, fingerprint still in the file.
- **Failed save** (after the edit, monkeypatch `os.replace` in `tableau_local_mcp.workbook_io` to raise `OSError`, so the save fails after `_write_temp`): `ToolFailure`; the cached tree (`state.context.workbooks[_check_path(...)]`) still has all 9 fingerprint names, and the edit is still in it.
- **Save of a clean workbook:** the reply has no fingerprint note.

Slow or integration tests: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
