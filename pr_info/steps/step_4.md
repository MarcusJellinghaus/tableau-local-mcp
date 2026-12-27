# Step 4: Workbook check warns about a packed live file without an extract

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md` only.
> Step 3 is done: `tableau_create_workbook` writes an extract. Write the tests first, then
> the code. Run the project's checks and the tests, then commit tests and code in one commit.

## WHERE

- `src/tableau_local_mcp/checks/package.py`
- `tests/checks/test_check_data_files.py`

## WHAT

`data_file_findings(root, entries)`: unchanged signature. In the branch for a datasource
without an enabled extract, a relative live file that **is** packed gives:

```python
Finding(
    "warning",
    "data-file",
    owner,
    f"reads the packed file {p} without an extract; Tableau Public refuses such a "
    "workbook. Create it again with tableau_create_workbook.",
)
```

Missing live files keep their warning `file … is not in the package`. Datasources with an
enabled extract, absolute paths, URLs and `.twb` files (no entries, so nothing is packed)
get no new warning. Update the docstring's `Returns:`.

## HOW

No new imports, no new function. Next to the existing `missing(...)` call, one
comprehension for the packed ones, over the same tidied relative paths.

## ALGORITHM

```text
else:  # no enabled extract
    paths = _live_paths(datasource)
    found += [warning "file {p} is not in the package" for p in missing(paths)]
    tidy = dict.fromkeys(_tidy(p) for p in paths if _is_relative(p))
    found += [warning "reads the packed file {p} without an extract; …" for p in tidy
              if p.casefold() in packed]
```

## DATA

`p` is the tidied path as written in the workbook (`/` separators, no leading `./`, case
kept), e.g. `Data/demo.csv` or `Data/Sub/demo.csv`.

## TESTS

`tests/checks/test_check_data_files.py`:

- `test_packed_live_file_is_clean` → renamed (e.g. `test_packed_live_file_is_a_warning`):
  for each `entry` (`Data/demo.csv`, `data/DEMO.csv`, `./Data/demo.csv`) exactly one
  warning, kind `data-file`, owner `datasource 'demo'`, message
  `reads the packed file Data/demo.csv without an extract; Tableau Public refuses such a
  workbook. Create it again with tableau_create_workbook.`
- `test_live_file_with_backslashes_is_clean` → renamed likewise: one such warning naming
  `Data/Sub/demo.csv`.
- Unchanged and still passing: `test_live_file_without_extract_is_a_warning` (only the
  missing-file warning), `test_absolute_live_file_is_not_checked`,
  `test_sample_with_its_extract_is_clean`.
- New: a packed CSV next to an enabled extract (the sample plus an entry `Data/demo.csv`
  with `directory='Data'`) gives no finding.
- Run the whole test suite: a workbook made by `tableau_create_workbook` stays clean, and
  other tests that build a packed live file without an extract now expect the warning.

Slow or integration tests: `tests/tools/test_workbook_create.py` (starts Hyper) shows that
created workbooks get no warning.
