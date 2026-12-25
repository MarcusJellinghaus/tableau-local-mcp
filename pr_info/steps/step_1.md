# Step 1: Add the check tools to the dev extra

## LLM prompt

Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md`: add the five check tools
to the dev extra in `pyproject.toml`. Change nothing else. One commit.

## WHERE

- `pyproject.toml`: `[project.optional-dependencies]`.

## WHAT

```toml
[project.optional-dependencies]
dev = [
    "pytest",
    "pytest-json-report",
    "ruff",
    "mypy",
    "pylint",
    "lxml-stubs",
    "pytest-xdist",
]
```

No version pins, as the issue specifies. No `[tool.*]` table yet: that comes in step 4.

## HOW

mcp-coder's `deps` setup step (`mcp-coder.toml`, `inputs = ["pyproject.toml"]`) reinstalls `.[dev]`
into `.venv` when `pyproject.toml` changes. That makes pylint, mypy and pytest-xdist available to the
MCP tools from step 3 on. That is why this commit comes first (see the summary).

## ALGORITHM

None (dependency list only).

## DATA

None.

## TESTS

- Test files: none to write or change.
- Run the existing suite; it passes unchanged (the new packages are not used yet).
- Slow or integration tests: none.
