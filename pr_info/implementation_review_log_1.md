# review-implementation review log 1

## Round 1 — 2027-01-01

**Findings**:

`src/tableau_local_mcp/tools/encodings.py:315` — low — When the same field is re-added and only something else changes (mark labels turned back on), the reply says `Added label …` although the field was already on the shelf.
`src/tableau_local_mcp/tools/worksheets_create.py:238` — low — If one `MONTH(…)` field is given in two inputs (e.g. columns and color), `errors` holds it twice and the two-spelling hint sentence is repeated in the error; build the hints from the de-duplicated names.

**Decisions**:

tasks

- In `src/tableau_local_mcp/tools/encodings.py` (around line 315), when the same field is already on the shelf and is re-added with only another setting changed (e.g. mark labels turned back on), make the reply describe what changed instead of saying `Added label …`. Add a test for this case.
- In `src/tableau_local_mcp/tools/worksheets_create.py` (around line 238), build the two-spelling month hints from the de-duplicated field names, so a `MONTH(…)` field given in two inputs (e.g. columns and color) does not repeat the hint sentence in the error. Add a test for this case.

**Changes**:

applied
applied
applied

## Round 2 — 2027-01-01

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
