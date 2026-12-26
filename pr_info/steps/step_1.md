# Step 1: the file type check in `_check_path`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) of issue
#102 test first: write the tests below, see them fail, then change the code until they and the
whole suite pass. One commit for the step.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`
- `src/tableau_local_mcp/hyper_engine.py`
- `src/tableau_local_mcp/tools/hyper.py`
- `docs/architecture/architecture.md`
- Tests: `tests/test_workbook_io.py` (new), `tests/test_project_dir.py`, `tests/test_hyper_engine.py`

## WHAT

```python
# workbook_io.py
_WORKBOOK_TYPES = (".twb", ".twbx")

def _check_path(filepath: str, types: tuple[str, ...] = _WORKBOOK_TYPES) -> str: ...

# hyper_engine.py
_HYPER_TYPES = (".hyper", ".twbx")
```

## HOW

- `_check_path`: keep the `try` around `normalize_path` as it is, but assign the result to
  `resolved` and run the type check after the `try` block. Update its docstring (`types`, the new
  refusals in `Raises`).
- `hyper_engine.py`: `_check_path(filepath, _HYPER_TYPES)` in `_extract_names` and
  `_resolve_hyper_path`.
- `tools/hyper.py`: import `_HYPER_TYPES` from `hyper_engine`;
  `_check_path(params.filepath, _HYPER_TYPES)` in `tableau_list_hyper_tables`.
- No other caller changes: `_parse_workbook`, `_store_workbook`, `tableau_save_workbook` and
  `_datasource_labels` keep the workbook default.
- `architecture.md`, "Data flow", first bullet: after the resolve, `_check_path` checks the
  file type on the resolved path, in any letter case: `.twb`/`.twbx`, for the Hyper tools
  `.hyper`/`.twbx`; a `.bak` gets its own message. Order: path, type, existence. A wrong type
  raises `ToolFailure` naming the path as given.

## ALGORITHM

```
resolved = str(normalize_path(...))            # existing try/except unchanged
suffix = Path(resolved).suffix.lower()
if suffix == ".bak":
    raise ToolFailure(f"'{filepath}' is a backup: copy it to a new name with its original extension (.twb or .twbx) first")
if suffix not in types:
    noun = "an extract" if ".hyper" in types else "a workbook"
    raise ToolFailure(f"'{filepath}' is not {noun}: a {' or '.join(types)} file is needed")
return resolved
```

## DATA

`_check_path` returns the resolved path as before; the cache key is unchanged.

## TESTS

- `tests/test_project_dir.py`: new `test_all_tools_with_a_filepath_check_the_file_type`,
  parametrized over five cases, looping over `_filepath_tools()` like
  `test_all_tools_with_a_filepath_refuse_outside_paths` (`hyper.enable_query_tool()`,
  `model.model_construct(filepath=..., **EXTRA_ARGS.get(name, {}))`, `pytest.raises(ToolFailure)`).
  The expected noun is `"an extract"` for the tools of module `hyper`, else `"a workbook"`:
  - `demo.csv` existing in the project folder → message equals
    `'demo.csv' is not <noun>: a <types> file is needed`
  - `missing.csv` → the same message for `missing.csv`
  - an existing `.csv` outside the project folder (`tmp_path_factory`) → contains
    `refused` and the project folder
  - `missing.TWBX` → the message contains neither `is not a` nor `is a backup`
    (it fails later, e.g. "File not found")
  - an existing `demo.twbx.20261224_190500.bak` → message equals the backup message
- `tests/test_workbook_io.py` (new, mirrors `workbook_io.py`), on `_check_path` directly:
  - refused, exact message: `demo` (no extension) and a folder `sub` with the workbook types;
    `demo.twb` with `_HYPER_TYPES` → `is not an extract`
  - accepted (no raise): `UPPER.TWB`, `UPPER.TWBX` with the workbook types; `CREDIT.HYPER`,
    `UPPER.TWBX` with `_HYPER_TYPES`
  - Windows only (`@pytest.mark.skipif(sys.platform != "win32", ...)`, like
    `test_windows_letter_case`), showing that the type is read from the resolved path: an
    existing file `ok.TWB` passed as `ok.TWB.` is accepted; an existing `ok.csv` passed as
    `ok.CSV.` is refused with the message naming `'ok.CSV.'`, the spelling the caller gave
- `tests/test_hyper_engine.py`: `test_hyper_file_resolves_to_itself_without_entry` calls
  `_check_path(str(path), _HYPER_TYPES)`.
- Exercised by: `tests/test_project_dir.py`, `tests/test_hyper_engine.py`,
  `tests/tools/test_hyper.py`, `tests/tools/test_hyper_extracts.py`,
  `tests/test_damaged_files.py`, `tests/test_save_workbook.py` (Hyper tests start a local Hyper
  process; part of the normal suite). Slow or integration groups: none.
