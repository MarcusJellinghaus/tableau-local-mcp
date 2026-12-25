# Step 4: the path check

## Precondition

`mcp_coder_utils.fs.normalize_path` must be importable, and it must accept a path inside the
project folder that does not exist yet. A new `output_path` and the existing "File not found"
replies need that.

- Read its source with `get_library_source("mcp_coder_utils.fs.normalize_path")`, for the
  signature and the exceptions it raises.
- Confirm the not-yet-existing case with a scratch probe.
- If either fails, write one line to `pr_info/.blocked.txt` and stop.

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md` exactly. Check the
> precondition first. Add `_check_path` to `workbook_io.py` and use it as the cache key in
> `_parse_workbook`, `_store_workbook`, `tableau_save_workbook` (both paths) and
> `_resolve_hyper_path`. Compare extensions ignoring case where the resolved path decides.
> Write `tests/test_project_dir.py` first. One commit.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`: `_check_path`; `_parse_workbook`, `_store_workbook`,
  `_resolve_twb_path`
- `src/tableau_local_mcp/hyper_engine.py`: `_resolve_hyper_path`
- `src/tableau_local_mcp/tools/workbook.py`: `tableau_save_workbook`
- `tests/test_project_dir.py`: new
- `tests/conftest.py` and the tests that index `state.context.workbooks` with `str(path)`
- `pyproject.toml`: remove the `per_rule_ignores` DEP002 entry for `mcp-coder-utils` that
  step 1 added; `workbook_io.py` now imports it, and `run_deptry_check` stays clean.

## WHAT

```python
from mcp_coder_utils.fs import normalize_path

def _check_path(filepath: str) -> str:
    """Resolve a path from the caller to its one cache key, inside the project folder.

    Relative paths count from the project folder.

    Returns:
        The str of the resolved path.

    Raises:
        ValueError: If no project folder is set, or the path is refused (outside, `..`,
            a link leading outside); the message names the project folder.
    """
```

## HOW

- `_parse_workbook`: `filepath = _check_path(filepath)` replaces `os.path.expanduser(filepath)`.
- `_store_workbook`: `context.workbooks[_check_path(filepath)] = tree`.
- `_resolve_twb_path`:
  - its input is already resolved, so `expanduser` and its existence check go (`_parse_workbook`
    raises `FileNotFoundError` from the stamp);
  - `filepath.lower().endswith(".twbx")`;
  - update the docstring.
- `_resolve_hyper_path`:
  - `filepath = _check_path(filepath)` replaces `expanduser`;
  - `filepath.lower().endswith(".hyper")`.
- `tableau_save_workbook`:
  - `filepath = _check_path(params.filepath)` comes before the cache lookup;
  - `output = _check_path(params.output_path) if params.output_path else filepath` comes
    before the backup and any write;
  - extension check: `os.path.splitext(output)[1].lower() != os.path.splitext(filepath)[1].lower()`,
    and the message uses the lowercased extension;
  - `filepath.lower().endswith(".twbx")`.
- The tools' `except Exception` blocks return the `ValueError` as `Error ...` text. No tool
  module changes beyond `workbook.py`.
- Tests that look up the cache use `state.context.workbooks[_check_path(str(path))]` (and
  `in`/`not in` likewise): `conftest.schema_errors`, `test_failed_calls.py`,
  `test_save_workbook.py`, `test_schemas.py`, `test_server.py`, `tests/tools/test_*.py`.
  In `test_failed_calls.py`, `_drop_dashboard_size` uses `_check_path(params.filepath)`.

## ALGORITHM

```
project_dir = context.project_dir
if project_dir is None: raise ValueError("No project folder is set: start the server with --project-dir <folder>.")
try: return str(normalize_path(os.path.expanduser(filepath), project_dir))   # argument order as in its source
except (ValueError, OSError) as e:
    raise ValueError(f"Path '{filepath}' refused: files must lie inside the project folder '{project_dir}' "
                     f"(relative paths count from it, no '..'). {e}") from e
```

## DATA

`_check_path` returns a `str`: the resolved path, with the name as on disk. It is the key in
`context.workbooks`, `context.disk_state` and `context.hyper_extracts`.

## TESTS

Write `tests/test_project_dir.py` first. Fixtures:

- an outside workbook: `tmp_path_factory.mktemp("outside") / "outside.twb"` with
  `MINIMAL_TWB` (import from `conftest`, or write it inline);
- the outside Hyper file: `session_credit_hyper`, which lies outside `tmp_path`.

Every refusal asserts that the reply starts with `Error` and contains
`str(state.context.project_dir)`.

1. **Refusals**, parametrized over three paths × three tools:
   - paths: the absolute outside path; a `..` path that stays inside and is still refused
     (`"sub/../sales.twb"` for the workbook tools, `"sub/../credit.hyper"` for
     `tableau_query_hyper`, so each passes its tool's extension validator); a link
     `tmp_path / "link.twb"` (`link.hyper` for `tableau_query_hyper`) to the outside file.
     Create it with `os.symlink`; `pytest.skip` on `OSError`/`NotImplementedError`.
   - tools: `tableau_list_fields`, `tableau_save_workbook` (`filepath`) and `tableau_query_hyper`.
   - Also the save with a valid, cached `filepath` (read it first) and `output_path` = the
     existing outside workbook: refused; the outside file's bytes are unchanged, and no
     `*.bak` exists in its folder. The target exists, so a backup would be made if the check
     came after it.
2. **One cache entry**: `tableau_list_fields` with `"sales.twb"`, `"./sales.twb"` and
   `str(twb_path)` → `len(state.context.workbooks) == 1`.
3. **Windows letter case** (`skipif(sys.platform != "win32")`): a `.twbx` written as
   `tmp_path / "Sales.TWBX"`. `tableau_list_fields(filepath=str(tmp_path / "Sales.twbx"))`
   shows "Amount". After `tableau_add_calculated_field` with the same spelling,
   `tableau_save_workbook` does not start with `Error`.
4. **No project folder**: `state.context.project_dir = None` → `tableau_list_fields` replies
   with `Error` text that names `--project-dir`.
5. **All tools with a `filepath` input**:
   - Collect the `tableau_*` coroutine functions of every module in
     `tableau_local_mcp.tools` (as the guard test does) whose `params` model has `filepath`.
   - Assert that their number equals the number of tools in `app.mcp.list_tools()` whose
     `inputSchema` (as JSON) contains `"filepath"`.
   - Call each with `model.model_construct(filepath=<outside>, **EXTRA_ARGS.get(name, {}))`.
     `<outside>` is the outside `.hyper` for the `hyper` module and the outside `.twb` for
     all others.
   - Assert the refusal text.
   - `EXTRA_ARGS` holds real inputs only for tools that answer before touching the path,
     starting with `"tableau_set_axis": {"worksheet_name": "Sheet 1", "title": "T"}`. Add an
     entry when a tool needs one; never relax the assertion.

Slow or integration tests: `tableau_query_hyper` cases start the Hyper process.
