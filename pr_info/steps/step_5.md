# Step 5 — `extra="forbid"` on the three add models

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_5.md` with TDD. Write
> the failing test first, then add the model config, regenerate the tool snapshot, then
> commit once.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_objects.py` (from step 4):
  `AddDashboardObjectInput`, `AddDashboardFilterInput`, `AddDashboardContainerInput`
- new test file `tests/tools/test_dashboard_place.py`

## WHAT

```python
model_config = ConfigDict(extra="forbid")
```

on each of the three models. A mistyped key, such as `parent_zone` or `paramter_name`, then
fails validation instead of being ignored.

## HOW

- Import `ConfigDict` from pydantic.
- Don't add `str_strip_whitespace`: it would change how the existing inputs behave.
- Regenerate `tests/tool_snapshot.json` (and the description snapshot it writes) with
  `UPDATE_TOOL_SNAPSHOT=1`, review the diff, and rerun without the variable.

## ALGORITHM

None.

## DATA

Unchanged replies.

## TESTS

- `tests/tools/test_dashboard_place.py` (new): parametrize over the three models.
  `Model.model_validate({... valid fields ..., "unknown_key": 1})` raises
  `pydantic.ValidationError`.
- `tests/test_tool_snapshot.py` (snapshot regenerated).
- `tests/test_mcp_client.py`: the tool list stays under `TOOL_LIST_LIMIT`. If it doesn't,
  follow the tool-list rule in `summary.md` (section "Tool list") before writing one line to
  `pr_info/.blocked.txt` and stopping.
