# Step 1: Wrapper at registration

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`):
wrap every tool in `TableauFastMCP.add_tool` with `wrap_tool` from mcp-coder-utils. Write
the tests first, then the code. One commit.

## Precondition

`from mcp_coder_utils.tool_wrapper import ToolFailure, wrap_tool` must work in the
project's environment. If it fails: write one line to `pr_info/.blocked.txt` and stop.
Don't copy the wrapper.

## WHERE

- `src/tableau_local_mcp/app.py`
- `tests/test_tool_wrapper.py` (new)

## WHAT

```python
from mcp.server.fastmcp.exceptions import ToolError
from mcp_coder_utils.tool_wrapper import wrap_tool

class TableauFastMCP(FastMCP):
    def add_tool(
        self, fn: Callable[..., Any], name: str | None = None, *args: Any, **kwargs: Any
    ) -> None:
        """Register fn wrapped by wrap_tool, without structured output. ..."""
```

## HOW

- `@mcp.tool(...)` calls `self.add_tool(fn, name=..., ...)` and returns the plain `fn`;
  `enable_query_tool()` calls `mcp.add_tool(tableau_query_hyper, name=...)`. Both pass
  through the override, so nothing changes in the tool modules.
- `ToolError` is imported in `app.py` only.
- Docstring of `add_tool`: say that the function is wrapped (failures as `ToolError`, one
  log line per call) and that structured output is off.

## ALGORITHM

```
kwargs["structured_output"] = False
wrapped = wrap_tool(fn, error_class=ToolError, name=name or fn.__name__)
super().add_tool(wrapped, name, *args, **kwargs)
```

## DATA

No new data. A registered `Tool.fn` is now the wrapper; `Tool.fn.__wrapped__` is the
module function.

## TESTS

`tests/test_tool_wrapper.py` (new). Use a fresh `TableauFastMCP("test")` with three small
async test tools taking one argument (`marker: str`) for the first two tests:

- `ok` returns text; `fails` raises `ToolFailure("failure-message")`; `crashes` raises
  `RuntimeError("crash-message")`.
- **isError through a client session** (`create_connected_server_and_client_session`):
  `ok` → `isError` false; `fails` → `isError` true and the text contains
  `failure-message`; `crashes` → `isError` true.
- **Log lines** (`caplog` at INFO): each call gives exactly one record from logger
  `mcp_coder_utils.tool_wrapper` naming the tool; none of the records contains the
  argument value or `failure-message` / `crash-message`; the `fails` record names
  `ToolFailure`, the `crashes` record names `RuntimeError`.
- **Tool list unchanged** on the real `app.mcp` with `hyper.enable_query_tool()`: register
  each tool's `tool.fn.__wrapped__` on a plain `FastMCP("plain")` with the same `name`,
  `title`, `description`, `annotations` and `structured_output=False`; the
  `model_dump()` of `FastMCP.list_tools(app.mcp)` equals that of `plain.list_tools()`.
  Also assert every registered `tool.fn` has `__wrapped__` (the wrapper is applied).
- **Argument validation errors are not logged**: calling `ok` without `marker` gives
  `isError` true and no record from `mcp_coder_utils.tool_wrapper`.

Existing: `tests/test_tool_snapshot.py` and `tests/test_mcp_client.py` must pass unchanged.

Slow or integration tests: none.
