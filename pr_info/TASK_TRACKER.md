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

### Step 1: Move worksheet create and duplicate tools to `worksheets_create` — [step_1.md](./steps/step_1.md)

- [x] Implementation: move the 4 symbols to `tools/worksheets_create.py`, add header lines and docstring, restore the registration block with `worksheets_create`, remove banners, confirm `import copy` is dropped, update `tests/test_round_trips.py` imports
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Move worksheet shelf and mark tools to `worksheets_modify` — [step_2.md](./steps/step_2.md)

- [x] Implementation: move the 8 symbols to `tools/worksheets_modify.py`, add header lines and docstring, delete the stray `_resolve_field_ref` import from `server`, restore the registration block with `worksheets_modify`, remove banners
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 3: Move worksheet management tools to `worksheets_manage` — [step_3.md](./steps/step_3.md)

- [x] Implementation: move the 10 symbols to `tools/worksheets_manage.py`, add header lines and docstring, restore the registration block with `worksheets_manage`, remove banners (keep `# Tier 2: Safe Write Tools`)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 4: Move combo chart tool to `worksheets_combo` — [step_4.md](./steps/step_4.md)

- [ ] Implementation: move the 2 symbols to `tools/worksheets_combo.py`, add header lines and docstring, restore the registration block with `worksheets_combo` (must match `summary.md`), remove banner (keep the Tier 4 banner)
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the base branch
- [ ] PR summary prepared
