# Step 5: data files the workbook refers to (decision 4)

Read `pr_info/steps/summary.md` first.

## LLM prompt

> Implement step 5 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_5.md`:
> add the data-file check to `checks/package.py` and pass the zip entries to
> `check_root`. Tests first. One commit.

## WHERE

- `src/tableau_local_mcp/checks/package.py`: `data_file_findings`.
- `src/tableau_local_mcp/checks/run.py`: `check_root(root, entries)`; `check_file` passes
  the entries from `read_package`.
- New test: `tests/checks/test_check_data_files.py`.

## WHAT

```python
def check_root(root: etree._Element, entries: list[str] | None = None) -> list[Finding]
def data_file_findings(root: etree._Element, entries: list[str]) -> list[Finding]
```
`entries is None` (a plain `.twb`) → no data-file check.

## HOW

- Entry names and paths are compared with `/` separators, ignoring case and a leading
  `./`.
- Only relative paths are checked; absolute paths (`PureWindowsPath`/`PurePosixPath`
  `is_absolute()`) and URLs (`://`) are skipped.
- Extract: `datasource/extract[@enabled='true']` → each `connection/@dbname` beneath it
  must be packed → **problem**, kind `data-file`, owner `datasource '<caption>'`.
- Live file: only for a datasource without an enabled extract. Each `connection[@filename]`
  under its own `<connection>` (not under `<extract>`), path = `directory` + `/` +
  `filename` when `directory` is set → **warning** when not packed.
- Image: `zone[@type-v2='bitmap']/@param` → **warning** when not packed (owner the
  dashboard).

## ALGORITHM

```
packed = {normalise(e) for e in entries}
for ds in root.findall("datasources/datasource"):
    extracts = ds.findall("extract[@enabled='true']")
    for dbname in extracts' connection dbnames: relative and not packed → problem
    if not extracts: for live file paths: relative and not packed → warning
for bitmap zones: relative param not packed → warning
```

## DATA

Message e.g. `extract Data/Extracts/demo.hyper is not in the package`,
`file Data/orders.csv is not in the package`.

## TESTS

`tests/checks/test_check_data_files.py`:
- `demo.twbx` gives no problem and no warning (its `demo.csv` isn't packed; the extract
  replaces it);
- the sample without its `.hyper` entry → one `data-file` problem;
- the sample with the extract switched off (`enabled='false'`) → one warning for
  `demo.csv`; the same with an absolute `directory` → nothing;
- a `.twbx` packing a CSV under `Data/` with `directory='Data'` (the form #144 writes) and
  no extract → nothing;
- a bitmap zone with `Image/logo.png` missing → warning; packed → nothing; `https://…`
  → nothing;
- the same XML as a plain `.twb` → no data-file finding.
- `tests/test_llm_test_run.py`: HYP-08 still counts as undamaged (problems only).

Slow or integration tests: none.
