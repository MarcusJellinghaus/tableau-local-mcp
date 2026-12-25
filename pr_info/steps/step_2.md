# Step 2: rebuild the `.twbx` from the source, back up after the build, clean up temp files

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) of issue #49.
Step 1 (extension check) is done. Write the tests below first, check that they fail, then rewrite
the `.twbx` branch of `tableau_save_workbook` so they pass, and update the architecture doc line.
One commit with tests, implementation and doc.

## WHERE

- `src/tableau_local_mcp/tools/workbook.py`: new `_make_backup`, `.twbx` and `.twb` branches of
  `tableau_save_workbook`
- `src/tableau_local_mcp/workbook_io.py`: new `_twb_entry_name`, used by `_resolve_twb_path`
- `tests/test_save_workbook.py`: six more tests
- `docs/architecture/architecture.md`: the `tableau_save_workbook` bullet under "Data flow"

## WHAT

```python
def _make_backup(output: str, enabled: bool) -> str | None:
    """Copy `output` to a timestamped `.bak` next to it; None when disabled or `output` doesn't exist."""
```

Same timestamp format and path as today: `f"{output}.{datetime.now():%Y%m%d_%H%M%S}.bak"`, `shutil.copy2`.

In `workbook_io.py`:

```python
def _twb_entry_name(archive: zipfile.ZipFile) -> str:
    """Return the name of the archive's first .twb entry: the one read and the one a save replaces.

    Raises:
        ValueError: If the archive contains no .twb entry.
    """
```

Body: the first name in `archive.namelist()` ending in `.twb`, else
`ValueError(f"No .twb file found inside {archive.filename}")` — the message `_resolve_twb_path`
raises today. `_resolve_twb_path` calls it instead of its own list comprehension; the save imports
it (`from tableau_local_mcp.workbook_io import ..., _twb_entry_name`).

`tableau_save_workbook` after the cache and mtime checks:

```python
if filepath.endswith(".twbx"):
    tmp_twb = tempfile.mktemp(suffix=".twb")  # noqa: S306  # (keep today's reason comment)
    tmp_twbx = tempfile.mktemp(suffix=".twbx")  # noqa: S306  # (keep today's reason comment)
    try:
        tree.write(tmp_twb, xml_declaration=True, encoding="utf-8", pretty_print=True)
        with zipfile.ZipFile(filepath, "r") as zin, zipfile.ZipFile(tmp_twbx, "w", zipfile.ZIP_DEFLATED) as zout:
            twb_name = _twb_entry_name(zin)
            for item in zin.infolist():
                if item.filename == twb_name:
                    zout.write(tmp_twb, twb_name)
                else:
                    zout.writestr(item, zin.read(item.filename))
        backup_path = _make_backup(output, params.create_backup)
        shutil.move(tmp_twbx, output)
    finally:
        for tmp in (tmp_twb, tmp_twbx):
            with contextlib.suppress(OSError):
                os.remove(tmp)
else:
    backup_path = _make_backup(output, params.create_backup)
    tree.write(output, xml_declaration=True, encoding="utf-8", pretty_print=True)
```

Removed: `source_zip`, `tmp_copy` / `.tmp_save`, the fallback entry name, the old backup block.

## HOW

