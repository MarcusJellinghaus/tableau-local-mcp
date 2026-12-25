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

### Step 1: Baseline probe, then clean `models_common.py` — [step_1.md](./steps/step_1.md)

- [x] Implementation (scratch probe and baselines first, then `models_common.py` clean-up)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Clean `workbook_io.py` — [step_2.md](./steps/step_2.md)

- [x] Implementation (probe run + `workbook_io.py` clean-up)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 3: Clean `hyper_engine.py` — [step_3.md](./steps/step_3.md)

- [ ] Implementation (probe run + `hyper_engine.py` clean-up)
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 4: Clean `xml_helpers.py`, update CLAUDE.md, final verification — [step_4.md](./steps/step_4.md)

- [ ] Implementation (`xml_helpers.py` clean-up, CLAUDE.md sentence, final verification, scratch probe files deleted)
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the base branch
- [ ] PR summary prepared (states that no client-visible text changed, naming the `list_tools()` probe that matched its step-1 baseline as the proof)
