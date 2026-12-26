# review-implementation review log 1

## Round 1 — 2026-12-26

**Findings**:

Review of the #114 branch (round 1): no correctness or requirement problems found. The implementation covers everything the issue asks for, and every test case it lists is written. Checks were not run, since this was a review-only turn. Two low findings:

src/tableau_local_mcp/tools/hyper.py:193 — low — The `extract_name` field text on `HyperTableInput` and `HyperQueryInput` (also at line 345) only says "If omitted, the only extract is used". It does not say that leaving it out with several extracts returns an error listing the names, which the issue asks for. The same `Field` is also copied in both models; one shared definition would avoid the duplication.
tests/tools/test_hyper.py:345 — low — The test docstrings here and at line 588 describe history ("as before several were listed", "from before extract_name existed") instead of what the code does. CLAUDE.md says that belongs in the commit message.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/hyper.py, rewrite the `extract_name` Field description (HyperTableInput ~line 193, HyperQueryInput ~line 345) so it also says that leaving it out when the workbook has several extracts returns an error listing the available extract names. Define the Field once (e.g. a module-level shared Field/Annotated type) and use it in both models instead of copying it.
- In tests/tools/test_hyper.py, rewrite the test docstrings at ~line 345 and ~line 588 so they say what the code does and why (e.g. 'a single-extract .twbx works without extract_name') and drop the history wording ('as before several were listed', 'from before extract_name existed').

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

src/tableau_local_mcp/tools/hyper.py:106 — low — `tableau_list_hyper_tables` reads the entry names once, then calls `_resolve_hyper_path` once per entry, and each call takes a new stamp of the `.twbx`. If the workbook changes on disk partway through the listing, `_unpack` deletes the whole workbook folder, including the extracts this same call has already unpacked. The listing then fails with a misleading "Could not open extract …", or with "No extract named …". Fix: take the stamp once and call `_unpack(path, stamp, n)` directly for every entry.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/hyper.py (`tableau_list_hyper_tables`, ~line 106), take the `.twbx` stamp once before the loop and call `_unpack(path, stamp, name)` directly for every extract entry, instead of calling `_resolve_hyper_path` per entry. Each per-entry call takes a new stamp, so a workbook change mid-listing deletes extracts that call already unpacked.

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
