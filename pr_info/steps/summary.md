# Issue #8: Tooling and CI — Summary

## Goal

Add ruff (lint + format), mypy (strict), pylint and a 600-line file-size check, run them in CI,
and format the code once. New code is strict from now on. Only the legacy module
`src/tableau_local_mcp/server.py` gets exceptions, as three header lines that list exactly what fires
today. Behaviour stays the same: the tool snapshot test stays green.

## Architectural / design changes

- **One-time format.** All Python files are run through `ruff format` and import sorting (`I`) once,
  in a commit of their own, so later diffs stay readable.
- **Strict by default, legacy exceptions per module.** The project config has no exceptions for the
  legacy module. `server.py` carries them itself, as lines 1–3 above the module docstring:
  ```
  # mypy: ignore-errors
  # ruff: noqa: <codes that fire>          (may span several `# ruff: noqa:` lines)
  # pylint: disable=<symbolic names that fire>
  ```
  When #9 splits `server.py`, the header lines move with the code, and each clean-up issue deletes
  them for its modules. `# mypy: ignore-errors` hides all mypy errors in the module; ruff and
  pylint stay limited to the listed codes.
- **Tests are strict too.** `tests/*.py` get real fixes, no header lines. Only ruff's test
  per-file-ignores (D, DOC, S101, S105, S106, S108, SIM117) apply, as in mcp-tools-py.
- **Config lives in `pyproject.toml`** (`[tool.ruff*]`, `[tool.mypy]`, `[tool.pylint.*]`,
  `[tool.pytest.ini_options]`, `[tool.mcp-tools-py]`). All `[tool.mcp-coder*]` keys stay in
  `mcp-coder.toml`; no table is defined in both files.
- **mcp-coder workflow defaults apply.** The empty `[tool.mcp-coder.toolkit.bindings]` table is
  deleted and `format_code = true` is set, so mcp-coder runs its default checks per task, at the end
  and on rebase, and formats before each commit.
- **CI** (`.github/workflows/ci.yml`):
  - `check-forbidden-folders` (`pr_info`, `.scratch`): pull requests only.
  - `ruff-format`, `ruff`, `mypy`, `pylint`, `file-size`: one matrix job, push only, `fail-fast: false`.
  - `unit-tests`: unchanged, on push and pull request. It is a required check: never rename it.
- **pytest** runs in parallel (`-n auto`, pytest-xdist) with `--strict-markers`. No pytest-asyncio,
  no `integration` marker or job.

## Commit order: two deviations from the issue

The issue's order is format → header lines → config and CI → test fixes. This plan keeps that
order and adds one commit at each end:

1. **Dev extra first (step 1).** Measuring the header lines needs pylint, and the test fixes need
   mypy and pytest-xdist, all installed in `.venv`. mcp-coder's `deps` setup step reinstalls `.[dev]`
   when `pyproject.toml` changes. So the five new dev tools have to land before the steps that use them.
2. **`mcp-coder.toml` last (step 6).** Deleting the empty bindings turns on mcp-coder's automatic
   checks, and `format_code = true` turns on formatting before each commit. Both are turned on only
   once the checks pass, so no earlier step is formatted or checked automatically too early.

## Steps

| Step | Commit |
|------|--------|
| 1 | Add ruff, mypy, pylint, lxml-stubs, pytest-xdist to the dev extra |
| 2 | One-time format (`ruff format` + import sorting) of `src/` and `tests/` |
| 3 | Header lines in `server.py` (mypy, ruff, pylint exceptions as measured) |
| 4 | Tool config in `pyproject.toml`, CI, `.large-files-allowlist`, `.gitignore` |
| 5 | Fix the strict findings in `tests/*.py` |
| 6 | `mcp-coder.toml`: default bindings, `format_code = true`; `.claude/CLAUDE.md` tooling lines |

## Files created or modified

| File | Change | Step |
|------|--------|------|
| `pyproject.toml` | dev extra | 1 |
| `src/tableau_local_mcp/server.py` | formatted | 2 |
| `src/tableau_local_mcp/__init__.py`, `__main__.py` | formatted (if anything changes) | 2 |
| `tests/*.py` | formatted | 2 |
| `src/tableau_local_mcp/server.py` | three header lines | 3 |
| `pyproject.toml` | `[tool.ruff*]`, `[tool.mypy]` + overrides, `[tool.pylint.*]`, pytest options, `[tool.mcp-tools-py]` | 4 |
| `.github/workflows/ci.yml` | check matrix, `check-forbidden-folders` | 4 |
| `.large-files-allowlist` | **new** | 4 |
| `.gitignore` | cache folders | 4 |
| `tests/*.py` | strict fixes | 5 |
| `mcp-coder.toml` | delete bindings, `format_code = true` | 6 |
| `.claude/CLAUDE.md` | replace "no formatter or linter yet", "Don't fix or reformat code", "Before every commit: don't run a formatter" with the new tooling (formatter before each commit) | 6 |

No new packages or modules. `tests/tool_snapshot.json` and `.gitattributes` stay unchanged.

## Verification (from the issue)

- The tool snapshot test from #6 passes unchanged after every step.
- A scratch module under `.scratch/` with a deliberate lint error and type error makes ruff and
  mypy report them (step 4); the module is deleted afterwards.
- All checks run clean locally through the MCP tools (step 6).
- CI runs green on the branch (after the push, outside the steps).
