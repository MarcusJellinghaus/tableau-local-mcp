# Step 16 (E2): the other tools lose `tableau_`; function name = tool name

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 "Tools that only lose
`tableau_`" and this file. Implement step 16 only: tests first (the prefix check), then
the renames, then make every check pass. One commit. Mechanical: no behaviour change.

The 44 tools of the issue's list "Tools that only lose `tableau_`" plus the tools
joined or renamed in steps 1–10 (`modify_shelves`, `add_dashboard_item`,
`remove_dashboard_item`, `modify_dashboard_item`, `modify_dashboard_layout`) lose the
prefix. 66 tools.

## WHERE

- Every tool module still holding a `name="tableau_…"`: `@mcp.tool(...)` loses `name=`;
  the coroutine is renamed to the tool name without the prefix (use `rename_symbol`,
  which updates the imports and calls in `tests/`)
- Every text naming one of these tools: hints (`checks/report.py`), errors, notes,
  descriptions, `INSTRUCTIONS` in `app.py`, `docs/`, `README.md`,
  `tests/LLM_TEST_PLAN.md`, `tests/llm_test_run.py`, `tests/llm_test_setups.py`
- `tests/test_server.py`: "no tool name starts with `tableau_`; each name equals its
  function's `__name__`"
- Snapshots: tool, description and reply snapshots

## WHAT

Renames only: `tableau_<name>` → `<name>`. Python helpers of a module that already carry
a tool name are renamed first, so no two names clash.

## ALGORITHM

```
for each tool: rename_symbol(function, name without tableau_); drop name= in its decorator
search "tableau_[a-z_]+" in src/, tests/, docs/, README → none left, except:
  the package name tableau_local_mcp, the server name tableau_local in README.md
  (step 22) and the "Until #245" sentence of docs/scope.md (step 22)
```

## DATA

Tool names as in the issue's list; descriptions and replies unchanged except tool names.

## TESTS

- `tests/test_server.py`: no registered tool starts with `tableau_` (SQL tool on); each
  tool name equals its function's `__name__`.
- All call sites in `tests/` through `rename_symbol`.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
