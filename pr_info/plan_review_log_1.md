# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_3.md:30 — medium — The architecture doc changes cover only the write exception and the parameter rule. The issue's Docs item asks for the options in `docs/architecture/architecture.md` too (`--log-level`, `--log-file`, stderr vs JSON file, nothing on stdout), and planning_principles says CLI options are documented in `docs/`. Add a rule line for them.
pr_info/steps/step_1.md:101 — low — No test covers the issue's "Order" decision (a failed start creates no log file). It is cheap to add: `--project-dir <missing> --log-file <tmp>/x.log` → `SystemExit`, and `x.log` does not exist.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 30), extend the docs/architecture/architecture.md changes with a rule line describing the logging CLI options: `--log-level`, `--log-file`, plain-text logs go to stderr, `--log-file` writes JSON lines to the file, and nothing is ever written to stdout.
- In pr_info/steps/step_1.md (around line 101), add a test for the start order: running with `--project-dir <missing dir> --log-file <tmp>/x.log` raises `SystemExit` and `<tmp>/x.log` does not exist afterwards.

**Changes**:

applied
applied
applied
