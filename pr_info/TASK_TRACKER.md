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

<!-- Tasks populated from pr_info/steps/ by prepare_task_tracker -->

### Step 1: Find a field's column in the extract ([step_1.md](./steps/step_1.md))

- [x] Implementation (tests + production code): `extract_values.py` with `ExtractColumn`, `_extract_columns`, `_extract_column`; `.importlinter` layer line; architecture entry
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: The values of a column ([step_2.md](./steps/step_2.md))

- [x] Implementation (tests + production code): `_values_reply`, `_kind`, `_value_text` in `extract_values.py` after the Hyper probe; architecture entry extended
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 3: The options of `tableau_describe_hyper_table` ([step_3.md](./steps/step_3.md))

- [x] Implementation (tests + production code): `field`, `page`, `search` and validator on `HyperTableInput`; `_pick_table`; the `field` branch; description; snapshots regenerated; tool list measured
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 4: README and the LLM test plan ([step_4.md](./steps/step_4.md))

- [x] Implementation: `README.md` line; `tests/LLM_TEST_PLAN.md` HYP-09, HYP-02 Check column, Coverage row (values taken from a probe reply)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the base branch and fix the findings
- [ ] PR summary prepared
