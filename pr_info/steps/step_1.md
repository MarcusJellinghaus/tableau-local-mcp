# Step 1: Clean up `custom_sql.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file, then implement step 1 only.
> Create the verification probe from the summary if it doesn't exist. Run it to
> write or confirm the baseline, then make the changes below. Re-run the probe and
> the checks listed in the summary's "Per-step checks", then commit only
> `src/tableau_local_mcp/tools/custom_sql.py`.

## WHERE

- `src/tableau_local_mcp/tools/custom_sql.py`
- Scratch only, never committed: `.scratch/test_probe_32.py` and
  `.scratch/probe_32_baseline.json`

## WHAT

No signatures change:

- `CustomSqlInput.validate_filepath(cls, v: str) -> str`: docstring only.
- `tableau_list_custom_sql(params: CustomSqlInput) -> str`: decorator only.

## HOW

1. **Test first.** Create `.scratch/test_probe_32.py` as specified in the summary
   ("Verification probe"), including the workbook XML. Run it once. The first run
   writes the baseline, and a second run must pass.
2. Delete the two header lines `# mypy: ignore-errors` and `# ruff: noqa: D102`.
3. Add `from mcp.types import ToolAnnotations`.
4. In `@mcp.tool(...)`, change `annotations={...}` to `ToolAnnotations(title="List
   Custom SQL Queries", readOnlyHint=True, destructiveHint=False,
   idempotentHint=True, openWorldHint=False)`.
5. Add the shared `validate_filepath` docstring from the summary.
6. Re-run the probe, then run the per-step checks.

If the probe fails after the change and only a behaviour change would fix it,
write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

Probe (`test_probe_32.py`, one test function):

```
write probe.twb (summary XML) to tmp_path
dump = sorted model_dump(mode="json") of app.mcp.list_tools()
outputs = {tool name: asyncio.run(tool(Model(filepath=..., ...)))} for the 3 tools
assert no output starts with "Error"
current = {"dump": dump, "outputs": outputs}
if baseline missing: write current to baseline; else: assert current == baseline
```

## DATA

- Baseline JSON: `{"dump": [<tool dict>, ...], "outputs": {"tableau_list_custom_sql": str, ...}}`.
- Tool return values stay unchanged (Markdown strings).

## TESTS

- No new or changed committed tests; the test count is unchanged.
- The scratch probe `.scratch/test_probe_32.py` is the behaviour test for this step.
- Existing tests that cover this step: `tests/test_tool_snapshot.py`, run on its own
  and in the full suite.
- Slow or integration tests: none. The project registers no markers.

## Commit

`refactor(tools): type and lint clean-up of custom_sql`
