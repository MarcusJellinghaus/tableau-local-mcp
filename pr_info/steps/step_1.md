# Step 1: Scope page and the mission text wherever the server describes itself

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md`
> exactly. Only text changes in the six files below; use the mission texts word
> for word. Run the project's checks, then commit this step as one commit.

## WHERE

- `docs/scope.md` (new)
- `README.md`
- `docs/architecture/architecture.md`
- `.claude/CLAUDE.md`
- `pyproject.toml`, `[project]` table
- `src/tableau_local_mcp/__init__.py`

## WHAT

No functions. Text edits only.

### 1. `docs/scope.md` (new, one page, no tool list)

Content, in this order:

```markdown
# Scope

<long version from summary.md, verbatim>

## Inside and outside

| Inside | Outside |
|---|---|
| Design: sheets, charts, dashboards, layout, filters, actions, formats | Data analysis: statistics, ad-hoc questions about the data |
| Fields that a design needs: calculated fields, parameters, sets, groups | Changing, cleaning or loading data; refreshing extracts |
| Understand a workbook: what is in it, what uses what, is it healthy | Rendering images or PDFs |
| Look at the data for the design: columns and types, a few rows, the values of a filter, the range of a date | Publishing, users and permissions on Tableau Server |
| Protection: project folder, backup, checks | Taste: which chart is best, company style. The LLM and the user decide that |

## Rules for a new tool

1. A person would do it in Tableau's design view, or it protects or explains the workbook.
2. The LLM can't do it safely with the existing tools. Every tool costs context in every session, so extending a tool comes first.
3. Reading data serves a design decision. Example: "Which regions exist, so that the filter shows West and North?" is inside. "Which region grew most, and why?" is outside.

## SQL queries

`tableau_query_hyper` stays, but off by default: it goes beyond this scope and is
for users who switch it on themselves with `--allow-sql-queries`.
```

Positive wording only, no comparison with other products.

### 2. `README.md`

- **Top:** replace the paragraph "A [Model Context Protocol (MCP)](…) server that
  enables AI assistants … read, modify, and query …" with:

  ```markdown
  <long version, verbatim, no link in it>

  It is a [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server for `.twb` and `.twbx` files. What belongs in it: [Scope](docs/scope.md).
  ```

  This is the README's only link to `docs/scope.md`.
- **"What It Does":** the line "This MCP server gives AI assistants direct access
  to Tableau workbook internals. Instead of manually editing XML or clicking
  through Tableau Desktop menus, you can ask Claude to:" becomes
  `You can ask Claude to:`. Move the **Query** bullet after **Save**, marked as
  an option:
  `- **Query** (optional) embedded Hyper extract data using SQL, when the server is started with `--allow-sql-queries`.`
- **Usage Examples:** move the block "### Query extract data" (quote plus the
  sentence "Needs a server started with `--allow-sql-queries`.") after
  "### Batch modifications", with heading `### Query extract data (optional)`.
- **Project Structure:** the `docs/` line becomes
  `├── docs/               # Architecture notes and scope page (scope.md)`
  (keep the column alignment).

Nothing else in the README changes.

### 3. `docs/architecture/architecture.md`

Replace the intro paragraph "An MCP server (stdio) that lets an AI assistant
read, modify and query Tableau workbooks on the local disk." with (wrapped
at about 100 columns like the rest of the file):

```markdown
An MCP server (stdio). Design and improve Tableau dashboards in local workbook files, the way a
person does in Tableau. Look at data only as far as the design needs it. What belongs in it:
[Scope](../scope.md).
```

This is the file's only link to the scope page.

### 4. `.claude/CLAUDE.md`, section "About this repo"

Replace only the first sentence, "`tableau-local-mcp` is an MCP server that
reads, modifies and queries local Tableau workbooks (`.twb`, `.twbx`,
`.hyper`).", with:

```markdown
`tableau-local-mcp` is an MCP server for local Tableau workbooks (`.twb`, `.twbx`, `.hyper`). Design and improve Tableau dashboards in local workbook files, the way a person does in Tableau. Look at data only as far as the design needs it. What belongs in it: [Scope](../docs/scope.md).
```

Keep the fork/upstream sentences and the rest of the file unchanged.

If the MCP edit tool refuses to write `.claude/CLAUDE.md`, write one line to
`pr_info/.blocked.txt` and stop.

### 5. `pyproject.toml`

```toml
description = "Design and improve Tableau dashboards in local workbook files, the way a person does in Tableau. Look at data only as far as the design needs it."
```

replaces `description = "MCP server for reading, modifying, and querying Tableau workbook files locally"`. It stays on one line.

### 6. `src/tableau_local_mcp/__init__.py`, the whole file

```python
"""Design and improve Tableau dashboards in local workbook files, the way a person does in Tableau. Look at data only as far as the design needs it."""
```

It's a one-line docstring: line length is left to the formatter (ruff `E501`
is ignored, pylint `C` is disabled), and the summary line ends with a period.

Don't touch `INSTRUCTIONS` in `src/tableau_local_mcp/app.py` or the `--help`
text in `src/tableau_local_mcp/server.py`.

## HOW

No imports, decorators or registrations change. Plain text edits with the MCP
file tools.

## ALGORITHM

None.

## DATA

None.

## TESTS

- Test files to write or change: none (the issue says no test reads these texts).
- Slow or integration tests: none.
