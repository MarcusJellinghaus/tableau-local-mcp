# Step 3 — Clean-up of `field_organization.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md` exactly.
> Clean up `src/tableau_local_mcp/tools/field_organization.py`. Produce exactly one commit, containing only that file.

## Precondition

- `.scratch/probe_36_before.json` and `.scratch/test_probe_36.py` exist. If not, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/field_organization.py`

## WHAT / HOW

- Delete the three header lines.
- Imports: `from typing import List, Optional` → `from typing import Any`; add `from mcp.types import ToolAnnotations`.
- `Optional[str]` → `str | None` (4×). `List[str]` → `list[str]`.
- `AddAliasInput.aliases: dict` → `dict[Any, Any]`. Not `dict[str, Any]`: it would strip whitespace from the keys.
- `tableau_add_alias` and `tableau_organize_folders`: `annotations=ToolAnnotations(...)` with the same five values.
- `validate_filepath` (2×, in `AddAliasInput` and `OrganizeFoldersInput`) gets the docstring from step 1.
- `validate_role`:
  ```
  """Check that the role is 'dimensions' or 'measures'.

  Returns:
      The unchanged role.

  Raises:
      ValueError: If the role is anything else.
  """
  ```
- `AddTableCalculationInput` docstring (client-visible): `"""Input for adding a table calculation field to a datasource."""`
- `tableau_add_table_calculation` docstring (`description=` stays unchanged):
  ```
  """Add a table calculation field to a datasource.

  Returns:
      Markdown confirmation, or a one-line error message.
  """
  ```
- In `tableau_add_table_calculation`'s return, `+ f"\n**Important:** …"` → `+ "\n**Important:** …"`. The string has no placeholder.
- Leave the existing docstrings of `tableau_add_alias`, `tableau_organize_folders` and their models unchanged. Fix any other finding without changing behaviour.

## ALGORITHM / DATA

None. The return values stay unchanged.

## TESTS

- Test files written or changed: none in `tests/`. Scratch probe: `.scratch/test_probe_36.py` (run with `env_vars={"PYTHONHASHSEED": "0"}`); its alias case uses keys with surrounding spaces.
- Slow or integration tests: none.
- Checks: the project's checks, with pylint run explicitly (issue requirement). Then the probe: no `behaviour` diff, and the `tools` diff within `ALLOWED`. Then `run_pytest_check` on the full suite, then `tests/test_tool_snapshot.py` on its own: both green. Then the formatter, then commit this file only.

Commit message: `refactor(tools): type and lint clean-up of field_organization.py`
