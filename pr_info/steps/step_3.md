# Step 3 — Clean up `worksheets_manage.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_3.md`).
> Remove the checker header lines from
> `src/tableau_local_mcp/tools/worksheets_manage.py`, fix every finding as described
> below, run the formatter and the project's checks, rerun the scratch probe from step 1
> and the full test suite, and make exactly one commit containing only that module and
> `pr_info/TASK_TRACKER.md`.
> Behaviour must not change.

## Precondition

If `.scratch/test_probe_issue33.py` or `.scratch/issue33_baseline.json` is missing,
write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/worksheets_manage.py`

## WHAT / HOW

- Delete the three header lines; remove `from typing import Optional`.
- `Optional[X]` → `X | None` (6 fields in `SetWorksheetTitleInput` and
  `SetWorksheetSizeInput`).
- Model docstrings:
  - `ListWorksheetsInput`: `"""Input for listing a workbook's worksheets."""`
  - `RemoveWorksheetInput`: `"""Input for removing a worksheet."""`
  - `SetWorksheetTitleInput`: `"""Input for setting or hiding a worksheet title."""`
  - `SetWorksheetSizeInput`: `"""Input for setting a worksheet's size mode."""`
- `RenameWorksheetInput.validate_filepath`: same docstring as in step 1.
- `tableau_rename_worksheet`: `from mcp.types import ToolAnnotations`;
  `annotations=ToolAnnotations(title="Rename a Worksheet", readOnlyHint=False,
  destructiveHint=False, idempotentHint=True, openWorldHint=False)`.
  Don't edit its docstring.
- Tool docstrings (not sent to clients; `description=` stays), each followed by
  `Returns:` / `Markdown result, or an error message.`:
  - `tableau_list_worksheets`: "List the worksheets with their mark type and datasource."
  - `tableau_remove_worksheet`: "Remove a worksheet and the references to it."
  - `tableau_set_worksheet_title`: "Set or hide a worksheet title."
  - `tableau_set_worksheet_size`: "Set a worksheet's size mode."
- `tableau_remove_worksheet`:
  - Delete the unused `nsmap = {...}`.
  - Not-found return: append
    `  # type: ignore[arg-type]  # a fallback name would change behaviour`.
  - At the window, viewpoint and action removals, guard only the `remove` call; the
    `removed_refs.append`, the counters and the `break` stay outside:
    ```
    parent = win.getparent()
    if parent is not None:
        parent.remove(win)
    removed_refs.append("window entry")
    break
    ```
    Same pattern for `vp` (with `vp_count += 1` outside) and `action`
    (with `action_count += 1` outside).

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

Only `src/tableau_local_mcp/tools/worksheets_manage.py` and `pr_info/TASK_TRACKER.md`
(this step's ticked checkbox), e.g.
`refactor(tools): type and lint clean-up of worksheets_manage`.
