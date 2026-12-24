# Step 2: Tool schema snapshot

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`).
Create `tests/test_tool_snapshot.py`, then generate `tests/tool_snapshot.json` with the
regenerate run described below — never write or edit the JSON by hand. Do not change
`server.py`. One commit for this step, containing the test file and the generated JSON.

## WHERE

- `tests/test_tool_snapshot.py` (new)
- `tests/tool_snapshot.json` (new, generated)

## WHAT

```python
SNAPSHOT = Path(__file__).with_name("tool_snapshot.json")
_ANNOTATION_KEYS = {"description", "title"}

def _strip(node: Any) -> Any:
    """Drop 'description' and 'title' keys recursively; keys under 'properties' are parameter names and stay."""

def _current() -> dict[str, Any]:
    """{tool name: {"inputSchema": stripped schema, "annotations": dict or None}} from server.mcp.list_tools()."""

def test_tools_match_snapshot() -> None: ...

def test_strip_keeps_parameter_named_title() -> None: ...

def test_schema_change_breaks_snapshot() -> None: ...
```

`_strip` is a copy of mcp-workspace's `_strip` in `tests/toolset/test_tool_schema_snapshot.py`
(read it with `read_reference_file`, reference `mcp-workspace`).

## HOW

- Imports: `asyncio`, `copy`, `json`, `os`, `Path`, `Any`, `pytest`, `import server`.
- Annotations: `tool.annotations.model_dump(exclude_none=True) if tool.annotations else None`
  (the annotation `title` is kept — `_strip` is applied to `inputSchema` only).
- Descriptions and `outputSchema` are not part of the snapshot.

## ALGORITHM

```
test_tools_match_snapshot:
    current = _current()
    if os.environ.get("UPDATE_TOOL_SNAPSHOT") == "1":
        SNAPSHOT.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        pytest.fail("Wrote tests/tool_snapshot.json: review the diff, then rerun without UPDATE_TOOL_SNAPSHOT.")
    assert current == json.loads(SNAPSHOT.read_text(encoding="utf-8"))
```

`test_strip_keeps_parameter_named_title`:

```python
schema = {
    "title": "Model", "description": "d",
    "properties": {"title": {"title": "Title", "description": "t", "type": "string"}},
    "$defs": {"Zone": {"title": "Zone", "properties": {}}},
}
assert _strip(schema) == {
    "properties": {"title": {"type": "string"}},
    "$defs": {"Zone": {"properties": {}}},
}
```

`test_schema_change_breaks_snapshot` (the guard: a changed input schema must not match):

```python
changed = copy.deepcopy(_current())
schema = changed["tableau_save_workbook"]["inputSchema"]
schema["$defs"]["SaveWorkbookInput"]["properties"]["filepath"]["minLength"] = 2
assert changed != json.loads(SNAPSHOT.read_text(encoding="utf-8"))
```

## DATA

`tests/tool_snapshot.json`: one JSON object with 80 keys (tool names, sorted by `sort_keys`):

```json
{
  "tableau_add_alias": {
    "annotations": {"destructiveHint": false, "idempotentHint": true, "openWorldHint": false, "readOnlyHint": false, "title": "Add Aliases to a Field"},
    "inputSchema": {"$defs": {...}, "properties": {"params": {"$ref": "#/$defs/AddAliasInput"}}, "required": ["params"], "type": "object"}
  },
  "tableau_create_dashboard": {"annotations": null, "inputSchema": {...}}
}
```

## TESTS

- Write: `tests/test_tool_snapshot.py` (3 tests).
- Slow / integration tests: none.
- TDD sequence:
  1. Run `tests/test_tool_snapshot.py`: `test_tools_match_snapshot` and
     `test_schema_change_breaks_snapshot` fail (no JSON yet), the `_strip` test passes.
  2. Run it with environment variable `UPDATE_TOOL_SNAPSHOT=1`: `test_tools_match_snapshot`
     writes the JSON and fails with the message.
  3. Run it again without the variable: all three tests pass. The JSON has 80 keys; 39 have
     non-null `annotations`.
- If `test_schema_change_breaks_snapshot` fails after step 3 (the changed key path does not
  exist, or the change goes unnoticed), write one line to `pr_info/.blocked.txt` and stop.
- The full suite passes.
