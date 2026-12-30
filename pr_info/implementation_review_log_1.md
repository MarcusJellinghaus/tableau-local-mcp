# review-implementation review log 1

## Round 1 — 2026-12-30

**Findings**:

docs/workbook-structure.md:216 — medium — Tool names written without brackets (`remove_calculated_field` here, `remove_worksheet` :218, `list_fields` :224, `save_workbook`/`create_workbook` :227 and :253, `rename_worksheet` :271, `rename_dashboard` :289) are not checked by `tests/test_workbook_structure.py`, because `_CALL` only matches `name(...)`. A rename in #245 can leave these stale while the guard test still passes, though the issue asks that every tool name on the page exists. Fix: write them as calls (e.g. `remove_calculated_field(field_name)`, `save_workbook()`), or make the test also check bare backticked names that are tool names.

**Decisions**:

tasks

- In docs/workbook-structure.md, write every tool name that currently appears as a bare backticked name as a call, so the `_CALL` regex in tests/test_workbook_structure.py checks it: `remove_calculated_field` (:216), `remove_worksheet` (:218), `list_fields` (:224), `save_workbook` and `create_workbook` (:227, :253), `rename_worksheet` (:271) and `rename_dashboard` (:289). Use the form the rest of the page uses, e.g. `remove_calculated_field(field_name)` or `save_workbook()`. Then add a check to tests/test_workbook_structure.py that fails when a backticked bare identifier on the page matches a registered tool name but is not written as a call, so later bare tool names can't skip the guard.

**Changes**:

applied
applied

## Round 2 — 2026-12-30

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
