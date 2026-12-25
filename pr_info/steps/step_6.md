# Step 6: Turn on mcp-coder's default checks and formatting

## LLM prompt

Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_6.md`: in `mcp-coder.toml`,
delete the `[tool.mcp-coder.toolkit.bindings]` table and set `format_code = true`. Update the
three stale tooling lines in `.claude/CLAUDE.md`. Then confirm that every check runs clean locally
through the MCP tools. One commit.

## WHERE

- `mcp-coder.toml`.
- `.claude/CLAUDE.md`: the "Code quality checks" paragraph and the "Before every commit" line
  under "Git operations".

## WHAT

### `mcp-coder.toml`

```toml
# mcp-coder settings.

[tool.mcp-coder]
format_code = true

[tool.mcp-coder.toolkit]
toolkit = "mcp-tools-py"

[tool.mcp-coder.setup]
steps = [ ...unchanged... ]
```

- Delete the outdated comments: "Off until the project declares a formatter..." and "No automatic
  checks yet...".
- Keep `[tool.mcp-coder.toolkit]` and `[tool.mcp-coder.setup]` unchanged.
- Don't add any `[tool.mcp-coder*]` table to `pyproject.toml`.
- Don't copy `[tool.mcp-coder.implement] check_type_hints`.

### `.claude/CLAUDE.md`

Replace the stale statements, as #7 did for the same file:

- "Code quality checks": the paragraph
  "Tests run with `run_pytest_check`; there is no formatter or linter yet. mypy and ruff report
  many existing findings in `src/tableau_local_mcp/server.py`. Don't fix or reformat code you
  weren't asked to change." becomes, e.g.:
  "Tests run with `run_pytest_check`. ruff (lint and format), mypy (strict) and pylint are
  configured in `pyproject.toml`; new code passes them without exceptions. The legacy module
  `src/tableau_local_mcp/server.py` carries its exceptions as header lines; don't fix its findings
  unless asked."
- "Git operations": "**Before every commit:** don't run a formatter; commit with
  `mcp__mcp-workspace__git_commit`." becomes
  "**Before every commit:** run `mcp__mcp-tools-py__run_format_code`, then commit with
  `mcp__mcp-workspace__git_commit`."
- Change nothing else in the file.

## HOW

Without the bindings table, mcp-coder's defaults apply:
- `check@quick` per task;
- `check@standard` + `test@quick` at the end;
- `format@apply` before commits;
- checks and tests on rebase.

`format@apply` uses `[tool.mcp-tools-py] formatter = "ruff"` from step 4. The new CLAUDE.md line
matches it and epic #9's "Run the formatter before each commit".

## ALGORITHM

```
edit mcp-coder.toml as above
edit the two places in .claude/CLAUDE.md as above
search .claude/CLAUDE.md for "no formatter", "reformat", "don't run a formatter" -> no stale hits
formatter in check-only mode on the whole project -> nothing to reformat
ruff, mypy, pylint on src and tests -> no findings
file-size check (600 lines, allowlist) -> passes
run the test suite -> passes, tool snapshot unchanged
```

## DATA

None.

## TESTS

- Test files: none to write or change.
- The search of `.claude/CLAUDE.md` in the algorithm finds no stale formatter/linter statement.
- The full local check run above is the verification that the issue asks for ("The checks run
  locally through the MCP tools").
- Slow or integration tests: none.
