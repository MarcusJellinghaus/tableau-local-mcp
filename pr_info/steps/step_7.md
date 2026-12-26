# Step 7: Actions

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_7.md`):
convert `tools/actions.py` following the routine in the summary, including the helpers
in that module that return `Error…` text. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/tools/actions.py`
- `tests/tools/test_actions.py`, `test_action_refs.py`, `test_action_listing.py`,
  `tests/test_tool_failures.py`; new `tests/tools/test_actions_failures.py` if
  `test_actions.py` would pass 600 lines

## WHAT

- The module's helpers that return an error string (about 12 replies) raise
  `ToolFailure` instead; their callers stop checking for a returned error. A helper
  whose only job was to return the error text or None becomes a check that returns None
  or raises (`-> None`).
- The two `except ValueError as e:` handlers (around lines 202 and 366) go.
- "An action named '…' already exists." → raise (used name).
- Normal reply stays: "No actions found in this workbook.".
- pydantic validators keep raising `ValueError`.

## HOW

Callers of a converted helper: `err = _helper(...); if err: return err` →
`_helper(...)`. All checks still run before `_store_workbook`.

## ALGORITHM

None beyond the routine.

## DATA

Helpers that returned `str | None` return `None` or raise; their docstrings get
`Raises: ToolFailure:`.

## TESTS

- `tests/tools/test_actions.py`, `test_action_refs.py`, `test_action_listing.py`:
  routine. One explicit test per converted helper message that the scan can't see
  (its text doesn't start with `Error`, if any).
- `tests/test_tool_failures.py`: remove `actions`; add a row (e.g. `tableau_remove_action`
  with an unknown name → `not found`).

Slow or integration tests: none.
