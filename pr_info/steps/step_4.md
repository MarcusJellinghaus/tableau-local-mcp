# Step 4: Save through `twb_writer`; sample workbook tests

> Prompt: Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`)
> with TDD: write and change the tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`: `_save_workbook_to_disk`
- New: `tests/test_sample_workbook.py`
- `tests/test_save_workbook.py`, `tests/test_failed_calls.py`

## WHAT

In `_save_workbook_to_disk`, after the read-only check and before `tempfile.mkstemp`:

```python
data = workbook_bytes(tree, _read_twb_bytes(filepath))
```

Then write `data` (`f.write(data)` for a `.twb`, `_write_twbx(filepath, data, f)` for a `.twbx`)
instead of `tree.write` / `etree.tostring`. A content check failure is a `ValueError` from
`workbook_bytes`. It is raised before any temp file exists and keeps the edits in memory, so the
tool replies `Error: ...`.

## HOW

- `workbook_io` imports `workbook_bytes` from `tableau_local_mcp.twb_writer`.
- The source bytes are read after `_check_unchanged`, so they belong to the file the stamp describes.

## ALGORITHM

```
_check_unchanged; read-only check
data = workbook_bytes(tree, _read_twb_bytes(filepath))
mkstemp → write data (or _write_twbx) → fsync → copymode → _check_unchanged → backup → os.replace
```

## DATA

No change in return values.

## TESTS

New `tests/test_sample_workbook.py`. Copy `tests/sample_workbooks/basic/demo.twbx` into `tmp_path`
first; read the `.twb` entry (`demo.twb`) with `zipfile`.

- `test_sample_round_trip_is_byte_identical`: `workbook_bytes(_parse_workbook(copy), source) == source`.
- `test_adding_a_calculated_field_only_adds_lines`: add a field (pass `datasource_name` if the sample has more than one), save, then `difflib.ndiff` of the `.twb` lines shows no `-` lines and at least one `+` line.
- `test_add_then_remove_is_identical`: add a field, save, remove it with `tableau_remove_calculated_field`, save → the `.twb` entry equals the original bytes.

Precondition: if `test_sample_round_trip_is_byte_identical` fails because the sample holds a
construct the writer cannot write byte for byte without breaking the rules in step 1, write one
line naming the construct to `pr_info/.blocked.txt` and stop.

Changed tests:

- `tests/test_failed_calls.py::test_edit_copy_keeps_root_siblings`: compare `workbook_bytes(tree, source)` of the original and the copy instead of `tree.write` output.
- `tests/test_save_workbook.py::test_failed_save_keeps_original_and_edits`: add trigger `"content"` for `twb_path` and `twbx_path`. It patches `twb_writer.serialize` to change the output (e.g. replace `[Amount] * 2` by `[Amount] * 3`). Expect `Error`, the file unchanged, no `.bak`, no temp file, and the edits still cached.
- Other existing tests that assert lxml's output style (double quotes, `/>`) in saved files are changed to Tableau's style.

Slow or integration tests: none.
