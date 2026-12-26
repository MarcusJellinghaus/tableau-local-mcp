# Step 6: One Hyper temp folder per server, deleted on exit

> Prompt: Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_6.md`)
> with TDD: write the tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/hyper_engine.py`
- `tests/test_hyper_engine.py`

## WHAT

```python
_temp_dir: str | None = None  # the server's temp folder; created on first use

def _server_temp_dir() -> str:
    """The server's temp folder (`tableau_local_mcp_*`), created on first use and deleted on exit through atexit."""
```

- Remove `_hyper_log_dir`. `_get_hyper_process` uses `log_dir = <server temp>/logs` (`os.makedirs(..., exist_ok=True)`).
- `_resolve_hyper_path` extracts into `tempfile.mkdtemp(dir=_server_temp_dir())`, one subfolder per extract, because entry names can repeat across workbooks. Before extracting again for a changed `.twbx`, it deletes the old extract file (`os.remove`, `OSError` suppressed).

## HOW

`atexit.register(shutil.rmtree, path, ignore_errors=True)` is called once per folder created. `main()`
and `context.clear()` are not changed. The `tableau_query_hyper` sandbox folder is not changed.

## ALGORITHM

```
global _temp_dir
if _temp_dir is None or not os.path.isdir(_temp_dir):
    _temp_dir = tempfile.mkdtemp(prefix="tableau_local_mcp_")
    atexit.register(shutil.rmtree, _temp_dir, ignore_errors=True)
return _temp_dir
```

In `_resolve_hyper_path`, when `cached` exists but is stale: `os.remove(cached[0])` (suppressed),
then extract as today into the new subfolder.

## DATA

`hyper_extracts` keeps its shape `(path, stamp)`.

## TESTS

`tests/test_hyper_engine.py`, each with `monkeypatch.setattr(hyper_engine, "_temp_dir", None)` and
`tempfile.tempdir` set to an empty `tmp_path / "temp"`:

- `test_temp_folder_is_deleted_on_exit`:
  - Capture `atexit.register` calls with a monkeypatch.
  - List the tables of `rich_twbx_path` with `tableau_list_hyper_tables`.
  - Assert exactly one folder exists in `temp`, holding `logs` and the extract.
  - Run the captured callbacks; assert `temp` is empty.
- `test_replaced_extract_is_deleted`: list the tables of `rich_twbx_path`, rewrite the `.twbx`, then set a different mtime with `os.utime` so the stamp always changes (also on filesystems with coarse mtimes), list again → the first extract file is gone and the new one exists.
- `test_extracts_of_two_workbooks_get_own_folders`: two `.twbx` with the same entry name → two different extract paths, both existing.
- The existing retry tests still pass (`log_dir` present).

These tests start the Hyper process, like the other Hyper tests in `tests/tools/test_hyper.py`.
Slow or integration tests: none named in the project's rules.
