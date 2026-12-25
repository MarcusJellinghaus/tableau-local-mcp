# Step 2: One-time format of all Python files

## LLM prompt

Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`: run `ruff format` plus
import sorting once over `src/` and `tests/`. No other autofixes and no manual edits. One commit
that contains formatting only.

## WHERE

All Python files: `src/tableau_local_mcp/server.py`, `src/tableau_local_mcp/__init__.py`,
`src/tableau_local_mcp/__main__.py`, `tests/*.py`. There are no other Python files in the project.

## WHAT

```python
mcp__mcp-tools-py__run_format_code(
    steps=["ruff_imports", "ruff_format"],
    target_directories=["src", "tests"],
)
```

The steps are passed explicitly because `pyproject.toml` doesn't declare a formatter until step 4.
ruff's defaults (line length 88, target from `requires-python = ">=3.11"`) match the config that
step 4 adds.

## HOW

- Import sorting is ruff's `I` rule only; don't run `run_ruff_fix` or any other fixer.
- Don't edit any file by hand in this step, not even a line the formatter left long.

## ALGORITHM

```
run the formatter with the two steps above
review the git diff: only whitespace, quotes, wrapping and import order change
if the diff has anything else -> revert that file, write one line to pr_info/.blocked.txt and stop
run the test suite
commit the formatted files
```

## DATA

None.

## TESTS

- Test files: none to write or change.
- `tests/test_tool_snapshot.py` must pass with `tests/tool_snapshot.json` unchanged. The snapshot
  leaves out descriptions, which formatting may touch.
- The full existing suite passes.
- Slow or integration tests: none.
