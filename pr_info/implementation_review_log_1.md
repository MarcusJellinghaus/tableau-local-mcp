# review-implementation review log 1

## Round 1 — 2026-12-26

**Findings**:

NO FINDINGS at critical, high or medium. One low finding:

`src/tableau_local_mcp/worksheet_xml.py:333` — low — A sheet whose window has no `<cards>` element can still be hidden, and the call reports success, but later placements don't count it as hidden. `_hide_title` (line 296) sets `show-title='false'` on the existing zones and leaves the window unchanged. Placing the sheet later then shows its title, which is the bug this issue fixes, here in a narrow edge case. This narrowing was a deliberate plan-review decision. Fix it either by making `_hide_title` refuse such a window or say so in its reply, or by accepting the gap and noting it in the docstring.

**Decisions**:

tasks

- In src/tableau_local_mcp/worksheet_xml.py, when _hide_title (around line 296) hides the title of a sheet whose window has no <cards> element, keep the current behaviour (set show-title='false' on the existing zones) but add a note to the tool's reply. The note should say the hidden state is not recorded on the window, so a later placement of this sheet will show its title again. Document this limit in the _hide_title docstring, and add a test that checks the reply note for a window without <cards>.

**Changes**:

applied
applied

## Round 2 — 2026-12-26

**Findings**:

Review done: no critical, high or medium findings. The changed tests pass (103 in the title, layout-tree and client files, plus 17 passed and 3 skipped in `tests/test_project_dir.py`).

src/tableau_local_mcp/tools/worksheets_manage.py:399 — low — With `hide_title=True` or `False`, a whitespace-only `title_text` (e.g. `"  "`) counts as a text: it overwrites the kept title with a blank one and passes the font-options check. The issue's table says an empty text keeps the old one, and text zones in this branch treat blank text as empty. A `.strip()` check in the font check (line 382) and in `write` (line 399) would line it up.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/worksheets_manage.py, treat a whitespace-only title_text (e.g. "  ") as empty, the same way text zones on this branch do. Apply a .strip() check both in the font-options check (around line 382) and in the write decision (around line 399), so a blank text keeps the existing title text and does not count as a given text. Add tests for hide_title=True and hide_title=False with title_text="  ". Each should check that the old title text is kept and that font options alone are handled the same way as for an empty text.

**Changes**:

applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
