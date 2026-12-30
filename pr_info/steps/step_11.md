# Step 11 (D1): unknown inputs refused in every input model

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 rule 2 and this file.
Implement step 11 only: tests first, then the code, then make every check pass. One commit.

Today about 30 models ignore unknown inputs (list in the issue, rule 2), so an input the
model doesn't know (a typo such as `refline_idd`) is silently dropped. Old input names
are only refused once step 20 renames them. 66 tools.

## WHERE

- `src/tableau_local_mcp/models_common.py`: `ToolInput`
- Every input model under `src/tableau_local_mcp/tools/` and `models_common.py`, nested
  models included (`DashboardZoneInput` of `create_dashboard`): inherit `ToolInput`
  instead of `BaseModel`; drop their own `extra="forbid"`
- New `tests/test_input_models.py`

## WHAT

```python
class ToolInput(BaseModel):
    """Base of every tool input: an input the model doesn't know is refused."""
    model_config = ConfigDict(extra="forbid")
```

A model that sets more config (`str_strip_whitespace=True`) keeps only that in its own
`model_config`; pydantic merges it with the base. Check that merge with a scratch probe
before relying on it.

## ALGORITHM

```
test: for every tool of app.mcp.list_tools() (SQL tool enabled):
  for every definition in inputSchema["$defs"]: assert additionalProperties is False
test: every BaseModel subclass defined in tableau_local_mcp.tools.* is a ToolInput
```

## DATA

The listed schemas gain `"additionalProperties": false` per model; the tool snapshot
changes accordingly. The tool list must stay within `TOOL_LIST_LIMIT`
(`tests/test_mcp_client.py`); it is set anew in step 22 (earlier only by the
limit rule of the summary's chores).

## TESTS

- New `tests/test_input_models.py`: the two tests above, plus one call per formerly lax
  model with an unknown input raising a validation error (parametrized over the models
  of the issue's list, each with an input name no tool has, e.g. `remove_reference_line`
  with `no_such_input`; old input names are checked in step 20, not here).
- Snapshots: `tests/tool_snapshot.json`.
- Slow/integration: `tests/test_mcp_client.py` (tool list size).
