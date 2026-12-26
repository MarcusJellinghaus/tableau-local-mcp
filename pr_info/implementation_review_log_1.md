# review-implementation review log 1

## Round 1 — 2026-12-26

**Findings**:

`src/tableau_local_mcp/tools/workbook.py:201` — low — No test covers the bracket rule in `tableau_list_fields`: a direct `[Size [cm]]]` and the raw `Size [cm]` should give one row, and a raw field literally named `[x]` should stay separate from `x` (issue "Field list" decision, step 3 DATA). The existing tests only check `_unbracket` on its own, not how the list uses it to drop duplicates.

**Decisions**:

tasks

- Add tests for `tableau_list_fields` (src/tableau_local_mcp/tools/workbook.py around line 201) covering the bracket rule: (1) a workbook with a direct column `[Size [cm]]]` and a raw connection field `Size [cm]` lists exactly one row for that field; (2) a raw connection field literally named `[x]` and a field `x` stay two separate rows. Use sample workbooks with dummy data under tests/sample_workbooks/ or build the XML inline in the test.

**Changes**:

applied
applied

## Round 2 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
