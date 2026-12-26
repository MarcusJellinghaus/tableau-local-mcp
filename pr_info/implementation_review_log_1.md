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
