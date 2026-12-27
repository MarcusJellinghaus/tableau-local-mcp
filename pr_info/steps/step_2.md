# Step 2: `tableau_query_hyper` texts

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only. Change
the tests first and see them fail, then implement. One commit.

## WHERE

- `src/tableau_local_mcp/tools/hyper.py` (`HyperQueryInput.limit`, `tableau_query_hyper`)
- `tests/test_server.py` (around the assertion `5 rows, limited to 5; increase limit for more`)
- `tests/tools/test_hyper_compact.py` (`test_query_limit_reached_is_said`)

## WHAT

- Count line when the limit is reached, from
  `f", limited to {params.limit}; increase limit for more"` to
  `f", limited to {params.limit}; for more, aggregate or page with LIMIT/OFFSET"`.
- `limit` field description, replacing the current one:
  `"Maximum number of rows, default 100, max 10000; a reply shows at most 1,000 lines."`
- The `limit` parameter itself (default 100, `ge=1`, `le=10000`) stays.

## HOW

Two string edits in `hyper.py`. If the docstring of `tableau_query_hyper` repeats the old advice,
align it; keep it short (the tool list budget in `tests/test_mcp_client.py` applies).

## ALGORITHM

None.

## DATA

Last line of a limited reply: `100 rows, limited to 100; for more, aggregate or page with LIMIT/OFFSET`.

## TESTS

- `tests/test_server.py`: expect `5 rows, limited to 5; for more, aggregate or page with LIMIT/OFFSET`.
- `tests/tools/test_hyper_compact.py`: expect
  `3 rows, limited to 3; for more, aggregate or page with LIMIT/OFFSET`.
- `tests/test_tool_snapshot.py` is unaffected (descriptions are stripped there).

Slow or integration tests: none (no markers); the changed tests start a local Hyper process.
