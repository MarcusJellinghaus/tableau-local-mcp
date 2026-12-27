# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

`src/tableau_local_mcp/field_rename.py:155` — low — `_captions_re` also matches part of a caption that contains a comma: renaming a field `Area` or `sales` rewrites the entry `Area, sales` of another field in `field-captions` (e.g. to `VAT, sales`), and `_holds_old` then wrongly counts that action as naming the field. Only the reverse case (an old name that holds a comma) is tested in `tests/test_field_rename.py:222`; the case where a caption with a comma sits next to a renamed name it contains is untested.

**Decisions**:

tasks

- Fix `_captions_re` in src/tableau_local_mcp/field_rename.py:155 so it matches only a whole entry of the comma-separated `field-captions` list (an entry bounded by the start/end of the value or by the list separator), not a substring of an entry. For example, renaming `Area` or `sales` must leave another field's entry `Area, sales` unchanged. Make `_holds_old` use the same whole-entry match, so an action whose only matching entry is another field's `Area, sales` does not count as naming the renamed field.
- Add a test to tests/test_field_rename.py next to the existing comma case at line 222. One field's caption contains a comma (e.g. `Area, sales`), and a field whose name is part of that caption (e.g. `Area` or `sales`) is renamed. Assert that the `Area, sales` entry in `field-captions` is unchanged and that the action is not counted as naming the renamed field.

**Changes**:

rebase-needed

**Escalate reason**: rebase
