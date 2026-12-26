# review-implementation review log 1

## Round 1 — 2026-12-26

**Findings**:

The diff for #115 is correct and meets the issue's requirements. I found two low-severity duplication points and nothing blocking. I made no changes and ran no checks, since this round is review only.

src/tableau_local_mcp/tools/worksheets_modify.py:207 — low — The "no dashboard shows this sheet" check copies the view-zone rule from `_dashboard_sheets` in `action_xml.py:39` instead of reusing it. It also scans every `<zone>` in the workbook, including `devicelayouts`, which `_dashboard_sheets` deliberately skips. A sheet that only a device layout shows therefore gets no note.
tests/tools/test_worksheets_manage.py:132 — low — `_no_sheet_2_window` is a third copy of the helper that already exists in `tests/schema_cases/cases_worksheets.py` and as `_NO_SHEET_2_WINDOW` in `tests/tools/test_worksheets_modify.py:324`. One shared helper would do.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/worksheets_modify.py around line 207, remove the copied view-zone rule. Decide whether a dashboard shows the sheet by reusing `_dashboard_sheets` from action_xml.py, or a small shared helper taken from it, so device-layout zones are skipped the same way in both places. Add or adjust a test for a sheet that only a device layout shows, so the note behaviour is pinned down.
- Remove the duplicate `_no_sheet_2_window` helper in tests/tools/test_worksheets_manage.py:132 and the `_NO_SHEET_2_WINDOW` copy in tests/tools/test_worksheets_modify.py:324. Have both test modules use the single helper in tests/schema_cases/cases_worksheets.py, or move that helper to a shared test utility module and import it from all three places.

**Changes**:

rebase-needed

**Escalate reason**: rebase
