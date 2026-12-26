# Step 1: `FastMCP` subclass with plain replies

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) for
issue #105. Write the tests first, then the code. One commit: tests, implementation, docs.

## WHERE

- `src/tableau_local_mcp/app.py`
- `pyproject.toml`
- `tests/test_mcp_client.py`
- `docs/architecture/architecture.md`

## WHAT

```python
class TableauFastMCP(FastMCP):
    """FastMCP that registers every tool without structured output."""

    def add_tool(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        """Register fn as a tool whose reply is sent once, as text only."""

mcp = TableauFastMCP("tableau_local_mcp")
```

## HOW

- `FastMCP.tool()` (the `@mcp.tool` decorator) calls `self.add_tool(fn, name=..., ...)` with
  keyword arguments only; `tools/hyper.py` calls `mcp.add_tool(fn, name=..., annotations=...)`.
  So `add_tool(self, fn, *args, **kwargs)` covers both ways; `*args` also forwards positional
  arguments and keeps pylint's `arguments-differ` (W0221) quiet. No tool module changes.
- The existing `NullHandler` line stays before the instance is created.
- If strict mypy refuses the subclass because `FastMCP` is `Any` (mcp ships no `py.typed`), put
  `# type: ignore[misc]  # mcp ships no type information` on the class line. No pyproject
  override.
- `pyproject.toml`: `"mcp>=1.0.0,<2"` → `"mcp>=1.21.1,<2"`.

## ALGORITHM

```
add_tool(fn, *args, **kwargs):
    kwargs["structured_output"] = False
    super().add_tool(fn, *args, **kwargs)
```

## DATA

Each listed tool has `outputSchema is None`. A call returns a `CallToolResult` with the text in
`content` and `structuredContent is None`.

## TESTS

`tests/test_mcp_client.py`, written first (both fail before the change):

- `test_tools_have_no_output_schema`: `hyper.enable_query_tool()`, then every tool from
  `_list_tools()` has `outputSchema is None`.
- `test_reply_has_no_structured_copy`: `_call("tableau_list_fields", {"filepath": str(twb_path)})`
  is not an error, holds "Amount", and has `structuredContent is None`.

Existing tests keep passing unchanged, `tests/test_tool_snapshot.py` included (the snapshot
holds no output schemas).

Slow or integration tests: none beyond the in-memory client sessions in this file.

## Docs

`docs/architecture/architecture.md`, bullet for `app.py`: "the `FastMCP` subclass and instance
the tools register on. Its `add_tool` registers every tool without structured output, so a
reply is sent once, as text."
