# Step 2: Tool schema snapshot

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`).
Create `tests/test_tool_snapshot.py`, then generate `tests/tool_snapshot.json` with the
regenerate run described below — never write or edit the JSON by hand. Do not change
`server.py` (except the temporary, reverted change in the verification below). One commit for
this step, containing the test file and the generated JSON.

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
```

`_strip` is a copy of mcp-workspace's `_strip` in `tests/toolset/test_tool_schema_snapshot.py`
(read it with `read_reference_file`, reference `mcp-workspace`).

## HOW

- Imports: `asyncio`, `json`, `os`, `Path`, `Any`, `pytest`, `import server`.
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

- Write: `tests/test_tool_snapshot.py` (2 tests).
- Slow / integration tests: none.
- TDD sequence:
  1. Run `tests/test_tool_snapshot.py`: `test_tools_match_snapshot` fails (no JSON yet), the `_strip` test passes.
  2. Run it with environment variable `UPDATE_TOOL_SNAPSHOT=1`: it writes the JSON and fails with the message.
  3. Run it again without the variable: both tests pass. The JSON has 80 keys; 39 have non-null `annotations`.
- Verify the guard: temporarily change one input constraint in `server.py` (e.g. `min_length=1` →
  `min_length=2` on `SaveWorkbookInput.filepath`), run the snapshot test — it must fail — then
  revert, and confirm `git diff server.py` is empty. If the test does not fail, write one line to
  `pr_info/.blocked.txt` and stop.
- The full suite passes.
