# Step 6: Turn on mcp-coder's default checks and formatting

## LLM prompt

Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_6.md`: in `mcp-coder.toml`,
delete the `[tool.mcp-coder.toolkit.bindings]` table and set `format_code = true`. Then confirm
that every check runs clean locally through the MCP tools. One commit.

## WHERE

`mcp-coder.toml` only.

## WHAT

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

## HOW

Without the bindings table, mcp-coder's defaults apply:
- `check@quick` per task;
- `check@standard` + `test@quick` at the end;
- `format@apply` before commits;
- checks and tests on rebase.

`format@apply` uses `[tool.mcp-tools-py] formatter = "ruff"` from step 4.

## ALGORITHM

```
edit mcp-coder.toml as above
formatter in check-only mode on the whole project -> nothing to reformat
ruff, mypy, pylint on src and tests -> no findings
file-size check (600 lines, allowlist) -> passes
run the test suite -> passes, tool snapshot unchanged
```

## DATA

None.

## TESTS

- Test files: none to write or change.
- The full local check run above is the verification that the issue asks for ("The checks run
  locally through the MCP tools").
- Slow or integration tests: none.
