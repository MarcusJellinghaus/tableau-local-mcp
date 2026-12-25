# Task Status Tracker

## Instructions for LLM

This tracks **Feature Implementation** consisting of multiple **Tasks**.

**Summary:** See [summary.md](./steps/summary.md) for implementation overview.

**How to update tasks:**

1. Change [ ] to [x] when implementation step is fully complete (code + checks pass)
2. Change [x] to [ ] if task needs to be reopened
3. Add brief notes in the linked detail files if needed
4. Keep it simple - just GitHub-style checkboxes

**Task format:**

- [x] = Task complete (code + all checks pass)
- [ ] = Task not complete
- Each task links to a detail file in steps/ folder

---

## Tasks

### Step 1: One-time format of all Python files — [step_1.md](./steps/step_1.md)

- [ ] Implementation: run `ruff format` + import sorting over `src/` and `tests/`, formatting only (tests + production code)
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 2: Legacy exceptions as header lines in `server.py` — [step_2.md](./steps/step_2.md)

- [ ] Implementation: add the measured mypy, ruff and pylint header lines above the module docstring (tests + production code)
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 3: Tool config, CI, file-size allowlist, `.gitignore` — [step_3.md](./steps/step_3.md)

- [ ] Implementation: tool config in `pyproject.toml`, CI jobs in `ci.yml`, `.large-files-allowlist`, cache folders in `.gitignore`, scratch probe (tests + production code)
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 4: Fix the strict findings in the tests — [step_4.md](./steps/step_4.md)

- [ ] Implementation: fix every strict finding in `tests/*.py`, behaviour unchanged (tests + production code)
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 5: Turn on mcp-coder's default checks and formatting — [step_5.md](./steps/step_5.md)

- [ ] Implementation: delete the bindings table and set `format_code = true` in `mcp-coder.toml`; update the stale tooling lines in `.claude/CLAUDE.md` (tests + production code)
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against `main`
- [ ] PR summary prepared
