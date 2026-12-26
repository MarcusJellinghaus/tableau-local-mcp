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

### Step 1: Zone helpers, used by the object, filter and container tools — [step_1.md](./steps/step_1.md)

- [x] Implementation: `_check_zone` and `_edge_notes` in `dashboard_xml.py`, used by `tableau_add_dashboard_object`, `tableau_add_dashboard_filter` and `tableau_add_dashboard_container`; architecture doc line; tests in `tests/tools/test_dashboard_bounds.py`
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: `tableau_set_dashboard_layout` checks the values it gets — [step_2.md](./steps/step_2.md)

- [ ] Implementation: `_check_zone` on given `x`/`y`/`w`/`h`, edge note for the moved zone, `except ValueError`; tests in `tests/tools/test_dashboard_bounds.py`
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 3: `tableau_set_dashboard_size` checks fixed and range sizes — [step_3.md](./steps/step_3.md)

- [ ] Implementation: `_DASHBOARD_SIZE_MAX` and `_check_dashboard_size` in `dashboard_xml.py`, used for fixed width/height and range bounds; tests in `tests/tools/test_dashboard_bounds.py`
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 4: `tableau_create_dashboard` checks its size and custom placements — [step_4.md](./steps/step_4.md)

- [ ] Implementation: check `width`/`height` and, for `layout='custom'`, each sheet's `x`/`y`/`w`/`h`; edge notes; `except ValueError`; tests in `tests/tools/test_dashboard_bounds.py`
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 5: `tableau_modify_dashboard` checks a new size and an added worksheet — [step_5.md](./steps/step_5.md)

- [ ] Implementation: check given `new_width`/`new_height` and the `add_ws_*` values when `add_worksheet` is given; edge note for the added zone; tests in `tests/tools/test_dashboard_bounds.py`
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 6: `tableau_build_layout_tree` checks given and computed values — [step_6.md](./steps/step_6.md)

- [ ] Implementation: `_build_zone` gets the node path; check given and computed `x`/`y`/`w`/`h`; edge notes in the reply; tests in `tests/tools/test_dashboard_tree.py`
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 7: Parameter descriptions give the ranges — [step_7.md](./steps/step_7.md)

- [ ] Implementation: range in every dashboard size and position field description; `TOOL_LIST_LIMIT` raised only if the tool list no longer fits
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the base branch
- [ ] PR summary prepared
