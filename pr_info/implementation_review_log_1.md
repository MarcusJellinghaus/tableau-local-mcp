# review-implementation review log 1

## Round 1 — 2026-12-24

**Findings**:

`tests/test_server.py:132` — low — There is no test for a file that is removed while it has unsaved edits. The issue says a read then returns the cached tree and the save refuses. The existing removal test only covers a read with no edits. Add one: read, add a calculated field, delete the file, then check that the edit is still visible and that the save returns an error.

**Decisions**:

tasks

- Add a test in tests/test_server.py next to the existing removal test (around line 132) for a file removed while it has unsaved edits: read the workbook, add a calculated field, delete the file from disk, then check that a further read still returns the cached tree with the calculated field, and that the save returns an error instead of writing the file.

**Changes**:

applied
applied

## Round 2 — 2026-12-24

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
