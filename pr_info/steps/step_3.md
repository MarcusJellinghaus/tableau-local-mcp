# Step 3: Clean up `actions.py`; remove the probe

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_3.md`), then implement
> step 3. Clean up `src/tableau_local_mcp/tools/actions.py` until the scratch probe
> passes and all checks are green. Delete the probe and its baseline, then produce
> exactly one commit containing only `actions.py`.

## Precondition

- `.scratch/test_probe_35.py` and `.scratch/probe_35_baseline.json` exist (from step 1).
  If either is missing: write one line to `pr_info/.blocked.txt` and stop.

## TESTS (first)

- In `.scratch/test_probe_35.py`, set
  `CLEANED = {"dashboards", "dashboard_layout", "actions"}`. `actions` adds no
  client-visible text, so the expected dump is the same as in step 2.
- Run
  `run_pytest_check(extra_args=["-p", "no:cacheprovider", ".scratch/test_probe_35.py"], env_vars={"PYTHONHASHSEED": "0"})`
  before editing. It must pass: steps 1–2 are done and `actions.py` is unchanged.
- Committed tests: none changed. Slow or integration tests: none.

## WHERE

`src/tableau_local_mcp/tools/actions.py`

## WHAT

1. Delete the two header lines (lines 1–2). This module has no pylint header.
2. Run ruff fix with `select=["UP006", "UP035", "UP045", "F541", "F401"]`. This handles
   `List` / `Optional` (UP006 ×2, UP045 ×3) and removes the then unused `typing` import
   (`F401`).
   `git status` must show only `actions.py` changed.
3. `AddActionInput.field_mappings: dict | None` → `dict[Any, Any] | None`.
   Not `dict[str, Any]`: `str_strip_whitespace=True` would strip keys that are written
   to the workbook.
4. Three decorators: `annotations={...}` → `annotations=ToolAnnotations(...)` with the
   same keys and values (`title`, `readOnlyHint`, `destructiveHint`, `idempotentHint`,
   `openWorldHint`).
5. `tableau_add_action`: `db_name_actual = None` → `db_name_actual = ""`. This fixes the
   six `arg-type` findings on `.set("dashboard" / "value", db_name_actual)`.
6. Five validators (D102): short docstrings with `Returns:` and `Raises:`, names unchanged:
   ```python
   def validate_filepath(cls, v: str) -> str:
       """Check that the path names a .twb or .twbx file.

       Returns:
           The unchanged path.

       Raises:
           ValueError: If the path has another extension.
       """
   ```
   `validate_action_type` and `validate_activation` follow the same pattern: "Check
   that … is one of the allowed values" and `ValueError: If it is not.`.
7. Don't edit the docstrings of the three action tools or of `ListActionsInput`,
   `AddActionInput` and `RemoveActionInput`.

## HOW

- Imports: `from typing import Any` and `from mcp.types import ToolAnnotations`, in
  isort order.

## ALGORITHM

None. `db_name_actual` is set whenever `target_db` is found, and the function returns
early otherwise. So the `""` initial value is never observable.

## DATA

Return values and XML are unchanged, including the unstripped `field_mappings` keys in
`field-captions`. The `list_tools()` dump is identical to step 2's, including annotations.

## Checks

- The project's checks must pass on this module with the headers gone. pylint is run
  explicitly. mypy runs with `lxml-stubs` installed.
- The probe passes. Its dump comparison now covers all twelve texts from the summary.
- Full test suite green with an unchanged test count, including the tool snapshot.
  The file-size check passes.
- Delete `.scratch/test_probe_35.py` and `.scratch/probe_35_baseline.json`
  (`delete_this_file`).
- Run the formatter, then commit with `paths=["src/tableau_local_mcp/tools/actions.py"]`.
  Suggested message: `refactor(tools): type and lint clean-up of actions tools`.
- The PR description lists the twelve texts old → new, from the summary's
  "Client-visible text" section.
