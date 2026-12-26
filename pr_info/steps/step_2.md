# Step 2: names inside a `.twbx` in any letter case

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) of issue
#102 test first: write the tests below, see them fail, then change the code until they and the
whole suite pass. One commit for the step.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`: `_twb_entry_name`
- `src/tableau_local_mcp/hyper_engine.py`: `_extract_names`
- Tests: `tests/test_workbook_io.py`, `tests/test_hyper_engine.py`

## WHAT

No new functions or signatures; two comparisons become case-insensitive.

## HOW

- `_twb_entry_name`: `name.lower().endswith(".twb")`. Its docstring says any letter case.
- `_extract_names`: `[n for n in names if n.lower().endswith(".hyper")]`.
- The entry names themselves are returned unchanged, so reading, unpacking and the save's
  `_write_twbx` keep using the exact name in the archive.

## ALGORITHM

None beyond the two comparisons.

## DATA

`_twb_entry_name` returns the entry name as stored (e.g. `DEMO.TWB`); `_extract_names` returns
the stored names (e.g. `["Data/X.HYPER"]`).

## TESTS

- `tests/test_workbook_io.py`: a `.twbx` whose only `.twb` entry is `DEMO.TWB` (holding
  `MINIMAL_TWB` from `conftest`) is read: `tableau_list_fields(DatasourceSelector(filepath=...))`
  contains `Amount`. The archive itself has a lower-case name, e.g. `demo.twbx`: the
  case-sensitive `DatasourceSelector` filepath validator is still present in this step, and the
  test must reach `_twb_entry_name` instead of failing at validation.
- `tests/test_hyper_engine.py`: a `.twbx` with an entry `Data/X.HYPER` (any bytes):
  `hyper_engine._extract_names(str(path))` returns `["Data/X.HYPER"]`
- Exercised by: `tests/test_save_workbook.py`, `tests/test_damaged_files.py`,
  `tests/test_hyper_engine.py`, `tests/tools/test_hyper_extracts.py`. Slow or integration
  groups: none.
