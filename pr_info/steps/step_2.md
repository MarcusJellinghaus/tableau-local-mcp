# Step 2: Clean up `sets.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_2.md`).
> Remove the exception header from `src/tableau_local_mcp/tools/sets.py` and fix its
> findings as described below, without changing behaviour or client-visible text.
> Verify with the scratch probe from step 1, run the formatter, and make exactly one
> commit containing only `sets.py`.

## Precondition

- `.scratch/probe_31/baseline.txt` and `.scratch/test_probe_31.py` exist. If not, write
  one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/sets.py`

## WHAT

- Delete the three header lines.
- `from mcp.types import ToolAnnotations`; 3 decorators → `ToolAnnotations(...)`, same values.
- `Optional[X]` → `X | None` (5×), `List[str]` → `list[str]`; drop `from typing import List, Optional`.
- Validator docstrings (2× `validate_filepath`), same form as step 1:
  summary line, `Returns:` (the unchanged path), `Raises:` (`ValueError`).
- F541 (2×, in `tableau_list_sets`): `f"- **Type:** Manual set"` and `f"- **Type:** Bin"`
  → plain strings, same text.
- Fix anything else that fires once the header is gone.

## HOW

Decorator shape:

```python
@mcp.tool(
    name="tableau_add_set",
    annotations=ToolAnnotations(
        title="Add a Set",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
```

## ALGORITHM

None (mechanical edits).

## DATA

Unchanged: tool return strings, model schemas.

## TESTS

- Test files to write or change: none (scratch probe only).
- Tests exercising this step: `tests/test_round_trips.py` (`tableau_add_set`),
  `tests/test_tool_snapshot.py`.
- Probe passes against the baseline.
