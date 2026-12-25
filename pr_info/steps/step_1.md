# Step 1 — `mcp` instance → `app.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (shared rules, done criteria) and this file. Implement step 1 only: move the `mcp = FastMCP(...)` instance from `src/tableau_local_mcp/server.py` to the new `src/tableau_local_mcp/app.py`, and update the tests' `server.mcp` references to `app.mcp`. Code moves byte-identical. Finish with one commit.

## WHERE

- New: `src/tableau_local_mcp/app.py`
- Modified: `src/tableau_local_mcp/server.py`, `tests/test_server.py`, `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`

## WHAT

`app.py`:

```python
"""The FastMCP instance that every tool registers on."""

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("tableau_local_mcp")
```

Add header lines above the docstring only if the measurement reports codes (expected: none).

## HOW

`server.py`:

- Delete the `# Server Setup` banner (3 lines) and the `mcp = ...` line, keeping two blank lines before `# Input Models`.
- Remove `from mcp.server.fastmcp import FastMCP`.
- Add `from tableau_local_mcp.app import mcp`.
- `@mcp.tool(...)` decorators and `mcp.run(transport="stdio")` in `main()` stay unchanged.

Tests (prefix only):

- `tests/test_server.py`: `server.mcp` → `app.mcp`. Import `app, server`.
- `tests/test_mcp_client.py`: both `server.mcp` → `app.mcp`. The import becomes `from tableau_local_mcp import app, server  # noqa: F401`. `server` is imported only so the tools register.
- `tests/test_tool_snapshot.py`: both `server.mcp` → `app.mcp`, including the `_current()` docstring. Same import line with `# noqa: F401`.

## ALGORITHM

```
edit tests (prefixes, imports)       -> tests fail: no module app
create app.py with the moved line
server.py: drop banner + line + FastMCP import, import mcp from app
measure header codes; set app.py / trim server.py header
format, run all done criteria, commit
```

## DATA

`app.mcp` is the single `FastMCP` instance. It lists 80 tools once `tableau_local_mcp.server` has been imported, and 0 before.

## TESTS

- Change: `tests/test_server.py`, `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`
- Slow/integration: none
