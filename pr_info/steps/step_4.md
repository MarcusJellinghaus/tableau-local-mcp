# Step 4: CI job `check-sensitive-files`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md`: copy the
> `check-sensitive-files` job from mcp-coder's `ci.yml` into `.github/workflows/ci.yml`, with this
> project's watch list. Run the project's checks, then commit (one commit).

## WHERE

`.github/workflows/ci.yml`: new job directly after `check-forbidden-folders`.

## WHAT

Read the job from reference project `mcp_coder`, file `.github/workflows/ci.yml`, and copy it
verbatim with exactly these changes:

- Comment above the job: `# PR only, advisory: warns when a PR changes sensitive files; never
  fails on findings.` (drop `(#1431)`, an mcp-coder issue). Keep the second comment line about
  `HEAD^1` and `fetch-depth: 2`.
- `WATCH_LIST=(/pyproject.toml /.claude/agents/ /.claude/skills/ /.github/workflows/)`
  (drop mcp-coder's `epic_run_hook.py` entry).

Everything else unchanged: `if: github.event_name == 'pull_request'`, the checkout pin with
`fetch-depth: 2`, the rule reading from `HEAD^1:.mcp-file-access`, warnings and the step summary.

## HOW

Advisory: the script emits `::warning` annotations and a step-summary table and never exits
non-zero on findings.

## ALGORITHM (existing script, not rewritten)

```
RULES = .mcp-file-access of the base tip (HEAD^1)
CHANGED = files changed between HEAD^1 and HEAD
for each path: reasons = read-only rule | rules file | watch list match
  if reasons: emit ::warning and add a table row
write the table (or "No sensitive files changed.") to the step summary
```

## DATA

Step summary: markdown table `| File | Reasons |`.

## TESTS

- No test files. The job runs on PRs only; the user checks it on the PR run.
- After the commit, push the branch and verify with `check_branch_status` that the existing
  push-run CI jobs still pass, so a YAML or indentation error in the workflow is caught in this
  step, not in step 5.
- Slow or integration tests: none.
