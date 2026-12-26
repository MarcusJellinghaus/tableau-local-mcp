# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:74 — medium — `workbook_bytes` reparses the writer's output with `etree.parse` but does not catch `XMLSyntaxError`, which is not a `ValueError`. If the output is not well-formed XML, the save fails with `Error saving workbook: XMLSyntaxError` instead of the specified content-check message ("nothing was written, the edits are still in memory"). The algorithm should turn a parse failure into the same `ValueError`.
pr_info/steps/step_1.md:94 — medium — The content-check test says "drop a character" but doesn't say which one. Dropping a markup character makes the reparse raise `XMLSyntaxError`, so the `ValueError` assertion would depend on which character the implementer picks. Pin a change that stays well-formed (e.g. one character of an attribute value), and add a second case where the output is not well-formed.
pr_info/steps/step_3.md:49 — medium — `test_same_content_gives_same_twbx_bytes` already passes on the current code whenever both saves fall in the same 2-second zip timestamp window: `ZipFile.write` stamps the `.twb` entry with the current time, so both archives get the same stamp. Under TDD it is not a failing test first. Make the two saves happen at different times (e.g. set an old mtime on the source, or patch the clock between saves) so the old behaviour fails.
pr_info/steps/step_2.md:46 — low — `test_reading_twbx_leaves_no_temp_folder` checks reading (`_parse_workbook` / `_read_twb_bytes`) but is placed in `tests/test_save_workbook.py`. That breaks the planning rule that tests mirror source structure. It belongs with the other `workbook_io` read tests, e.g. `tests/test_project_dir.py` next to the removed `_resolve_twb_path` test.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 74), change the `workbook_bytes` algorithm so that an `etree.XMLSyntaxError` raised while reparsing the writer's output is caught and raised again as the same `ValueError` content-check message ("nothing was written, the edits are still in memory"). A malformed output must fail the save with that message, not with `Error saving workbook: XMLSyntaxError`.
- In pr_info/steps/step_1.md (around line 94), pin the content-check test to a change that keeps the XML well-formed, such as changing one character of an attribute value, and assert the `ValueError`. Add a second test case where the output is not well-formed XML and assert that it raises the same `ValueError` message.
- In pr_info/steps/step_3.md (around line 49), make `test_same_content_gives_same_twbx_bytes` fail on the current code. Make the two saves happen at different times, for example by setting an old mtime on the source or by patching the clock between saves, so that the current behaviour (zip entries stamped with the current time) gives different bytes.
- In pr_info/steps/step_2.md (around line 46), move `test_reading_twbx_leaves_no_temp_folder` out of `tests/test_save_workbook.py` and into the `workbook_io` read tests (`tests/test_project_dir.py`, next to the removed `_resolve_twb_path` test), so the tests mirror the source structure.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_5.md:47 — medium — The issue sets the check order on save: changed on disk → nothing changed → read-only. The plan tests only the last two (no-change on a read-only file). No test covers changed on disk before nothing changed. Add a case: read, change the file on disk with no edits in memory, then save. The reply must be the "changed on disk" error, not `No changes`. Without it, swapping checks 1 and 2 still passes every test.
pr_info/steps/step_6.md:55 — low — `test_replaced_extract_is_deleted` rewrites the `.twbx` and relies on a new stamp. A rewrite with identical content keeps the size, and on a coarse-mtime filesystem it can also keep the mtime. No re-extract then happens and the test fails. Pin the change explicitly: set a different mtime with `os.utime` or change the content size.

**Decisions**:

tasks

- In pr_info/steps/step_5.md (around line 47), add a test for the check order between 'changed on disk' and 'nothing changed': read the workbook, change the file on disk with no edits in memory, then save. Assert that the reply is the 'changed on disk' error and not `No changes`.
- In pr_info/steps/step_6.md (around line 55), make the file change in `test_replaced_extract_is_deleted` explicit. After rewriting the `.twbx`, set a different mtime with `os.utime`, or change the content size, so that the re-extract always happens, even on filesystems with coarse mtimes.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
