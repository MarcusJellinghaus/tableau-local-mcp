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

### Step 1: Probe baseline, then clean up `encodings.py` — [step_1.md](./steps/step_1.md)

- [x] Implementation (scratch probe + baseline from unchanged code, then `encodings.py` clean-up)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Clean up `formatting.py` — [step_2.md](./steps/step_2.md)

- [x] Implementation (`formatting.py` clean-up, probe passes)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 3: Clean up `themes.py` — [step_3.md](./steps/step_3.md)

- [x] Implementation (`themes.py` clean-up, probe passes)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 4: Clean up `annotations.py` — [step_4.md](./steps/step_4.md)

- [x] Implementation (`annotations.py` clean-up, probe passes)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 5: Clean up `tooltips.py`, final verification — [step_5.md](./steps/step_5.md)

- [x] Implementation (`tooltips.py` clean-up, probe passes with `REQUIRE_ALL_TEXTS = True`, probe files deleted)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the steps and summary
- [ ] PR summary prepared (including the twelve client-visible text changes, old → new, from `summary.md`)
