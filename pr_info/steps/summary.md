# Summary: Remove the `custom_value` entry from the vulture whitelist (#68)

## Problem

`vulture_whitelist.py` still holds `_.custom_value`, added by #10 while
`AddReferenceLineInput.custom_value` was ignored. Since #45,
`tableau_add_reference_line` reads the input (`src/tableau_local_mcp/tools/annotations.py`:
validation of `formula == "custom"` and `rl.set("value", str(params.custom_value))`), so the
entry is stale. vulture does not report leftover whitelist entries, so it would stay forever.

## Architectural / design changes

None. The whitelist is a lint configuration file, not runtime code. After the change it
whitelists only names that are really unused (`theme_name`), so it again documents real
exceptions only.

## Files

| Action | Path |
|--------|------|
| Modify | `vulture_whitelist.py` — delete the `custom_value` comment (2 lines), `_.custom_value` and the blank line after it |

No files are created. No change to `src/`, `tests/` or CI.

## Kept on purpose

- The module docstring: CI names this file in its vulture command, so the file must exist.
- `_.theme_name` with its comment: without it vulture fails.

## Verification

- vulture with the CI arguments (`src tests vulture_whitelist.py --min-confidence 60`)
  passes without the entry. This is the issue's test; no new test file is needed.
- The CI vulture job is skipped on `pull_request` events; its result is on the branch's push run.

## Steps

1. `step_1.md` — remove the entry and verify with vulture (one commit).
