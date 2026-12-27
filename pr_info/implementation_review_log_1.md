# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

`src/tableau_local_mcp/workbook_io.py:405` — low — When `strip_fingerprints` writes the new file, a failed content check reuses the save's message ("The workbook was not saved … the edits are still in memory"). The CLI then prints that for `fingerprint strip`, which has no edits and no memory. The issue named this problem as a reason to split `_write_temp` out, but the message itself was not changed.
`src/tableau_local_mcp/workbook_io.py:397` — low — `strip_fingerprints` parses the file at line 397, then `_write_temp` reads it again (and, for a `.twbx`, its other entries) with no stamp check in between. If another process changes the file in that window, strip can overwrite the change, or mix the old XML with newer archive entries. The save path guards against this with `_check_unchanged`; strip has no such guard.

**Decisions**:

tasks

- In src/tableau_local_mcp/workbook_io.py around line 405, give strip_fingerprints its own error message when the content check of the written file fails. It must not mention unsaved edits or in-memory state, because `fingerprint strip` has neither. For example, pass the message into _write_temp or make it a parameter. Then add a test that checks the CLI `fingerprint strip` failure output does not contain the save wording.
- In src/tableau_local_mcp/workbook_io.py around line 397, guard strip_fingerprints against the file changing between the parse and the write. Record the file stamp when it is read, then call _check_unchanged (or the same check) before writing or replacing the file, the same way the save path does. Add a test that changes the file between the read and the write, and checks that strip refuses to overwrite it.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

`docs/architecture/architecture.md:300` — low — The doc says `strip_fingerprints` runs "with no disk check". Since round 1 it compares the file's stamp before replacing it (`workbook_io.py:431`), so that statement is now wrong.

**Decisions**:

tasks

- In docs/architecture/architecture.md around line 300, remove the claim that strip_fingerprints runs "with no disk check". Say instead that it records the file's stamp when it reads the file, and refuses to replace the file if that stamp has changed before the write (the same guard the save path uses).

**Changes**:

applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
