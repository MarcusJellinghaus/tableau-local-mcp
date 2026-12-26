# Step 3: Rebuild `.twbx` archives with the source entries' metadata and comment

> Prompt: Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`)
> with TDD: write and change the tests first, then the code. One commit.

The `.twb` bytes still come from lxml in this step; step 4 switches them to `twb_writer`.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`: `_write_twbx`, and its call in `_save_workbook_to_disk`
- `tests/test_save_workbook.py`

## WHAT

```python
def _write_twbx(filepath: str, twb_data: bytes, out: BinaryIO) -> None:
    """Write the .twbx archive into `out`: all entries of `filepath` in order, with their metadata and the archive comment; only the .twb that was read gets `twb_data`."""
```

In `_save_workbook_to_disk`, for now:
`_write_twbx(filepath, etree.tostring(tree, xml_declaration=True, encoding="utf-8", pretty_print=True), f)`.

## ALGORITHM

```
with ZipFile(filepath) as zin, ZipFile(out, "w") as zout:
    zout.comment = zin.comment
    twb_name = _twb_entry_name(zin)
    for item in zin.infolist():
        data = twb_data if item.filename == twb_name else zin.read(item)
        zout.writestr(copy.copy(item), data)   # writestr changes the ZipInfo it gets
```

The `TemporaryDirectory` and `ZipFile.write` go. Each copied `ZipInfo` keeps the entry's `date_time`,
`compress_type`, `external_attr`, `extra` and comment, so the same content gives the same bytes.

## DATA

No change in return values.

## TESTS

`tests/test_save_workbook.py`:

- New `test_twbx_save_keeps_entry_metadata_and_comment`:
  - Build a `.twbx` with fixed `ZipInfo`s: `sales.twb` DEFLATED with `date_time=(2020, 1, 2, 3, 4, 6)` and a set `external_attr`; a second entry STORED; an archive comment.
  - Add a field and save.
  - Per entry: name order, `date_time`, `compress_type`, `external_attr` and entry comment are equal to the source. The archive comment is equal too.
- New `test_same_content_gives_same_twbx_bytes`: two copies of one `.twbx` (different file names in `tmp_path`), the same edit on each, both saved → equal bytes. Before the second save, monkeypatch `time.localtime` to shift the time it is given by one hour: `zipfile` derives a written file's `date_time` from it, so today's code (`ZipFile.write` of a fresh temp file) stamps the two `.twb` entries differently and the test fails; copied `ZipInfo`s are not affected.
- `test_failed_save_keeps_original_and_edits`:
  - The save no longer uses a temp folder. Drop the `tempfile.tempdir` set-up, the `"temp"` entry in `expected`, the `temp` folder assertion, and the stale comment about extracting.
  - The "build" trigger now patches `zipfile.ZipFile.writestr` to raise `OSError`.
- `test_twbx_save_keeps_every_twb_entry` must still pass unchanged.

Slow or integration tests: none.
