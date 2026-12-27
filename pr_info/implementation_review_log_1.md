# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

`src/tableau_local_mcp/describe/markdown.py:150` — high — Calculated-field formulas go into the code block unchanged. Tableau stores line breaks in formulas as `&#13;&#10;`, so the output of `describe` contains CR bytes. The issue requires UTF-8 with LF line ends, and `reconfigure(newline="\n")` does not remove a CR already in the text. Fix: turn `\r\n` and `\r` into `\n` before writing. (Analytical: `twb_writer` keeps `\r` as `&#13;`, so the parsed tree holds it; not probed in this review-only round.)
`src/tableau_local_mcp/describe/markdown.py:203` — high — Same problem for Custom SQL: `query.sql` is relation text, which Tableau saves with `&#13;&#10;` line breaks, so CR bytes reach stdout.
`tests/describe/test_describe_command.py:134` — medium — `test_output_is_utf8_with_lf` only uses the demo sample, which has no multi-line formula or SQL. A formula or Custom SQL with `&#13;&#10;` is needed to cover the two findings above.
`src/tableau_local_mcp/describe/command.py:80` — medium — `_describe_markdown` is not guarded. A file that parses as XML but has an unexpected structure ends with a traceback and exit code 1, while decision 9 asks for exit 2 and one line on stderr for a damaged file.
`src/tableau_local_mcp/tools/describe_workbook.py:153` — low — The tool and the Markdown writer (`describe/markdown.py:311`) each repeat the same release/file-format reading and the "datasources other than Parameters" filter. It could be one shared reader in `describe/datasources.py`, in line with the issue's rule that collecting the data is kept apart from formatting it.

**Decisions**:

tasks

- In src/tableau_local_mcp/describe/markdown.py (around line 150), normalize calculated-field formula text before writing it into the code block: replace '\r\n' and then any remaining '\r' with '\n' so no CR bytes reach the output.
- In src/tableau_local_mcp/describe/markdown.py (around line 203), apply the same '\r\n'/'\r' to '\n' normalization to Custom SQL text (query.sql) before writing it; preferably use one shared helper for both formula and SQL.
- Extend tests/describe/test_describe_command.py (test_output_is_utf8_with_lf, around line 134) or add a new test using a workbook fixture with a multi-line calculated-field formula and a multi-line Custom SQL relation saved with '&#13;&#10;' line breaks; assert the describe output contains no '\r' bytes and keeps the line breaks as '\n'.
- In src/tableau_local_mcp/describe/command.py (around line 80), guard the _describe_markdown call so a file that parses as XML but has an unexpected structure yields exit code 2 and a single-line error message on stderr (per decision 9) instead of a traceback with exit code 1; add a test with such a structurally damaged workbook.
- Move the shared release/file-format reading and the 'datasources other than Parameters' filter into one reader function in src/tableau_local_mcp/describe/datasources.py, and use it from both src/tableau_local_mcp/tools/describe_workbook.py (around line 153) and src/tableau_local_mcp/describe/markdown.py (around line 311), so data collection stays separate from formatting.

**Changes**:

applied
applied
applied
applied
applied: the guard is real, but its test makes _describe_markdown raise on purpose. I tried 14 malformed but parsable workbooks in a probe and none made the describer crash, so I couldn't build a real file for the test.
applied
