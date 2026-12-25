# Step 4 — Clean-up of `groups_bins.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md` exactly.
> Clean up `src/tableau_local_mcp/tools/groups_bins.py`. Produce exactly one commit, containing only that file.

## Precondition

- `.scratch/probe_36_before.json` and `.scratch/test_probe_36.py` exist. If not, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/groups_bins.py`. This module has no pylint header.

## WHAT / HOW

- Delete the two header lines.
- Imports: `from typing import Optional` → `from typing import Any`; add `from mcp.types import ToolAnnotations`.
- `Optional[str]` → `str | None` (3×).
- `AddGroupInput.groups: dict` → `dict[Any, Any]`. Not `dict[str, Any]`: it would strip whitespace from the keys.
- `tableau_add_group` and `tableau_add_bin`: `annotations=ToolAnnotations(...)` with the same five values (`idempotentHint=False` on both).
- `validate_filepath` (2×) gets the docstring from step 1.
- Leave the existing docstrings unchanged. Fix any other finding without changing behaviour.

## ALGORITHM / DATA

None. The return values stay unchanged.

## TESTS

- Test files written or changed: none in `tests/`. Scratch probe: `.scratch/test_probe_36.py` (run with `env_vars={"PYTHONHASHSEED": "0"}`); its group case uses keys with surrounding spaces.
- Slow or integration tests: none.
- Checks: the project's checks, with pylint run explicitly (issue requirement). Then the probe: no `behaviour` diff, and the `tools` diff within `ALLOWED`. Then `run_pytest_check` on the full suite, then `tests/test_tool_snapshot.py` on its own: both green. Then the formatter, then commit this file only.

Commit message: `refactor(tools): type and lint clean-up of groups_bins.py`
