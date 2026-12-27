# Step 2: Short version in the package metadata and docstring

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`
> exactly. Put the short version word for word into the two places below. Run
> the project's checks, then commit this step as one commit.

## WHERE

- `pyproject.toml`, `[project]` table
- `src/tableau_local_mcp/__init__.py`

## WHAT

No functions. Two one-line text edits.

1. `pyproject.toml`:

   ```toml
   description = "Design and improve Tableau dashboards in local workbook files, the way a person does in Tableau. Look at data only as far as the design needs it."
   ```

   replaces `description = "MCP server for reading, modifying, and querying Tableau workbook files locally"`. It stays on one line.

2. `src/tableau_local_mcp/__init__.py`, the whole file:

   ```python
   """Design and improve Tableau dashboards in local workbook files, the way a person does in Tableau. Look at data only as far as the design needs it."""
   ```

   It's a one-line docstring: line length is left to the formatter (ruff `E501`
   is ignored, pylint `C` is disabled), and the summary line ends with a period.

Don't touch `INSTRUCTIONS` in `src/tableau_local_mcp/app.py` or the `--help`
text in `src/tableau_local_mcp/server.py`.

## HOW

No imports, decorators or registrations change.

## ALGORITHM

None.

## DATA

None.

## TESTS

- Test files to write or change: none (the issue says no test reads these texts).
- Slow or integration tests: none.
