# Step 11: README order and fixes

## LLM prompt

> Implement step 11 of issue #268. Read `pr_info/steps/summary.md` and `pr_info/steps/step_11.md`.
> Reorder and correct `README.md`. Move sections; rewrite only what is listed. Finish with the
> project's checks passing.

## WHERE

`README.md`

## WHAT

**Order:**

1. Intro with both links (Scope, and `docs/workbook-structure.md` near the top)
2. What It Does
3. Prerequisites and Installation
4. Claude Desktop setup
5. Usage Examples
6. Important Notes
7. Link to `docs/tools.md`
8. Options (SQL queries on extracts, Logging)
9. Commands (check, describe, fingerprint)
10. The rest (How It Works, Project Structure, Tech Stack, Contributing, License, Acknowledgments)

**Fixes:**

- "All 69 tools … work on both `.twb` and `.twbx`": wrong, the extract tools take `.hyper` and
  `.twbx` and refuse a `.twb`. `create_workbook` creates only `.twbx`.
- Examples:
  - use a workbook inside the project folder, not a path under `~/Documents/...`
  - profit margin: `SUM([Profit]) / SUM([Sales])`
  - replace "Order Date (Month)" by one point per month and year
  - move "How many orders are there per category?" to the section on SQL queries: it is data
    analysis and needs `--allow-sql-queries`
  - check that the other examples fit today's tools and words
- Project Structure: mention `docs/tools.md`.

**Must stay:** the headings behind `#logging`, `#check-workbooks-from-the-command-line`,
`#describe-a-workbook-from-the-command-line` and `#remove-tableaus-fingerprint`, and every internal
link must still work. The tool count stays 69.

## HOW / ALGORITHM / DATA

Documentation only.

## TESTS

- `tests/test_tools_page.py` (unchanged, still passes). No new test.
- Slow or integration tests: none.
