# Step 2: Legacy exceptions as header lines in `server.py`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`: measure what ruff and
pylint report on the formatted `src/tableau_local_mcp/server.py`, using the issue's settings.
Add the mypy, ruff and pylint header lines above the module docstring. Change nothing else in the
file and fix no findings. One commit with `server.py` only.

## Precondition

pylint must be installed in `.venv` (from the dev extra that was applied to `pyproject.toml`
during planning). If
`run_pylint_check` reports that pylint is not available, write one line to `pr_info/.blocked.txt`
and stop.

## WHERE

`src/tableau_local_mcp/server.py`, new lines 1–3 (the docstring starts on the line after them).

## WHAT

```python
# mypy: ignore-errors
# ruff: noqa: <CODE>, <CODE>, ...
# pylint: disable=<symbolic-name>,<symbolic-name>,...
"""
Tableau Local Workbook MCP Server
...
```

- The order is fixed: mypy, ruff, pylint.
- If the ruff line gets long, split it into several `# ruff: noqa:` lines, sorted by code.
- Each line lists only what actually fires on the formatted file.
- pylint uses symbolic names (e.g. `no-member`), not message IDs.

## HOW

The ruff config is not in `pyproject.toml` yet (step 3), so pass the issue's settings explicitly.

ruff:
```python
mcp__mcp-tools-py__run_ruff_check(
    target_directories=["src"],
    select=["D", "ANN", "DOC201", "DOC202", "DOC402", "DOC403", "DOC501", "DOC502",
            "C4", "B", "SIM", "SIM905", "E", "F", "S", "PLE", "PLW", "UP", "I"],
    extra_args=["--preview", "--config", "lint.explicit-preview-rules=true",
                "--ignore", "D107,ANN401,E501",
                "--config", "lint.pydocstyle.convention='google'",
                "--target-version", "py311", "--line-length", "88"],
    max_issues=0,
)
```

pylint (the `messages_control` that step 3 copies from mcp-tools-py):
```python
mcp__mcp-tools-py__run_pylint_check(
    target_directories=["src"],
    extra_args=["--disable=C,R,W1203,W0621,W0511,W0212,W0613,W0611,W0603,W0404,W0718,W0706,W4903",
                "--enable=R0401", "--extension-pkg-allow-list=lxml"],
    max_issues=0,
)
```

## ALGORITHM

```
ruff run above -> deduplicated, sorted codes -> `# ruff: noqa:` line(s)
pylint run above -> deduplicated symbolic names -> `# pylint: disable=` line
insert `# mypy: ignore-errors` + the ruff and pylint lines at the top of server.py
re-run ruff with extra_args + ["--extend-select", "RUF100"] -> drop every code it calls unused
re-run pylint with extra_args + ["--enable=useless-suppression"] -> drop every name it calls useless
both re-runs report nothing for server.py (D100 included); RUF100 is not added to any config
```

## DATA

Three or more comment lines; no code changes.

## TESTS

- Test files: none to write or change.
- The full existing suite passes; the tool snapshot is unchanged.
- The two re-runs from the algorithm are the verification of this step.
- Slow or integration tests: none.
