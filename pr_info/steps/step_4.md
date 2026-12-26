# Step 4: Reading and saving workbooks

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`):
make path checks, workbook reading and saving raise `ToolFailure`, with one conversion
point for unreadable files and one for save errors, and convert `tools/workbook.py`
following the routine in the summary. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`
- `src/tableau_local_mcp/twb_writer.py`
- `src/tableau_local_mcp/hyper_engine.py` (only `_datasource_labels`)
- `src/tableau_local_mcp/tools/workbook.py`
- `tests/test_damaged_files.py` (new), `tests/test_save_workbook.py`,
  `tests/test_project_dir.py`, `tests/test_server.py`, `tests/test_twb_writer.py`,
  `tests/tools/test_workbook.py`, `tests/tools/test_workbook_rename.py`,
  `tests/test_tool_failures.py`

## WHAT

`workbook_io.py`:

```python
_UNREADABLE: tuple[type[Exception], ...] = (
    OSError, etree.XMLSyntaxError, zipfile.BadZipFile, zlib.error,
    RuntimeError,          # encrypted .twbx entry
    NotImplementedError,   # unsupported compression
)

def _unreadable(given: str, exc: Exception) -> ToolFailure:
    """The failure for a file that can't be read, naming the path as the caller gave it."""
```

Changes:

- `_check_path`: both `raise ValueError(...)` → `raise ToolFailure(...)`; keeps
  `except (ValueError, OSError)`.
- `_twb_entry_name`: raises `zipfile.BadZipFile("it holds no .twb file")` (a `.twbx`
  without a `.twb` is a broken package), so it goes through `_UNREADABLE`.
- `_parse_workbook(filepath)`: keep the caller's spelling as `given` before
  `_check_path`; a missing file → `ToolFailure(f"File not found: {given}")`;
  read + parse inside `try … except _UNREADABLE as e: raise _unreadable(given, e) from e`.
- `_check_unchanged`, the "No modifications found in memory" and the read-only refusal in
  `_save_workbook_to_disk` → `ToolFailure` (messages unchanged).
- `_save_workbook_to_disk`: one `except OSError` around everything from
  `_read_twb_bytes(filepath)` to `os.replace`; the backup is still removed when the
  replace fails, and the temp file in `finally`. Reading the source (`_read_twb_bytes`)
  and copying the other entries (`_write_twbx`, which calls `_twb_entry_name`) can also
  raise the other `_UNREADABLE` types for a `.twbx` damaged on disk between read and save
  (no zip, corrupt entry, no `.twb` entry). The same `try` gets a second clause for them:
  `except _UNREADABLE_ARCHIVE as e: raise _unreadable(filepath, e) from e`, with
  `_UNREADABLE_ARCHIVE = tuple(t for t in _UNREADABLE if t is not OSError)` defined next
  to `_UNREADABLE`. `OSError` keeps its own save message (edits still in memory).
  This clause is reached only when the file's stamp is unchanged since the read;
  otherwise `_check_unchanged` refuses first.
- `twb_writer.workbook_bytes`: the two `raise ValueError(_CONTENT_CHECK_MESSAGE)` →
  `ToolFailure`. `_qname` keeps its `ValueError` (a bug, not a user error).

`hyper_engine._datasource_labels`: `except (ValueError, etree.XMLSyntaxError)` →
`except ToolFailure` (a `.twbx` with a broken `.twb` still lists its extracts).

`tools/workbook.py` (routine from the summary): `_target_connection` raises
`ToolFailure`; `tableau_modify_connection` "No changes specified…" raises;
`tableau_set_datasource_caption` raises `ToolFailure` for empty, reserved and used
captions; `tableau_save_workbook` loses both `except` blocks; "No changes since the
workbook was read…" stays a normal reply; "No columns found in datasource…" stays a
normal reply. `_find_datasource` already raises `ToolFailure` (step 3), so the
`except ValueError` handlers around it go without a replacement.

## HOW

`from mcp_coder_utils.tool_wrapper import ToolFailure` in each changed module. `zlib` is
stdlib. No new layer dependency (`hyper_engine` → `workbook_io` exists).

## ALGORITHM

