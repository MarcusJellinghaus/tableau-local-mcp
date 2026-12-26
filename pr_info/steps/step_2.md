# Step 2: `list_tools` override — drop generated titles and model descriptions

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) for
issue #105. Step 1 is done. Write the tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/app.py`
- `tests/test_mcp_client.py`
- `docs/architecture/architecture.md`

## WHAT

```python
async def list_tools(self) -> list[Tool]:          # method of TableauFastMCP
    """List the tools with the compact schema the client gets."""

def _compact_schema(node: Any, is_def: bool = False) -> Any:
    """Return a copy of a JSON schema node without generated entries."""
```

`Tool` is `mcp.types.Tool`.

## HOW

- `FastMCP.__init__` binds `self.list_tools` as the protocol handler, so the override is what
  clients get; `app.mcp.list_tools()` in tests gets it too.
- `list_tools` returns
  `[tool.model_copy(update={"inputSchema": _compact_schema(tool.inputSchema)}) for tool in await super().list_tools()]`.
- `_compact_schema` always builds new dicts and lists, so the registered tools' `parameters`
  are never changed. No `deepcopy`.

## ALGORITHM

```
list   -> [_compact_schema(item) for item in node]
dict   -> for key, value:
    "properties" / "$defs" -> keep every name; value per name = _compact_schema(schema, is_def=(key == "$defs"))
    "title", or "description" when is_def -> drop
    "default" -> keep value as is (data, not schema)
    else -> _compact_schema(value)
other  -> node unchanged
```

`is_def` is true only for the dict of a `$defs` entry itself, never for nodes below it.

## DATA

Before → after for one property: `{"title": "Filepath", "type": "string", "minLength": 1,
"description": "…"}` → `{"type": "string", "minLength": 1, "description": "…"}`. Parameter
descriptions and the parameters named `title` and `description` stay. Annotations (with their
`title`) are untouched.

## TESTS

`tests/test_mcp_client.py`, written first:

- Helper `_input_properties(tool) -> dict[str, Any]`: resolves
  `tool.inputSchema["properties"]["params"]["$ref"]` in `$defs` and returns its `properties`.
- `test_no_generated_titles_or_model_descriptions` (fails before): with `hyper.enable_query_tool()`,
  a small test-local walker over each listed `inputSchema` finds no `title` key and no
  `description` on a `$defs` entry. It skips names under `properties` / `$defs` and doesn't walk
  `default`.
- `test_parameters_named_title_and_description_stay`: `"title"` is in `_input_properties` of
  `tableau_create_dashboard`, `tableau_modify_dashboard`, `tableau_create_worksheet`,
  `tableau_modify_worksheet` and `tableau_set_axis`; `"description"` is in that of
  `tableau_set_field_description`.

`tests/tool_snapshot.json` doesn't change in this step: `_strip` in
`tests/test_tool_snapshot.py` already removes `title` and `description`. If the snapshot tests
fail after this step, write one line to `pr_info/.blocked.txt` and stop.

Slow or integration tests: none beyond the in-memory client sessions in this file.

## Docs

`docs/architecture/architecture.md`, new section "## Tool list sent to clients": `list_tools`
sends copies; the input schemas lose the generated `title` entries and the descriptions of the
input models; the registered tools stay unchanged and the tool's pydantic model checks the
arguments.
