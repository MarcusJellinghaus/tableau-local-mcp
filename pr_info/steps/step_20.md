# Step 20 (E6): server name `tableau`, old words in texts, documents, tool list limit

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 "Server name", "Also
affected" and this file. Implement step 20 only: change the tests, then the texts, then
make every check pass. One commit.

## WHERE

- Server name `tableau` (a tool is `mcp__tableau__list_fields`): `README.md` example
  (`tableau_local` today), `.claude/agents/tableau-tester.md`, `tests/llm_test_run.py`,
  `tests/test_llm_test_run.py` (`tableau-local` there). This repo's `.mcp.json` has no
  Tableau entry.
- Old words in replies, errors and descriptions: `zone` → item, `encoding` → mark
  property, `param` → parameter (XML attribute names in code stay)
- `docs/scope.md`: remove the "Until #245" sentence (`tableau_query_hyper` →
  `query_extract` there is done in step 15)
- `docs/architecture/architecture.md`: tool count 66, module list (`sheet_lookup.py`,
  `worksheet_shelves.py`, `dashboard_items.py`, no `dashboard_layout.py`), tool names,
  rule "named `<verb>_<thing>`" without the prefix, the `ToolInput` rule
- `docs/workbook-structure.md`, `README.md`: final names
- `tests/LLM_TEST_PLAN.md`: `parent_zone_id` in the check of DASH-08 → `container_id`;
  every remaining old name
- `tests/test_mcp_client.py`: measure the tool list and set `TOOL_LIST_LIMIT` to the new
  size plus 5 %

## WHAT

No new functions.

## ALGORITHM

```
search src/, tests/, docs/, README, .claude/agents for: tableau_<tool>, tableau-local,
  tableau_local, zone in reply texts, encoding in descriptions, param in errors
measure _tool_list_size(tools) with SQL on; TOOL_LIST_LIMIT = ceil(size * 1.05)
```

## DATA

Reply and description texts; the description and reply snapshots regenerate.

## TESTS

- `tests/test_mcp_client.py` with the new limit; `tests/test_llm_test_run.py`;
  `tests/test_workbook_structure.py`; reply and description snapshots.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
