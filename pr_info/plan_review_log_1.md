# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/summary.md:78 — medium — The per-step done criteria leave out a passing `run_mypy_check`, `run_pylint_check` and plain `run_ruff_check` over `src` and `tests`, which the issue's Test section requires. Line 74 runs mypy and pylint on `src` only, and only to measure header codes. That misses the case the test prefix changes exist for: strict mypy on `tests/` rejects `server.<name>` for names `server.py` only imports. Add "ruff, mypy (src + tests) and pylint clean" as an explicit done criterion.
pr_info/steps/summary.md:68 — low — The header measurement uses one broad `--ignore-noqa` run with `max_issues=30`, and the `F401` gate for `server.py` (line 72) depends on reading its rows from that report, which may be shortened. Use the issue's exact command as well: `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])`.
pr_info/steps/step_6.md:59 — low — The proposed architecture text says "Nothing imports `server`", but `__main__.py` and the tests import it. Say "No core module imports `server`".

**Decisions**:

tasks

- In pr_info/steps/summary.md (done criteria near line 78), add an explicit per-step done criterion: run_ruff_check, run_mypy_check and run_pylint_check all pass over both `src` and `tests`. This is in addition to the header-code measurement at line 74. It must catch strict mypy rejecting `server.<name>` in tests for names that `server.py` only imports.
- In pr_info/steps/summary.md (around lines 68-72), add the issue's exact F401 gate command for server.py: `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])`. Base the F401 check on that run, not on rows read from the broad `--ignore-noqa` report with max_issues=30, which can be cut short.
- In pr_info/steps/step_6.md near line 59, change the architecture text "Nothing imports `server`" to "No core module imports `server`", since `__main__.py` and the tests do import it.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

`pr_info/steps/summary.md:68` — medium — The `--ignore-noqa` run that sets each new module's ruff header is dominated by `server.py`, which has hundreds of hits per rule (D103, ANN001 and others). The report caps the rows shown per rule, so a code that also fires in the new module can be hidden, and its header comes out too short. The step's ruff done criterion would then fail and force a fix-and-retry cycle. Instead, run the normal `run_ruff_check` (without `--ignore-noqa`) before writing the new module's header. `server.py` and `tests` are clean under their existing suppressions, so every rule it reports belongs to the new module. Keep the `--ignore-noqa` run only for trimming `server.py`'s header.

**Decisions**:

tasks

- In pr_info/steps/summary.md around line 68, change how each new module's ruff header is set. Before writing it, run the normal `run_ruff_check` (without `--ignore-noqa`) over `src` and `tests`, and take the header codes from that output. `server.py` and `tests` are already clean under their existing suppressions, so every code it reports belongs to the new module. Keep the broad `--ignore-noqa` run only for trimming `server.py`'s own header.

**Changes**:

applied
applied

## Round 3 — 2026-12-25

**Findings**:

pr_info/steps/summary.md:74 — medium — The plan says how to trim stale codes from `server.py`'s ruff header (the `--ignore-noqa` run), but not from its pylint header (`f-string-without-interpolation`, `unused-variable`). The issue requires removing stale codes in the step where code leaves. Add a per-step `run_pylint_check(extra_args=["--enable=useless-suppression"])` on `src`, and drop any code it reports as useless in `server.py`. My own reading of the moved blocks found neither message in them, so this is unlikely to trigger.

**Decisions**:

dismiss

**Changes**:

dismiss
