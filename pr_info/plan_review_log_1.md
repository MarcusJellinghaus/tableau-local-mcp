# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/step_4.md:185 — medium — The `tableauhyperapi` mypy override is decided by running mypy on `src` only. The only `src` import of `tableauhyperapi` is in `server.py`, and its `# mypy: ignore-errors` header hides the missing-type-info error there, so this run can never trigger the override. The package ships no `py.typed`, and `tests/conftest.py:8` and `tests/test_server.py:12` import it. Fix: decide the override with mypy on `src` + `tests`, as CI runs it.

pr_info/steps/step_5.md:7 — medium — "No changes to `pyproject.toml`" clashes with the step 4 gap above. When strict mypy reports `tableauhyperapi` as missing type information in the tests, step 5 can only add inline `# type: ignore[import-untyped]` comments. The issue wants a config override for that. Fix: move the override decision fully into step 4, or let step 5 add that one override.

pr_info/steps/summary.md:62 — medium — The files table leaves out `.claude/CLAUDE.md`, which this PR makes wrong. It says "there is no formatter or linter yet", "Don't fix or reformat code" and "Before every commit: don't run a formatter". That contradicts `format_code = true` (step 6) and epic #9's "Run the formatter before each commit". Fix: update those lines, as #7 did for the same file.

pr_info/steps/step_5.md:21 — low — The example `# noqa: S608 - fixed test data` puts the reason after the code without a second `#`. `.claude/knowledge_base/python.md` uses `# noqa: <CODE>  # <reason>`. Use `# noqa: S608  # fixed test data`.

**Decisions**:

tasks

- In pr_info/steps/step_4.md (around line 185), make the `tableauhyperapi` mypy override decision depend on running mypy on `src` + `tests`, as CI does, not on `src` only. Note that `server.py`'s `# mypy: ignore-errors` header hides the error in `src`, that `tableauhyperapi` ships no `py.typed`, and that `tests/conftest.py` and `tests/test_server.py` import it. Add the `[[tool.mypy.overrides]]` entry for `tableauhyperapi` in step 4 if that run reports missing type information.
- In pr_info/steps/step_5.md (around line 7), keep "No changes to `pyproject.toml`" consistent with step 4: state that step 4 owns the `tableauhyperapi` override, so step 5 must not add inline `# type: ignore[import-untyped]` comments for that import.
- Add `.claude/CLAUDE.md` to the files table in pr_info/steps/summary.md (around line 62), and add a plan step that updates its lines "there is no formatter or linter yet", "Don't fix or reformat code" and "Before every commit: don't run a formatter". They must match the new tooling (`format_code = true` from step 6) and epic #9's "Run the formatter before each commit", as #7 did for the same file.
- In pr_info/steps/step_5.md (around line 21), change the example `# noqa: S608 - fixed test data` to `# noqa: S608  # fixed test data`, the `# noqa: <CODE>  # <reason>` form used in .claude/knowledge_base/python.md.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

pr_info/steps/step_5.md:44 — medium — Step 5 edits test code (annotations, inline `# type: ignore[...]` / `# noqa` / `# pylint: disable` comments) but never runs the formatter before its commit. During step 5, `.claude/CLAUDE.md` still says "Before every commit: don't run a formatter", and `format_code` stays false until step 6. Unformatted output then fails the new `ruff-format` CI job on that commit, and it also fails step 6's check-only format run (`pr_info/steps/step_6.md:74`), which gives no fix path. Fix: add `run_format_code(target_directories=["tests"])` to step 5's ALGORITHM before the re-run of the checks, and say it overrides the CLAUDE.md line that step 6 replaces.

**Decisions**:

tasks

- In pr_info/steps/step_5.md (around line 44), add `run_format_code(target_directories=["tests"])` to the ALGORITHM after the test-code edits and before the checks are re-run. Add a note that this overrides the `.claude/CLAUDE.md` line "Before every commit: don't run a formatter", which step 6 replaces. Without it, step 5's commit fails the new `ruff-format` CI job and step 6's check-only format run.

**Changes**:

applied
applied

## Round 3 — 2026-12-25

**Findings**:

pr_info/steps/step_1.md:31 — high — Step 1 assumes mcp-coder's `deps` setup step reinstalls `.[dev]` partway through implementation, so pylint, mypy and pytest-xdist are in `.venv` from step 3 on. But mcp-coder's setup docs (`docs/configuration/setup.md:14-23`) say setup runs once, at the start of a workflow run, right after `git pull`, and not between tasks. Whether implement runs all steps in one workflow run was not confirmed in its docs. If it does, the tools are still missing at steps 3 and 4: their preconditions hit `.blocked.txt` and the run stalls. `.claude/knowledge_base/python.md` says to "apply requirement changes during planning so implementation starts in the updated Python environment". Fix: commit the dev-extra change to `pyproject.toml` on the branch during planning, not as implementation step 1. Then remove step 1 and renumber.
pr_info/steps/summary.md:45 — high — Deviation 1 ("Dev extra first (step 1)") rests on the same wrong premise that the `deps` step reinstalls `.[dev]` between implementation steps. Fix: drop the deviation and the step-1 row in the steps and files tables. Say instead that the dev extra was applied during planning.
pr_info/steps/step_3.md:12 — high — The precondition names "step 1, via mcp-coder's `deps` setup step" as where pylint gets installed. Under the current plan that does not happen inside the same implement run, so step 3 always blocks. The same applies to step 4's precondition for mypy and pytest-xdist. Fix: point both preconditions at the dev extra applied during planning.

**Decisions**:

tasks

- Move the dev-extra change to `pyproject.toml` (pylint, mypy, pytest-xdist and the other dev tools) out of implementation step 1 and apply it on the branch now, as a planning change. This follows `.claude/knowledge_base/python.md`: apply requirement changes during planning so implementation starts in the updated Python environment. Then delete pr_info/steps/step_1.md, renumber the remaining step files and every cross-reference between steps (e.g. step_5's reference to step 6's `format_code` and check-only format run), and keep the content of each step unchanged.
- In pr_info/steps/summary.md (around line 45), drop deviation 1 ("Dev extra first (step 1)") and remove the step-1 rows from the steps and files tables. State that the dev extra was applied to `pyproject.toml` during planning, so the tools are installed before implementation starts. Renumber the remaining rows to match the new step files.
- In the step that was step_3.md (pylint precondition, around line 12) and the step that was step_4.md (mypy and pytest-xdist precondition), replace the reference to "step 1, via mcp-coder's `deps` setup step" with the dev extra that was applied to `pyproject.toml` during planning.

**Changes**:

applied
applied
applied
applied

## Round 4 — 2026-12-25

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
