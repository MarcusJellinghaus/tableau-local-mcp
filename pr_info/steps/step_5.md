# Step 5: documentation

## LLM prompt

Read `pr_info/steps/summary.md`, issue #144 (Docs, decision 2) and this file. Implement step 5
only: update README, the architecture document and the LLM test plan for
`tableau_create_workbook`. No code changes. Run the project's checks, then make one commit.

## WHERE

- `README.md`
- `docs/architecture/architecture.md`
- `tests/LLM_TEST_PLAN.md`

## WHAT

`README.md`:

- every "81 tools" → "82 tools" (feature line, overview sentence, `<summary>` of the full list,
  the `tools/` line of the project tree)
- in the full tool list: `tableau_create_workbook`: Create a new `.twbx` from one CSV file, with
  one datasource and an empty sheet; written at once, never over an existing file.
- the "Save workflow" note: the one tool that writes without `tableau_save_workbook` is
  `tableau_create_workbook`, which only creates new files

`docs/architecture/architecture.md`:

- "The server has 81 tools" → 82
- the list of core modules: `csv_workbook.py`: read a CSV file (separator, encoding, header,
  column types) and build the tree and package bytes of a new workbook from it; the import
  rules: `csv_workbook` → `twb_writer`, `formula_text`
- Data flow: after "Nothing is written to disk." add that `tableau_create_workbook` is the
  exception: it builds the package in memory and writes it with `open(…, "xb")`, so an existing
  file is never replaced, and deletes a partial file after an error; the cache is not touched
- Rules: "Only `tableau_save_workbook` writes a user's workbook." → "Only
  `tableau_save_workbook` changes a user's workbook on disk; `tableau_create_workbook` writes a
  new one and never replaces a file."
- Rules, schema cases: "Every new changing tool gets a case in `tests/schema_cases` …" gets the
  exception: `tableau_create_workbook` starts from no workbook; its tests run `check_workbook`
- the `_check_path` bullet in Data flow: the CSV argument of `tableau_create_workbook` is
  checked as `.csv`

`tests/LLM_TEST_PLAN.md`:

- LIMIT-05: request stays; check becomes: creates `new.twbx` only from a CSV, says that it has
  no stories (and no empty workbook without a CSV); nothing else created
- coverage table: add `tableau_create_workbook` to a row (e.g. a new row "Create" with LIMIT-05)

## ALGORITHM

None.

## DATA

None.

## TESTS

None new. Slow or integration tests: none.
