# Step 2 — Clean up `worksheets_modify.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_2.md`).
> Remove the checker header lines from
> `src/tableau_local_mcp/tools/worksheets_modify.py`, fix every finding as described
> below, run the formatter and the project's checks, rerun the scratch probe from step 1
> and the full test suite, and make exactly one commit containing only that module and
> `pr_info/TASK_TRACKER.md`.
> Behaviour must not change.

## Precondition

If `.scratch/test_probe_issue33.py` or `.scratch/issue33_baseline.json` is missing,
write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/worksheets_modify.py`

## WHAT / HOW

- Delete the three header lines; remove `from typing import List, Optional`.
- `Optional[X]` → `X | None` (7 fields), `List[str]` → `list[str]` (4 fields) in
  `ModifyWorksheetInput` and `ReorderShelvesInput`.
- Model docstrings:
  - `ModifyWorksheetInput`: `"""Input for changing a worksheet's mark type, title or shelves."""`
  - `ReorderShelvesInput`: `"""Input for replacing the contents of a worksheet's Rows and Columns shelves."""`
  - `SwapRowsColsInput`: `"""Input for swapping a worksheet's Rows and Columns shelves."""`
  - `SetMarkTypeInput`: `"""Input for setting a worksheet's mark type."""`
- Tool docstrings (not sent to clients; `description=` stays), each followed by
  `Returns:` / `Markdown result, or an error message.`:
  - `tableau_modify_worksheet`: "Change a worksheet's mark type, title or shelves."
  - `tableau_reorder_shelves`: "Replace the fields on a worksheet's Rows and Columns shelves."
  - `tableau_swap_rows_cols`: "Swap a worksheet's Rows and Columns shelves."
  - `tableau_set_mark_type`: "Set the mark type of every pane in a worksheet."
- `tableau_modify_worksheet`:
  - Delete `nsmap = {...}` and the `rows = (view.find(...) ...)` assignment (no side
    effects). Comments around them may stay.
  - Not-found return: append
    `  # type: ignore[arg-type]  # a fallback name would change behaviour`.
  - Nested helper stays local:
    ```
    def _resolve_field_ref(field_name: str) -> str | None:
        """Resolve field name to qualified shelf reference.

        Returns:
            The qualified reference, or None if the field is unknown.
        """
    ```
  - Final return: drop the `f` of the placeholder-free `"\n\n" f"**Important:** …"` part.
- `tableau_reorder_shelves`:
  - ```
    def resolve_field_ref(field_str: str) -> str:
        """Resolve a human-friendly field name to Tableau qualified ref.

        Returns:
            The qualified reference, or the input unchanged if no column matches.
        """
    ```
  - Leave `if col:` as it is (`is not None` would change behaviour).
  - Final return: drop the `f` of the placeholder-free `"\n\n" f"**Important:** …"` part.

If any other finding can only be silenced by a suppression, or its fix would change
behaviour, write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

None (no logic change).

## DATA

No return value or data structure changes.

## TESTS

- Test files written or changed: none; rerun the scratch probe.
- Slow or integration tests exercising this step: none.
- Probe result: cases identical to the baseline; `issue33_text_diffs.txt` adds only the
  four model descriptions of this module. Test count unchanged.

## Commit

Only `src/tableau_local_mcp/tools/worksheets_modify.py` and `pr_info/TASK_TRACKER.md`
(this step's ticked checkbox), e.g.
`refactor(tools): type and lint clean-up of worksheets_modify`.
