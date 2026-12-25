# Step 2 — Clean-up of `field_properties.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` exactly.
> Clean up `src/tableau_local_mcp/tools/field_properties.py`. Produce exactly one commit, containing only that file.

## Precondition

- `.scratch/probe_36_before.json` and `.scratch/test_probe_36.py` exist. If not, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/field_properties.py`. This module has no pylint header.

## WHAT / HOW

- Delete the two header lines (`# mypy: ignore-errors`, `# ruff: noqa: …`).
- Drop `from typing import Optional`. `Optional[str]` → `str | None` (5×).
- Model docstrings (client-visible, exact text):
  - `HideFieldInput`: `"""Input for hiding or unhiding a field."""`
  - `SetFieldDescriptionInput`: `"""Input for setting a field's description."""`
  - `SetDefaultAggregationInput`: `"""Input for setting a field's default aggregation."""`
  - `ConvertFieldRoleInput`: `"""Input for converting a field to a dimension or measure."""`
  - `SetGeoRoleInput`: `"""Input for setting or removing a field's geographic role."""`
- Tool docstrings. These tools have `description=`, so clients don't see the docstrings, and `description=` stays unchanged. Each docstring is one line plus `Returns:`, with the same `Returns:` line for all five:
  ```
  """<summary line>

  Returns:
      Markdown confirmation, or a one-line error message.
  """
  ```
  The summary lines:

  | Tool | Summary line |
  |---|---|
  | `tableau_hide_field` | `Hide or unhide a field in the data pane.` |
  | `tableau_set_field_description` | `Set a field's description.` |
  | `tableau_set_default_aggregation` | `Set a field's default aggregation.` |
  | `tableau_convert_field_role` | `Convert a field to a dimension or measure.` |
  | `tableau_set_geo_role` | `Set or remove a field's geographic role.` |
- Fix any other finding the checks report, without changing behaviour.

## ALGORITHM / DATA

None: annotations and docstrings only. The return values stay unchanged.

## TESTS

- Test files written or changed: none in `tests/`. Scratch probe: `.scratch/test_probe_36.py` (run with `env_vars={"PYTHONHASHSEED": "0"}`).
- Slow or integration tests: none.
- Checks: the project's checks, with pylint run explicitly (issue requirement). Then the probe: no `behaviour` diff, and the `tools` diff within `ALLOWED`. Then `run_pytest_check` on the full suite, then `tests/test_tool_snapshot.py` on its own: both green. Then the formatter, then commit this file only.

Commit message: `refactor(tools): type and lint clean-up of field_properties.py`
