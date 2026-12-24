# Step 3: MCP client tests

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`).
Create `tests/test_mcp_client.py` with four in-process tests through an MCP client session.
Do not change `server.py`. One commit for this step.

## WHERE

- `tests/test_mcp_client.py` (new)

## WHAT

```python
EXPECTED_TOOL_COUNT = 80

def _call(name: str, args: dict[str, Any]) -> CallToolResult:
    """Call one tool through an in-memory client session; the tool's model goes under "params"."""

def _text(result: CallToolResult) -> str:
    """Join the TextContent blocks of a result."""

def test_list_tools() -> None: ...
def test_read_through_client(twb_path: Path) -> None: ...
def test_write_and_save_through_client(twb_path: Path) -> None: ...
def test_validation_error_reaches_client(tmp_path: Path) -> None: ...
```

## HOW

- Imports: `asyncio`, `Path`, `Any`, `lxml.etree`,
  `from mcp.shared.memory import create_connected_server_and_client_session`,
  `from mcp.types import CallToolResult, TextContent`, `import server`.
- In-process only: `create_connected_server_and_client_session(server.mcp)`; no subprocess, no
  pytest plugin — `asyncio.run` around an inner `async def`.
- Uses the existing `twb_path` fixture (`MINIMAL_TWB`).

## ALGORITHM

```
_call(name, args):
    async def run():
        async with create_connected_server_and_client_session(server.mcp) as session:
            return await session.call_tool(name, {"params": args})
    return asyncio.run(run())
```

Tests:

- `test_list_tools`: same pattern with `await session.list_tools()`;
  `len(result.tools) == EXPECTED_TOOL_COUNT`.
- `test_read_through_client`: `_call("tableau_list_fields", {"filepath": str(twb_path)})` →
  `not result.isError`, `"Amount" in _text(result)`.
- `test_write_and_save_through_client`:
  `_call("tableau_add_calculated_field", {"filepath": ..., "field_name": "Double", "formula": "[Amount] * 2"})`,
  then `_call("tableau_save_workbook", {"filepath": ...})`; both `not isError`; the formulas of
  `etree.parse(str(twb_path))` are `["[Amount] * 2"]`.
- `test_validation_error_reaches_client`:
  `_call("tableau_list_fields", {"filepath": str(tmp_path / "sales.txt")})` → `result.isError`.
  No assertion on the message text (keep error assertions loose).

## DATA

`CallToolResult` from `mcp.types`: `.isError: bool`, `.content: list[TextContent | ...]`.

## TESTS

- Write: `tests/test_mcp_client.py` (4 tests).
- Slow / integration tests: none.
- Expected result: the full suite passes.
- If the validation-error call does not come back with `isError=True`, write one line to
  `pr_info/.blocked.txt` and stop.
