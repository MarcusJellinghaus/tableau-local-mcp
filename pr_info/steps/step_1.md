# Step 1: `_check_path` wording for data files

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 1 only, test first: extend
`_check_path` in `workbook_io.py` so that a `.csv` path gets data-file wording. Run the project's
checks, then make one commit.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`: `_check_path`
- `tests/test_workbook_io.py`

## WHAT

`_check_path(filepath: str, types: tuple[str, ...] = _WORKBOOK_TYPES) -> str`, signature unchanged.

- Type message noun: `".hyper" in types` → `an extract`; `".csv" in types` → `a data file`;
  else `a workbook`. Text stays `'<given>' is not <noun>: a <types joined by " or "> file is needed`.
- The `.bak` message (`… is a backup: copy it … (.twb or .twbx) first`) is raised only when
  `".csv" not in types`; a `.csv.bak` then gets the type message.
- Update the docstring.

## ALGORITHM

```
suffix = Path(resolved).suffix.lower()
if suffix == ".bak" and ".csv" not in types: raise backup message
if suffix not in types:
    noun = "an extract" if ".hyper" in types else "a data file" if ".csv" in types else "a workbook"
    raise type message
```

## DATA

Returns the resolved path string, as before. Existing messages for workbook and extract paths stay
word for word.

## TESTS

`tests/test_workbook_io.py`, new tests:

- `_check_path("notes.txt", (".csv",))` → `'notes.txt' is not a data file: a .csv file is needed`
- `_check_path("a.csv.bak", (".csv",))` → the same type message, no "backup"
- `_check_path("A.CSV", (".csv",))` returns the resolved path (a missing file is fine)
- `_check_path("x.csv", (".twbx",))` → `'x.csv' is not a workbook: a .twbx file is needed`

Slow or integration tests: none.
