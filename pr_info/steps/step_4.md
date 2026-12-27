# Step 4: Every parameter has a description

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`) only. Write the
test first and see it fail on `datasource_name` of `tableau_create_combo_chart`, then add the
description. One commit.

## WHERE

- `tests/test_tool_snapshot.py` — collector function and new test
- `src/tableau_local_mcp/tools/worksheets_combo.py` — `datasource_name` field

## WHAT

In `tests/test_tool_snapshot.py`:

```python
def _parameter_descriptions(schema: dict[str, Any]) -> dict[str, str | None]:
    """{"Model.field": description or None} for every property of the schema's $defs.

    The outer `params` property sits outside $defs and is skipped.
    """

def test_every_parameter_has_a_description() -> None: ...
```

In `worksheets_combo.py`:

```python
datasource_name: str | None = Field(
    default=None, description="Datasource name (auto-selected if only one)"
)
```

(The same short text other tools use; `_find_datasource` auto-selects a single datasource.)

## HOW

The test reads the tool list as clients get it: `hyper.enable_query_tool()`, then
`asyncio.run(app.mcp.list_tools())`, and collects `_parameter_descriptions(tool.inputSchema)` per tool.

## ALGORITHM

```
missing = []
for tool in listed tools:
    for key, text in _parameter_descriptions(tool.inputSchema).items():
        if not text: missing.append(f"{tool.name}: {key}")
assert missing == []
```

## DATA

`_parameter_descriptions` returns e.g. `{"CreateComboChartInput.datasource_name": None, ...}`.

## TESTS

- New `test_every_parameter_has_a_description` in `tests/test_tool_snapshot.py`.
- Before the fix it must report exactly `tableau_create_combo_chart: CreateComboChartInput.datasource_name`.
  If it reports any other parameter, write one line to `pr_info/.blocked.txt` and stop.
- The tool list budget (`TOOL_LIST_LIMIT` in `tests/test_mcp_client.py`) must still pass.

Slow or integration tests: none.
