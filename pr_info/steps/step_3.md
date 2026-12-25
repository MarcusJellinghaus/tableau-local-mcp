# Step 3: deptry configuration and CLAUDE.md

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md`: add `[tool.deptry]`
> to `pyproject.toml` and one sentence to `.claude/CLAUDE.md`. Do not change `src/`. Run the
> project's checks and tests, then commit (one commit).

## WHERE

- `pyproject.toml`: new section `[tool.deptry]`, after `[tool.vulture]`
- `.claude/CLAUDE.md`, section "Code quality checks"

## WHAT

`pyproject.toml`:

```toml
# Run as `deptry src`: deptry's default excludes skip tests/ anyway.
[tool.deptry]
known_first_party = ["tableau_local_mcp"]
optional_dependencies_dev_groups = ["dev"]
```

`.claude/CLAUDE.md`, after "ruff (lint and format), mypy (strict) and pylint are configured in
`pyproject.toml`; …", one sentence:
"import-linter (`.importlinter`), vulture and deptry (`pyproject.toml`) are configured too."

## HOW

CI runs `deptry src` (step 5). Locally, `run_deptry_check` runs deptry from `.venv` on `src`.

## ALGORITHM

```
add [tool.deptry]
run deptry on src -> no issues
add the CLAUDE.md sentence
```

## DATA

None (configuration only).

## Preconditions

- If `run_deptry_check` reports deptry as missing: continue (CI covers it) and add the line
  "deptry not run locally: not installed in .venv; CI covers it." to the commit message body.
- If deptry runs and reports issues, write one line to `pr_info/.blocked.txt` naming them and stop.

## TESTS

- No new test files.
- `run_deptry_check` on `src` reports no issues. If deptry is missing from `.venv`, add the
  commit-message note from the Preconditions instead.
- Existing tests pass; slow or integration tests: none.
