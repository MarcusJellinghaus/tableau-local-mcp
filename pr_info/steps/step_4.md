# Step 4 — Clean up `worksheets_combo.py`; final check

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_4.md`).
> Remove the checker header lines from
> `src/tableau_local_mcp/tools/worksheets_combo.py`, fix every finding as described
> below, run the formatter and the project's checks, rerun the scratch probe from step 1
> and the full test suite, confirm the full list of changed client-visible texts, delete
> the scratch files, and make exactly one commit containing only that module and
> `pr_info/TASK_TRACKER.md`.
> Behaviour must not change.

## Precondition

If `.scratch/test_probe_issue33.py` or `.scratch/issue33_baseline.json` is missing,
write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/worksheets_combo.py`

## WHAT / HOW

- Delete the two header lines (this module has no pylint header); remove
  `from typing import List, Optional`.
- `Optional[str]` → `str | None` (3 fields), `List[str]` → `list[str]` (`dimensions`).
- `from mcp.types import ToolAnnotations`;
  `annotations=ToolAnnotations(title="Create Combo Chart (Dual Axis)", readOnlyHint=False)`.
- `tableau_create_combo_chart` docstring: append
  ```

      Returns:
          Markdown summary of the new worksheet, or a one-line error message.
  ```

If any other finding can only be silenced by a suppression, or its fix would change
behaviour, write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

None (no logic change).

## DATA

No return value or data structure changes.

## TESTS

- Test files written or changed: none; rerun the scratch probe.
- Slow or integration tests exercising this step: none.
- Probe result: cases identical to the baseline. `issue33_text_diffs.txt` lists exactly
  the eleven texts in `summary.md` ("Client-visible text changes"): nine
  `inputSchema.$defs.<Model>.description` entries (old: absent) and the
  `description` of `tableau_create_worksheet` and `tableau_create_combo_chart`. Each new
  text must match the issue exactly, wording and whitespace included. If the list or
  any text differs, write one line to `pr_info/.blocked.txt` and stop.
- Test count unchanged; all tests green.

## Finish

- Don't edit `pr_info/steps/summary.md`: its "Client-visible text changes" section is
  the old → new list for the PR body.
- Delete `.scratch/test_probe_issue33.py`, `.scratch/issue33_baseline.json` and
  `.scratch/issue33_text_diffs.txt` with `delete_this_file`.

## Commit

Only `src/tableau_local_mcp/tools/worksheets_combo.py` and `pr_info/TASK_TRACKER.md`
(this step's ticked checkbox), e.g.
`refactor(tools): type and lint clean-up of worksheets_combo`.