```
_unreadable(given, exc):
    reason = exc.msg if isinstance(exc, etree.XMLSyntaxError) else str(exc)   # probe first
    return ToolFailure(f"Could not read '{given}': {reason}")
save: try: data = workbook_bytes(tree, _read_twb_bytes(path)); write temp; copymode;
          _check_unchanged; backup; replace (on failure remove backup, re-raise)
      except _UNREADABLE_ARCHIVE as e: raise _unreadable(path, e) from e
      except OSError as e: raise ToolFailure(f"Could not write '{path}': {e.strerror or e}. "
          "The workbook is unchanged and the edits are still in memory; close any "
          "program that has it open and save again.") from e
```

Probe before relying on it: which attribute of `XMLSyntaxError` gives the reason without
`(<string>, line 1)` for the entity-expansion case and for an empty file.

## DATA

`_save_workbook_to_disk` still returns `(written, backup)`. Messages keep naming the
resolved path where they do today, except reading errors, which name `given`.

## TESTS

- `tests/test_damaged_files.py` (new), through `tableau_list_fields` called directly,
  each `pytest.raises(ToolFailure)` with a message containing the path as given (use a
  relative path) and not `<string>`:
  empty `.twb`; broken XML; entity expansion (a `.twb` with a nested entity declaration
  that triggers "Maximum entity amplification factor exceeded"); `.twbx` that is no zip;
  `.twbx` without a `.twb` entry; `.twbx` whose `.twb` entry is corrupt (flip bytes of a
  deflated entry → `zlib.error` or `BadZipFile`).
- `tests/test_save_workbook.py`: failures → `pytest.raises(ToolFailure)`; an `OSError`
  from the temp file, from writing and from the backup (monkeypatch `tempfile.mkstemp`,
  `os.fsync`, `shutil.copy2`) → `ToolFailure`, cache still holds the edits; replace
  failure still removes the backup; save without changes is a normal reply; a save
  refused because the file changed on disk discards the edits; a damaged `.twbx` at
  save time: this path runs only when the file's stamp is unchanged, because
  `_check_unchanged` runs first and otherwise refuses with "changed on disk". So the test
  reads and edits a `.twbx`, then overwrites it with non-zip bytes of the same size and
  sets the stored mtime back with `os.utime(path, ns=(atime_ns, stored_mtime_ns))`;
  a second, parametrized case monkeypatches `_twb_entry_name` (used by `_read_twb_bytes`
  and `_write_twbx`) to raise `zipfile.BadZipFile` (no `.twb` entry). Both → save raises
  `ToolFailure` matching `Could not read` and naming the file; the file on disk is
  unchanged by the save, no backup is left, and the cache still holds the edits.
- `tests/test_project_dir.py`: in `test_refusals`, only the `_list_fields` and `_save`
  rows switch to `pytest.raises(ToolFailure)` (message checks of `_assert_refused` on the
  exception's message); the `_query` rows stay text replies until step 5.
  `test_no_project_folder` → `pytest.raises(ToolFailure, match="--project-dir")`.
- `tests/test_server.py`: the failure checks on `tableau_save_workbook` and
  `tableau_list_fields` (`startswith("Error")`, `"Error" in result`) →
  `pytest.raises(ToolFailure)`, with `match="File not found"` where the test checks it;
  the checks after the failed call (file on disk, no backup, cache) stay.
- `tests/test_twb_writer.py`: the content check expects `ToolFailure`; `_qname`
  still `ValueError`.
- `tests/tools/test_workbook.py`, `tests/tools/test_workbook_rename.py`: routine;
  explicit test for "No changes specified" of `tableau_modify_connection`; an unknown
  `datasource_name` → `pytest.raises(ToolFailure, match="not found")`.
- `tests/test_tool_failures.py`: remove `workbook` from `_NOT_CONVERTED`; add a row, e.g.
  `("workbook", "tableau_set_datasource_caption", {"datasource_name": "Nope",
  "new_caption": "X"}, "not found")`.
- Other tests that now see `ToolFailure:` in an unconverted tool's text: fix only as the
  summary's "Transitional state" says.

Slow or integration tests: `tests/test_hyper_engine.py` and `tests/tools/test_hyper_extracts.py`
(real Hyper process; `test_list_headings_without_workbook_captions` covers
`_datasource_labels`).
