# Step 2: Clean up `field_dependencies.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file, then implement step 2 only.
> If `.scratch/test_probe_32.py` is missing, create it from the summary. Run the
> probe before editing: it writes the baseline if missing, or confirms it. Make the
> changes below, re-run the probe and the checks listed in the summary's "Per-step
> checks", then commit only `src/tableau_local_mcp/tools/field_dependencies.py`.

## WHERE

- `src/tableau_local_mcp/tools/field_dependencies.py`

## WHAT

No signatures change:

- `FieldDependenciesInput.validate_filepath(cls, v: str) -> str`: docstring only.
- `tableau_get_field_dependencies(params: FieldDependenciesInput) -> str`: changes
  to the decorator and the body, listed under HOW.
- Nested `_text_contains_field(text: str) -> bool`: the loop becomes `any(...)`.

## HOW

1. **Test first.** Run the probe before any edit. If a baseline exists and the probe
   fails, write one line to `pr_info/.blocked.txt` and stop.
2. Delete the two header lines `# mypy: ignore-errors` and `# ruff: noqa: D102, SIM110`.
3. Add `from mcp.types import ToolAnnotations`. Change the decorator to
   `ToolAnnotations(title="Trace Field Dependencies", readOnlyHint=True,
   destructiveHint=False, idempotentHint=True, openWorldHint=False)`.
4. Add the shared `validate_filepath` docstring from the summary.
5. SIM110: rewrite `_text_contains_field` as shown under ALGORITHM. Keep the
   `if not text` guard.
6. mypy `str | bytes`: in the three `for attr_val in ….attrib.values():` loops
   (encodings, sets/groups, actions), change `_text_contains_field(attr_val)` to
   `_text_contains_field(str(attr_val))`.
7. Re-run the probe, then run the per-step checks.

If the probe fails after the change and only a behaviour change would fix it,
write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

```python
def _text_contains_field(text: str) -> bool:
    if not text:  # stays: an empty variant would match every empty attribute
        return False
    text_lower = text.lower()
    return any(v.lower() in text_lower for v in field_variants)
```

## DATA

The return value (a Markdown string) is unchanged. `field_variants` stays a `set`
of `str`.

## TESTS

- No new or changed committed tests; the test count is unchanged.
- The scratch probe `.scratch/test_probe_32.py` covers this module. Its workbook
  includes the column without `name`, empty attributes, encodings, a set and an
  action.
- Existing tests that cover this step: `tests/test_tool_snapshot.py`, run on its own
  and in the full suite.
- Slow or integration tests: none.

## Commit

`refactor(tools): type and lint clean-up of field_dependencies`
