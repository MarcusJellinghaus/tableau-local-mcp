# Step 5: Size budget for the tool list

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`) for
issue #105. Steps 1 to 4 are done. Measure, then write the test. One commit.

## WHERE

- `tests/test_mcp_client.py`

## WHAT

```python
TOOL_LIST_LIMIT = <measured size * 1.05, rounded up to the next 100>

def _tool_list_size(tools: list[Tool]) -> int:
    """Characters of all descriptions plus input schemas as compact JSON."""

def test_tool_list_size_budget() -> None: ...
```

## HOW

- Measure the size from a client session (`_list_tools()`) with `hyper.enable_query_tool()`,
  using a scratch probe that prints `_tool_list_size` (or asserts it equals 0 to see the value).
- The issue expects about 76,400 on `0e6af97`; #78 or #103 may have changed it on the base. If the
  measured size is above 85,000, a step has not taken effect: write one line to
  `pr_info/.blocked.txt` and stop.
- Set `TOOL_LIST_LIMIT` to the measured size plus 5%, rounded up to the next 100. A comment
  above it says what it counts and that an issue which adds text on purpose raises the limit in
  the same PR.

## ALGORITHM

```
size = sum(
    len(tool.description or "") + len(json.dumps(tool.inputSchema, separators=(",", ":")))
    for tool in tools
)
```

Annotations, names and output schemas don't count.

## DATA

`int`: characters. The test asserts `size <= TOOL_LIST_LIMIT` and that the list has
`EXPECTED_TOOL_COUNT + 1` tools, so the budget always covers all 80.

## TESTS

`tests/test_mcp_client.py`: `test_tool_list_size_budget` as above.

Slow or integration tests: none beyond the in-memory client sessions in this file.

## Docs

None beyond steps 1 to 4.
