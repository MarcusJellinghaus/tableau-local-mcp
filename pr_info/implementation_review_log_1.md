# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

`src/tableau_local_mcp/csv_workbook.py:198` — medium — Column names with spaces at the start or end are kept as they are. A header like `Region, Amount` therefore makes the field ` Amount`, and the other tools strip spaces from their inputs (`str_strip_whitespace`), so they probably can't find that field (analytical, not run). The values in such a file (` 12`) also stay text, and the reply names the column as unrecognised. Refuse these names with a clear reason, as empty names are refused, and add a test.

`src/tableau_local_mcp/tools/workbook_create.py:109` — low — The workbook cache is not cleared for the target path. Sequence: an earlier workbook at that path has unsaved edits, the file is deleted on disk, then this tool creates a new file there. `_parse_workbook` then keeps returning the old cached tree instead of the new file, until a save throws the edits away. Calling `_forget_workbook(target)` after the write fixes it. The sentence "The cache is not touched" in `docs/architecture/architecture.md` would then need changing.

`src/tableau_local_mcp/csv_workbook.py:356` — low — A column name with a character XML can't hold (a NUL or another control character) makes lxml raise a plain `ValueError`, which surfaces as a crash instead of a `ToolFailure` naming the column. Refuse it in `_read_csv`.

`src/tableau_local_mcp/tools/workbook_create.py:118` — low — The "Kept as text" note lists every unrecognised column in the first line of the reply. `_fit_groups` never shortens that first line, so a wide CSV can exceed the reply size limits that the field groups respect.

**Decisions**:

tasks

- In src/tableau_local_mcp/csv_workbook.py (around line 198, in _read_csv where empty column names are refused), refuse column names that have leading or trailing whitespace, raising a ToolFailure that names the column and gives the reason, in the same way empty names are refused. Add a test with a header like `Region, Amount` that asserts the refusal.
- In src/tableau_local_mcp/tools/workbook_create.py (around line 109), call `_forget_workbook(target)` after the new workbook file is written, so a stale cached tree for that path is dropped. Update the sentence "The cache is not touched" in docs/architecture/architecture.md to say the cache entry for the target path is cleared. Add a test: cache a workbook at a path, delete the file, create a new workbook there, then assert that parsing returns the new tree.
- In src/tableau_local_mcp/csv_workbook.py `_read_csv`, refuse column names that contain characters XML cannot hold (NUL and other control characters lxml rejects), raising a ToolFailure that names the column, instead of letting lxml raise a plain ValueError at line 356. Add a test.
- In src/tableau_local_mcp/tools/workbook_create.py (around line 118), cap the number of unrecognised columns named in the "Kept as text" note on the reply's first line (e.g. list the first few, then "and N more"), so a wide CSV cannot push the first line past the reply size limits. Add a test with many unrecognised columns.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

`src/tableau_local_mcp/csv_workbook.py:279` — low — Columns of plain integers with leading zeros, such as postcodes (`01234`), match `_NUMBER_OR_DATE_LIKE`, so the reply lists them under "Kept as text, number or date format not recognised". Decision 4 keeps these columns as text on purpose. That wording may lead an LLM to convert them to numbers, which drops the zeros. `tests/test_csv_workbook.py:196` asserts this behaviour, but the plan only lists decimal-comma and dotted-date columns as unrecognised.
`README.md:24` — low — The README still says "All 82 tools … work on both `.twb` and `.twbx`". `tableau_create_workbook` accepts only a `.twbx` target, so the sentence is now wrong.

**Decisions**:

tasks

- In src/tableau_local_mcp/csv_workbook.py (around line 279), stop reporting columns of plain integers with leading zeros (e.g. postcodes like `01234`) as "number or date format not recognised". They are kept as text on purpose (decision 4), so either leave them out of the "Kept as text" note or list them with a separate reason saying the leading zeros are kept. Update the assertion in tests/test_csv_workbook.py (around line 196) to match, and keep tests for decimal-comma and dotted-date columns still being reported as unrecognised.
- In README.md (line 24), correct the sentence "All 82 tools … work on both `.twb` and `.twbx`" so it no longer claims this for `tableau_create_workbook`, which only accepts a `.twbx` target (e.g. name it as the exception), and check that the tool count is still right.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
