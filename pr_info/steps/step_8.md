# Step 8 — `.claude/CLAUDE.md` rule and final verification

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_8.md` exactly.
> Remove one sentence from `.claude/CLAUDE.md`, run the final verification, and delete the scratch probe files.
> Produce exactly one commit, containing only `.claude/CLAUDE.md` (plus any module whose docstring item 2 of the final verification fixes).

## Preconditions

- Steps 1–7 are committed, and none of the seven modules still has a header line (`# mypy: ignore-errors`, `# ruff: noqa`, `# pylint: disable`). If not, write one line to `pr_info/.blocked.txt` and stop.
- `.scratch/probe_36_before.json` and `.scratch/test_probe_36.py` exist. If not, write one line to `pr_info/.blocked.txt` and stop.
- If the MCP tools refuse to write `.claude/CLAUDE.md`, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`.claude/CLAUDE.md`, section "Code quality checks".

## WHAT / HOW

Delete exactly this sentence:

> The modules under `tools/` carry their exceptions as header lines; don't fix their findings unless asked.

The rest of the paragraph stays. Other modules may still have header lines; delete the sentence anyway.

## Final verification (no commit of its own)

1. Run the probe with `env_vars={"PYTHONHASHSEED": "0"}`. It must pass, and `.scratch/probe_36_diff.json` must list exactly the 13 entries in `ALLOWED`: no more, no fewer.
2. Each old → new value in the diff must match the "Client-visible changes" table in `summary.md`, whose texts the issue fixes. If one doesn't, fix that docstring in the source module and rerun the probe; the fixed module goes into this step's commit, so the total stays eight commits. Never edit `summary.md` to match the source. Then delete the scratch files: `.scratch/test_probe_36.py`, `probe_36_before.json`, `probe_36_after.json`, `probe_36_diff.json`, and the directory `.scratch/probe_36_work/`.
3. `git diff origin/main --stat -- tests/ pyproject.toml` must be empty: the test count and the config are unchanged.
4. Run the full test suite and the tool snapshot test (`tests/test_tool_snapshot.py`): both green.
5. In the seven modules, the only suppressions are the two `# noqa: S306` comments in `workbook.py`. There is no `# type: ignore`.

## ALGORITHM / DATA

None.

## TESTS

- Test files written or changed: none.
- Slow or integration tests: none.
- Checks: the project's checks. Then the formatter, then commit `.claude/CLAUDE.md` (plus any module fixed in final-verification item 2) only.

Commit message: `docs(claude): drop the rule to leave tools/ findings unfixed`
