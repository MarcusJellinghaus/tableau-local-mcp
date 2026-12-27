# Summary: Mission statement and scope (#124)

## Goal

Everyone who uses or develops the server knows what it is for, and one page,
`docs/scope.md`, decides whether a new tool belongs in it.

## Mission texts (user decision, use word for word)

**Long version:**

> This server lets an AI assistant design Tableau dashboards the way a person does in Tableau: create sheets and charts, add calculated fields, arrange dashboards, and connect them with filters and actions. It works on local workbook files, explains what is in them, and protects them with checks and backups. It looks at the data as far as the design needs it, for example to see which values a filter offers.

**Short version:**

> Design and improve Tableau dashboards in local workbook files, the way a person does in Tableau. Look at data only as far as the design needs it.

## Architectural / design changes

None in the code. This is a documentation and metadata change:

- A new design document, `docs/scope.md`, becomes the reference for which tools
  belong in the server: Inside/Outside table, three rules for a new tool, and the
  status of `tableau_query_hyper` (stays, off by default).
- The mission text replaces "read, modify and query" wherever the server
  describes itself: README, architecture doc, `.claude/CLAUDE.md`, package
  metadata and package docstring.
- The README puts design first and SQL last, as an option.
- No behaviour, tool, schema or reply changes. `INSTRUCTIONS` in
  `src/tableau_local_mcp/app.py` already carries the short version (#89) and stays
  untouched; `tests/description_snapshot.json` guards it. The `--help` text in
  `server.py` stays.

## Files

| File | Change | Step |
|---|---|---|
| `docs/scope.md` | **new**: long version, Inside/Outside table, rules, SQL note | 1 |
| `README.md` | long version at the top, MCP sentence, link to scope; "What It Does" intro shortened, SQL bullet last; SQL example last, optional; Project Structure mentions the scope page | 1 |
| `docs/architecture/architecture.md` | intro: short version, still an MCP server over stdio, link to scope | 1 |
| `.claude/CLAUDE.md` | "About this repo": first sentence only | 1 |
| `pyproject.toml` | `description` = short version, one line | 1 |
| `src/tableau_local_mcp/__init__.py` | docstring = short version | 1 |

No folders or modules are created besides `docs/scope.md`.

## Tests

The issue says no test reads the texts changed here and no new test is
needed. TDD does not apply: there is no behaviour to test. Each step runs the
project's normal checks to confirm nothing breaks.

## Steps

1. `step_1.md`: scope page and the mission text in every place that describes
   the server, package metadata and docstring included (one commit).