- New import: `contextlib`.
- Keep `mktemp` + `shutil.move` (#36) and `ZipFile.write` from a file for the `.twb` entry
  (`writestr` with a plain name stores other permissions).
- Comments say why: entries come from `filepath` because the output may be another workbook; the
  backup follows the build so a failed build touches nothing; the `.bak` is kept if the move fails.
- Architecture doc bullet becomes: "`tableau_save_workbook` writes it to disk, after a `.bak` backup
  by default; the output keeps the workbook's extension. For a `.twbx` (a ZIP) it rebuilds the
  archive from the source workbook, replaces the `.twb` entry it read and copies all other entries
  unchanged."

## ALGORITHM

```
write tree -> tmp_twb
build tmp_twbx from filepath: first .twb entry <- tmp_twb, all other entries copied, order kept
backup_path = _make_backup(output) if enabled and output exists
move tmp_twbx -> output
finally: remove tmp_twb, tmp_twbx, ignoring OSError
```

## DATA

Return text unchanged: `Workbook saved to ...` plus `Backup created at ...` when a backup was made.
On failure: `Error saving workbook: <type>: <message>` from the existing `except`; the cache keeps
the edits (only a successful save calls `_forget_workbook`).

## TESTS

Add to `tests/test_save_workbook.py` (each fails before this step):

- `test_twbx_save_over_other_file_keeps_own_entries` — parametrized over the existing output:
  another `.twbx` (entries `other.twb` = `MINIMAL_TWB`, `Image/logo.txt` = `"other logo"`) and plain
  bytes `b"not a zip"`. Write it to `tmp_path / "other.twbx"`, edit `twbx_path`, save there with
  backup on. Assert: `namelist() == ["sales.twb", "Image/logo.txt"]`, logo is `b"keep me"`,
  `_formulas(sales.twb) == ["[Amount] * 2"]`, the only `*.bak` holds the old output bytes.
- `test_twbx_save_keeps_every_twb_entry` — `tmp_path / "multi.twbx"` with `a.twb` and `b.twb`
  (both `MINIMAL_TWB`). Edit, save. Assert `namelist() == ["a.twb", "b.twb"]`, `a.twb` has the
  formula, `b.twb == MINIMAL_TWB.encode()`.
- `test_failed_twbx_save_leaves_no_files` — edit `twbx_path` first (reading extracts into its own
  `mkdtemp` folder), then `monkeypatch.setattr(tempfile, "tempdir", str(temp))` with
  `temp = tmp_path / "temp"` created. Save to `tmp_path / "missing" / "out.twbx"`. Assert the result
  starts with `Error`, `list(temp.iterdir()) == []`, and
  `sorted(p.name for p in tmp_path.iterdir()) == ["sales.twbx", "temp"]`.
- `test_failed_twbx_build_makes_no_backup` — write `b"old"` to `tmp_path / "out.twbx"`, edit
  `twbx_path` first (its extraction uses the real temp folder), then
  `monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "no_such_dir"))` without creating it, so
  writing the temp `.twb` fails. Save to `out.twbx` with backup on. Assert the result starts with
  `Error`, no `*.bak` in `tmp_path`, and `out.twbx` still holds `b"old"`. Fails before the fix: the
  old code backs up the existing output before building.
- `test_twbx_save_without_backup_keeps_users_tmp_save_file` — write `b"mine"` to
  `tmp_path / "sales.twbx.tmp_save"`, edit `twbx_path`, save with `backup=False`; assert the save
  succeeded and the file still holds `b"mine"`.
- `test_failed_twbx_move_keeps_backup`: write `b"old"` to `tmp_path / "out.twbx"`, edit
  `twbx_path` first, then `monkeypatch.setattr(tempfile, "tempdir", str(temp))` with
  `temp = tmp_path / "temp"` created, and `monkeypatch.setattr(workbook.shutil, "move", _raise)`,
  where `_raise` raises `OSError`. Save to `out.twbx` with backup on. Assert the result starts with
  `Error`, the only `*.bak` in `tmp_path` holds `b"old"`, and `list(temp.iterdir()) == []`. This
  fails before the fix because the old code leaves the temp `.twb` and `.twbx` behind when the move
  fails.

Confirm with a scratch probe that `tempfile.mktemp` honours a monkeypatched `tempfile.tempdir`,
and returns a path (no error) when that folder doesn't exist, before relying on it; if it doesn't, write one line to `pr_info/.blocked.txt` and stop.

Existing tests that exercise this step: `tests/test_server.py`, `tests/test_round_trips.py`,
`tests/test_mcp_client.py`. Slow or integration tests: none (no markers are registered).
