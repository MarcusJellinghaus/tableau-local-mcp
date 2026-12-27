# Step 1: Remove `_.custom_value` from the vulture whitelist

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`).
Remove only the `custom_value` entry and its comment from `vulture_whitelist.py`, verify with
vulture using the CI arguments, and make exactly one commit.

## Precondition

`src/tableau_local_mcp/tools/annotations.py` reads `params.custom_value` (it is used in the
reference-line output). If it doesn't, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- `vulture_whitelist.py` (project root). Nothing else.

## WHAT

Delete these lines and the blank line after them:

```python
# AddReferenceLineInput.custom_value: the input is ignored by a bug; remove this entry once #45
# is merged.
_.custom_value
```

Resulting file:

```python
"""Vulture whitelist: names that look unused but are kept on purpose.

The CI vulture command names this file, so it must exist even without entries.
Format: ``_.name`` (vulture's attribute-style whitelist syntax).
"""

# ApplyThemeInput.theme_name: a required label of the call; the tool writes it nowhere and its
# reply doesn't repeat inputs.
_.theme_name
```

## HOW

No imports, decorators or integration points. CI passes the file to vulture as an extra
source: `vulture src tests vulture_whitelist.py --min-confidence 60`.

## ALGORITHM

None (pure deletion).

## DATA

None.

## TESTS

- No test files to write or change: the issue says no new test is needed.
- Required by the issue: run vulture with the CI arguments (targets `src`, `tests`,
  `vulture_whitelist.py`; min confidence 60). It must pass. If vulture reports
  `custom_value` as unused, write one line to `pr_info/.blocked.txt` and stop.
- Slow / integration tests: none.

## Commit

One commit containing only `vulture_whitelist.py`, e.g.
`chore: remove custom_value from vulture whitelist`.
