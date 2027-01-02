# Step 1: input classes are named after their tool

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_1.md`, and implement step 1. Test
> first. Renaming only: no change in behaviour.

## WHERE

- `src/tableau_local_mcp/tools/*.py`, `models_common.py` (class table in the summary)
- `tests/test_input_models.py`, `tests/test_mcp_client.py`, both snapshot files

## Order

1. **Before any change**, copy `tests/tool_snapshot.json` and
   `tests/description_snapshot.json` to `.scratch/269_*.json` with a scratch probe
   (`shutil.copy`).
2. Add the test below; it fails.
3. `move_symbol`: `ReadWorkbookInput` from `models_common.py` to `tools/workbook_check.py`.
4. `rename_symbol` for all 22 classes in the summary table.
5. By hand: docstrings and strings the tool missed (`params (XInput):`, the annotation
   `-> "HyperTableInput"` in `tools/hyper.py`). Give `CheckWorkbookInput` the docstring
   `"""Input for check_workbook."""`.
6. Regenerate the snapshots: `run_pytest_check` on `tests/test_tool_snapshot.py` with
   `env_vars={"UPDATE_TOOL_SNAPSHOT": "1"}` (it fails on purpose), then rerun without.
7. Compare with a scratch probe (below). Delete the probe and the two copies.
8. Raise `TOOL_LIST_LIMIT` to the size the failing test reports.

## WHAT

```python
def test_params_class_is_named_after_its_tool() -> None:
```

## HOW

In `tests/test_input_models.py`, which already imports `asyncio`, `app`, `server` and `hyper`.

## ALGORITHM

```
hyper.enable_query_tool()                      # covers query_extract
for tool in asyncio.run(app.mcp.list_tools()):
    ref = tool.inputSchema["properties"]["params"]["$ref"]
    expected = "".join(w.title() for w in tool.name.split("_")) + "Input"
    collect tool.name if ref != "#/$defs/" + expected
assert collected == []
```

Snapshot comparison, for both files:

```
text = old copy
text = re.sub(r"\b(Old1|Old2|...)\b", lambda m: MAPPING[m[0]], text)   # the class table
assert json.loads(text) == json.loads(new file)                        # parsed: keys move
```

## DATA

`MAPPING: dict[str, str]`, old class name → new.

## Checks specific to this step

- `tests/reply_snapshot.json` is unchanged. If it or the snapshot comparison differs in more
  than class names and you can't remove the difference, write one line to
  `pr_info/.blocked.txt` and stop.
- File size of `tools/hyper.py` (summary, "File size").

## TESTS

`tests/test_input_models.py`, `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`,
`tests/tools/test_workbook_check_tool.py`, `tests/tools/test_parameters_compact.py`; the whole
suite stays green. Slow/integration tests for this step: none.
