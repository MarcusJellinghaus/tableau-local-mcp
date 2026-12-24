# Summary: Baseline tests for the 80 tools (#6)

## Goal

Guard the coming refactoring (src layout, split of `server.py` into modules, #7) with tests that
notice any behaviour or schema change. **No change to `server.py`.**

## Architectural / design changes

The server is unchanged. The test suite gains three layers, each in its own file:

| Layer | File | Guards against |
|-------|------|----------------|
| Round trips | `tests/test_round_trips.py` | an edit that no longer reaches disk, a lost `.bak`, a `.twbx` save that damages the `.hyper` extract |
| Schema snapshot | `tests/test_tool_snapshot.py` + `tests/tool_snapshot.json` | a tool that disappears, is renamed, or changes its input schema or annotations |
| MCP client | `tests/test_mcp_client.py` | breakage in the FastMCP layer: registration, argument wrapping (`{"params": ...}`), validation errors reaching the client as `isError=True` |

Design decisions (KISS):

- **`RICH_TWB` is derived from `MINIMAL_TWB`**: `<worksheets />` replaced by one worksheet
  `Sheet 1` with an empty `<table />`. That is all the dashboard and colour-palette tools need.
  `MINIMAL_TWB` stays byte-for-byte unchanged.
- **One `.hyper` builder** (`_write_credit_hyper`) shared by the existing function-scoped
  `credit_limit_hyper` and the new session-scoped `session_credit_hyper`. The session file is
  never modified: tests zip it into their own `.twbx` in `tmp_path`.
- **Round trips are one parametrized test** over a table of cases (tool function, input model,
  arguments, XPath of the expected edit), plus one separate `.twbx` + Hyper test. A helper saves
  once and checks for exactly one `.bak` holding the original bytes; "reload" is a fresh
  `lxml` parse of the saved file.
- **`tableau_create_worksheet` is broken today**: it reads `params.measure_filter`, which
  `CreateWorksheetInput` does not define, so every call returns
  `Error creating worksheet: AttributeError ...`. The issue forbids fixes, so its case is marked
  `xfail(strict=True)`; once the bug is fixed the case passes, strict xfail turns that into a
  failure, and the marker must be removed. The fix will also add `measure_filter` to the schema,
  so the snapshot is regenerated in that fix commit. The bug gets its own issue, filed in
  step 0 (below) before step 1's xfail lands; the xfail `reason` names that issue, so the
  xfail is not the only record of the bug.
- **Snapshot is a dict keyed by tool name**: `{name: {"inputSchema": ..., "annotations": ...}}`,
  written with `json.dumps(indent=2, sort_keys=True)`, so `sort_keys` gives the order by name.
  The test compares parsed JSON, not text, so CRLF checkouts on Windows don't matter.
  Descriptions and `outputSchema` are excluded.
- **Regenerate path**: `UPDATE_TOOL_SNAPSHOT=1` writes the file, then fails on purpose. The
  snapshot is never written by hand.
- **Title guard is a unit test of `_strip`** on a small dict, so it cannot be broken by a later
  edit of any one tool.
- **Style stays as today**: `import server`, `server.<name>`, `asyncio.run(...)`, no new pytest
  plugin. All workbook files are built at test time in `tmp_path`.

## Files

Modified:

- `tests/conftest.py` — `RICH_TWB`, `_write_credit_hyper`, fixtures `rich_twb_path`,
  `session_credit_hyper`, `rich_twbx_path`; `credit_limit_hyper` uses the shared builder.

Created:

- `tests/test_round_trips.py`
- `tests/test_tool_snapshot.py`
- `tests/tool_snapshot.json` (generated, never hand-edited)
- `tests/test_mcp_client.py`

Not touched: `server.py`, `tests/test_server.py`, `.github/workflows/ci.yml` (the `unit-tests`
job already runs `python -m pytest -rs tests`). No `tests/fixtures/` folder.

## Steps

0. File the bug issue — owner: the supervisor of the implementation run, before step 1 starts.
   With `github_issue_create` in `MarcusJellinghaus/tableau-local-mcp`, label `bug`: title
   "tableau_create_worksheet fails: CreateWorksheetInput has no measure_filter", body naming
   `params.measure_filter` read in `tableau_create_worksheet` and the
   `Error creating worksheet: AttributeError ...` reply, and that the fix must regenerate
   `tests/tool_snapshot.json` and remove the strict xfail in `tests/test_round_trips.py`.
   Hand the issue number to step 1. No commit.
1. Fixtures + round-trip tests — [step_1.md](./step_1.md)
2. Tool schema snapshot — [step_2.md](./step_2.md)
3. MCP client tests — [step_3.md](./step_3.md)
