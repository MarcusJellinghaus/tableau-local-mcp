# Step 2: Read the `.twb` of a `.twbx` straight from the zip

> Prompt: Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`)
> with TDD: change the tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`
- `tests/test_project_dir.py` (one test removed, one new)

## WHAT

```python
def _read_twb_bytes(filepath: str) -> bytes:
    """The XML bytes of a .twb, or of the first .twb entry of a .twbx (any letter case of the extension).

    Raises:
        ValueError: If a .twbx has no .twb entry (from `_twb_entry_name`).
    """
```

- Remove `_resolve_twb_path` and the `tempfile.mkdtemp(prefix="tableau_mcp_")` call.
- `_parse_workbook` parses `etree.parse(io.BytesIO(_read_twb_bytes(filepath)), xml_parser())`. `xml_parser` is imported from `twb_writer` and replaces the inline `XMLParser`.

## HOW

- `workbook_io` imports `xml_parser` from `tableau_local_mcp.twb_writer`.
- Step 4 reuses `_read_twb_bytes` to get the source bytes for the line ending.

## ALGORITHM

```
if filepath.lower().endswith(".twbx"):
    with zipfile.ZipFile(filepath) as z: return z.read(_twb_entry_name(z))
with open(filepath, "rb") as f: return f.read()
```

## DATA

`bytes`. The cache and `disk_state` are unchanged.

## TESTS

- `tests/test_project_dir.py`: delete `test_resolve_twb_path_keeps_crafted_entry_inside` and drop the `_resolve_twb_path` import. Nothing is extracted any more, so the risk it guarded is gone. `_crafted_archive` stays for the Hyper test.
- `tests/test_project_dir.py`, in place of the deleted test: new `test_reading_twbx_leaves_no_temp_folder`. Point `tempfile.tempdir` at an empty `tmp_path / "temp"`, parse `twbx_path` with a read tool, and assert the folder is still empty.
- Leave the "build" trigger of `test_failed_save_keeps_original_and_edits` for step 3; it still works here.

Slow or integration tests: none.
