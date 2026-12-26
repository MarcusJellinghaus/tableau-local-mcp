# Step 12: Encodings, formatting, themes, tooltips

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_12.md`):
convert `tools/encodings.py`, `formatting.py`, `themes.py` and `tooltips.py` following
the routine in the summary. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/tools/encodings.py`, `formatting.py`, `themes.py`, `tooltips.py`
- `tests/tools/test_encodings.py`, `test_formatting.py`, `test_themes.py`,
  `test_tooltips.py`, `tests/test_failed_calls.py`, `tests/test_tool_failures.py`

## WHAT

- Routine in all four modules; the narrow `except ValueError` handlers go
  (`encodings` ~325, `formatting` ~222 and ~502, `themes` ~192, `tooltips` ~232).
  `formatting.py` helpers raising `ValueError` (~448, ~463) → `ToolFailure`.
- Failures worded differently → raise: `encodings` "No '<type>' encoding found on
  worksheet…" (remove can't find it) and "No changes specified. Provide mark_color…";
  `formatting` "No axis changes specified." and "No format changes specified.";
  `themes` "No theme properties were provided."; `tooltips` "Worksheet '…' not
  found.\n\n…" (~221) and "Worksheet '…' not found. Available: …" (~355).
- Normal replies stay: legend already shown / already hidden; field already on the
  shelf; themes that skip sheets without a colour encoding (a note).

## HOW

As in the routine.

## ALGORITHM

None beyond the routine.

## DATA

Unchanged replies on success.

## TESTS

- Routine for the four tool test files.
- Explicit tests for the seven replies worded differently (incl. both `tooltips`
  "Worksheet '…' not found" replies); tests that "already shown",
  "already hidden" and "already on the … shelf" are normal replies.
- `tests/test_failed_calls.py`: rows `theme_no_settings`, `axis_no_changes` and
  `format_no_changes` now raise → set their `expected` to `None`.
- `tests/test_tool_failures.py`: remove the four modules; one row each.

Slow or integration tests: none.
