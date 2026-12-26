# Step 2: Guard tests

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`):
add `tests/test_tool_failures.py` with the source scan, the client-session failure table
and the temporary `_NOT_CONVERTED` set, and make `tests/test_failed_calls.py` and the
multi-module test sets listed below accept a raised `ToolFailure`. Tests only, no source
change. One commit.

## WHERE

- `tests/test_tool_failures.py` (new)
- `tests/test_failed_calls.py`
- `tests/test_project_dir.py`, `tests/test_xml_helpers.py`, `tests/test_name_lookups.py`

## WHAT

`tests/test_tool_failures.py`:

```python
PACKAGE = Path(tableau_local_mcp.__file__).parent

# Tool modules not yet converted to ToolFailure; each module step deletes its entries.
_NOT_CONVERTED: set[str] = {<all 28 module names in tableau_local_mcp/tools>}

# (module, tool name, arguments without filepath, part of the expected message)
CLIENT_CASES: list[tuple[str, str, dict[str, Any], str]] = []

def _error_literals(tree: ast.AST) -> list[int]: ...          # line numbers
def _exception_handlers_returning(tree: ast.AST) -> list[int]: ...

def test_no_error_text(...) -> None: ...                        # parametrized per .py file
def test_no_except_exception_returns_text(...) -> None: ...     # parametrized per .py file
@pytest.mark.parametrize(... CLIENT_CASES ...)
def test_failure_reaches_client_as_error(twb_path, module, tool, args, expected) -> None: ...
def test_every_converted_module_has_a_client_case() -> None: ...
```

## HOW

- Scan every `*.py` under `PACKAGE` (core modules included); skip
  `tools/<name>.py` while `<name>` is in `_NOT_CONVERTED`. Parametrize with the relative
  path as the id.
- The client test calls `session.call_tool(tool, {"params": {"filepath": str(twb_path),
  **args}})` through `create_connected_server_and_client_session(app.mcp)`, as
  `tests/test_mcp_client.py` does; import `tableau_local_mcp.server` so all tools are
  registered. A row may give its own `filepath` in `args` (e.g. a missing `.hyper`); then
  it wins. Before the call, run `hyper.enable_query_tool()` when the tool is
  `tableau_query_hyper`.
- While `CLIENT_CASES` is empty, pytest skips the parametrized test (empty parameter
  set); that is expected.
- `tests/test_failed_calls.py`: `test_failed_call_leaves_cache_unchanged` runs the call
  through a helper `_outcome(tool, model, args, path) -> str | None`: the reply, or None
  when the tool raised `ToolFailure`. For `expected is None` assert
  `reply is None or reply.startswith("Error")` (the `Error` alternative goes in step 14);
  otherwise `reply == expected`. The cache check stays as it is. The setup calls stay as
  they are.
- The same transitional outcome for the other test sets that run failing calls of tools
  from several modules: `tests/test_project_dir.py::test_all_tools_with_a_filepath_refuse_outside_paths`,
  `tests/test_xml_helpers.py::test_name_only_a_copy_uses_is_an_error_and_changes_nothing`
  and the dashboards, dashboard_tree and annotations rows of
  `tests/test_name_lookups.py` (`test_not_found_lists_nameless_worksheet`,
  `test_name_with_apostrophe`). Each call gives a text: the `ToolFailure` message when the
  tool raised, else the reply, which must start with `Error`. The existing message checks
  (project folder named, `Worksheet '…' not found.`, `Available: …`) run on that text; a
  whole-reply comparison compares the text without the `Error: ` prefix. Success rows stay
  as they are. The `Error` alternative goes in step 14.

## ALGORITHM

```
_error_literals: for node in ast.walk(tree):
    text = node.value if Constant str, or first Constant part of a JoinedStr
    if text.startswith("Error"): record node.lineno
_exception_handlers_returning: for handler in ast.walk(tree) of type ExceptHandler:
    names = handler.type as Name or Tuple of Names
    if "Exception" in names and any Return in ast.walk(handler): record handler.lineno
coverage test: converted = {m.name for m in pkgutil.iter_modules(tools.__path__)} - _NOT_CONVERTED
    assert converted <= {row[0] for row in CLIENT_CASES}
```

## DATA

Scan tests fail with the list of `file:line` entries found.

## TESTS

- `tests/test_tool_failures.py` as above. With all tool modules in `_NOT_CONVERTED` the
  scan covers only the core modules, which already pass; the coverage test passes with an
  empty table.
- `tests/test_failed_calls.py` as above.
- `tests/test_project_dir.py`, `tests/test_xml_helpers.py`, `tests/test_name_lookups.py`:
  the listed tests accept a raised `ToolFailure` or an `Error` reply, as above; they pass
  before and after each module step.

Slow or integration tests: none.
