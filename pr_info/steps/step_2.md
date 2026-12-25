# Step 2: Clean `workbook_io.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_2.md`).
> Clean `src/tableau_local_mcp/workbook_io.py` as described below. Behaviour stays
> unchanged. Produce exactly one commit; among source files it holds only `workbook_io.py`.
> The `pr_info/TASK_TRACKER.md` checkbox update is exempt and goes into the same commit.

## Precondition

`.scratch/test_probe_30.py`, `.scratch/probe_30_tools.json` and
`.scratch/probe_30_helpers.json` exist (created in step 1). If one is missing, write one
line to `pr_info/.blocked.txt` and stop; a baseline taken now would not be the "before" state.

## WHERE

`src/tableau_local_mcp/workbook_io.py`

## WHAT

- Delete the header line `# ruff: noqa: D205, D212, DOC201, DOC501, UP045`.
- UP045: `_resolve_twb_path(filepath: str) -> tuple[str, str | None]`,
  `_mtime_ns(path: str) -> int | None`; remove `from typing import Optional`.
- Docstrings (Google style), reusing existing text:
  - `_resolve_twb_path`: summary on the first line (D212), blank line (D205); the prose
    "Returns (twb_path, twbx_original_path_or_none)" becomes the `Returns:` section;
    `Raises:` `FileNotFoundError` (path missing) and `ValueError` (no .twb inside the .twbx).
  - `_parse_workbook`: add `Returns:` (the parsed, possibly cached tree) and
    `Raises: FileNotFoundError`.
  - Any other function ruff reports for DOC201: one-line `Returns:` section from the
    existing summary.

## HOW

No change to imports from other modules, call sites or signatures beyond `Optional`.

## ALGORITHM

None (annotation and docstring edits only).

## DATA

Unchanged return values.

## TESTS

No committed test changes. Run the probe (`-p no:cacheprovider .scratch/test_probe_30.py`)
and `tests/test_tool_snapshot.py`; both pass unchanged. Then run the full test suite: the
tools parse workbooks through `_parse_workbook` / `_resolve_twb_path`, so a green run
shows the module and its changed imports (no `Optional`) still work. Repeat a run that
fails with "Failed to start a new Hyper instance" before treating it as a regression.

Slow / integration tests exercising this step: none beyond the full suite.

## Done when

- The module's checks are green without the header line.
- Probe, `tests/test_tool_snapshot.py` and the full test suite pass.
- Formatter run, then one commit with `workbook_io.py` as its only source file (plus
  the `pr_info/TASK_TRACKER.md` checkbox update).
