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

## Round 2 — 2026-12-26

**Findings**:

`src/tableau_local_mcp/server.py:55` (not changed by pr_info/steps/step_1.md:39) — low — The `--project-dir` help text still says "the server reads and writes files only inside it". Once `--log-file` exists that is no longer true. Step 1 adds the write exception to the `--log-file` help but not to `--project-dir`'s, and step 3 changes only the README and the architecture doc.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 39), add a change to the `--project-dir` help text in src/tableau_local_mcp/server.py (line ~55): note the `--log-file` exception, e.g. "the server reads and writes files only inside it, except the log file given by --log-file".

**Changes**:

applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
