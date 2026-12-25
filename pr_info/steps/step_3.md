# Step 3: Clean `hyper_engine.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_3.md`).
> Clean `src/tableau_local_mcp/hyper_engine.py` as described below. Behaviour stays
> unchanged; `_hyper_log_dir` stays a module global. Produce exactly one commit;
> among source files it holds only `hyper_engine.py`. The `pr_info/TASK_TRACKER.md`
> checkbox update is exempt and goes into the same commit.

## Precondition

`.scratch/test_probe_30.py`, `.scratch/probe_30_tools.json` and
`.scratch/probe_30_helpers.json` exist (created in step 1). If one is missing, write one
line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/hyper_engine.py`

## WHAT

- Delete the header line `# ruff: noqa: D205, D212, DOC201, DOC501, PLW0603, UP045`.
- UP045: `_hyper_log_dir: str | None = None`; remove `from typing import Optional`.
- PLW0603, exactly this line (the only suppression):
  ```python
  global _hyper_log_dir  # noqa: PLW0603  # created on first use, then shared by every Hyper start
  ```
- Docstrings (Google style), reusing existing text:
  - `_get_hyper_process() -> HyperProcess`: summary on the first line, blank line, the
    log-dir sentence as body; `Returns:` the started `HyperProcess`.
  - `_resolve_hyper_path(filepath: str) -> str`: summary on the first line, blank line,
    the .twbx extraction and cache sentences as body; `Returns:` the path of the .hyper
    file; `Raises:` `FileNotFoundError` (file missing) and `ValueError` (no .hyper inside
    the .twbx).

## HOW

No change to imports from `state` / `workbook_io`, signatures or the global's use.

## ALGORITHM

None (annotation, docstring and comment edits only).

## DATA

Unchanged.

## TESTS

No committed test changes. Run the probe (`-p no:cacheprovider .scratch/test_probe_30.py`)
and `tests/test_tool_snapshot.py`; both pass unchanged.

Slow / integration tests exercising this step: the existing tests that start Hyper
through `_get_hyper_process` / `_resolve_hyper_path` (found with a search for their
callers in `tests/`). Run them; if Hyper fails to start ("Failed to start a new Hyper
instance"), repeat the run before treating it as a regression.

## Done when

- The module's checks are green without the header line.
- Probe, `tests/test_tool_snapshot.py` and the Hyper tests pass.
- Formatter run, then one commit with `hyper_engine.py` as its only source file (plus
  the `pr_info/TASK_TRACKER.md` checkbox update).
