# Step 6 — Clean-up of `filters_datasource.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_6.md` exactly.
> Clean up `src/tableau_local_mcp/tools/filters_datasource.py`. Produce exactly one commit, containing only that file.

## Precondition

- `.scratch/probe_36_before.json` and `.scratch/test_probe_36.py` exist. If not, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/filters_datasource.py`. This module has no pylint header.

## WHAT / HOW

- Delete the two header lines.
- Imports: drop `from typing import List, Optional`; add `from mcp.types import ToolAnnotations`.
- `Optional[X]` → `X | None` (7×). `List[str]` → `list[str]` (2×).
- `tableau_add_datasource_filter`: `annotations=ToolAnnotations(...)` with the same five values.
- `AddDatasourceFilterInput.validate_filepath` gets the docstring from step 1.
- `RemoveDatasourceFilterInput` docstring (client-visible): `"""Input for removing datasource filters."""`
- `tableau_remove_datasource_filter` docstring (`description=` stays unchanged):
  ```
  """Remove datasource filters.

  Returns:
      Markdown confirmation, or a one-line message when nothing matched or on error.
  """
  ```
- Leave the existing docstrings unchanged. Fix any other finding without changing behaviour.

## ALGORITHM / DATA

None. The return values stay unchanged.

## TESTS

- Test files written or changed: none in `tests/`. Scratch probe: `.scratch/test_probe_36.py` (run with `env_vars={"PYTHONHASHSEED": "0"}`).
- Slow or integration tests: none.
- Checks: the project's checks, with pylint run explicitly (issue requirement). Then the probe: no `behaviour` diff, and the `tools` diff within `ALLOWED`. Then `run_pytest_check` on the full suite, then `tests/test_tool_snapshot.py` on its own: both green. Then the formatter, then commit this file only.

Commit message: `refactor(tools): type and lint clean-up of filters_datasource.py`
