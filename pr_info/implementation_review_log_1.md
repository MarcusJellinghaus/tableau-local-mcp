# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

`src/tableau_local_mcp/tools/workbook_check.py:88` — low — When the file changed or was removed on disk while edits are in memory, the tool still reads and fully checks the disk file, then throws those findings away. An `OSError` on that read (e.g. Tableau holding the file while it writes) raises `ToolFailure` instead of checking memory with the `NO_COMPARISON` note (decision 11). Read the disk only for its zip entries in that case, or treat the `OSError` like a missing file.
`src/tableau_local_mcp/checks/package.py:35` — low — `archive.testzip()` unpacks every entry, `.hyper` extracts included, on every `tableau_check_workbook` call. A read-only check of a large `.twbx` becomes slow in the MCP tool, not only in CI.
`src/tableau_local_mcp/checks/structure.py:13` — low — Imports the private helpers `_instances` and `_use_problem` from `references.py`. They are shared inside the `checks` package, so they should be public names.
`src/tableau_local_mcp/checks/read.py:64` — low — `read_twb` repeats the `.twb`-selection logic of `read_package` with a different rule: it raises `ValueError` for two `.twb` files, while `read_package` reads the first one. Only tests use it, so `src/` keeps a second reading path that could drift from the first.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/workbook_check.py (~line 88): when the disk file changed or was removed while edits are in memory, stop running the full check on the disk file. Read the disk only for what the comparison needs, its zip entries. Treat an OSError on that read the way a missing file is treated: check the in-memory workbook and add the NO_COMPARISON note (decision 11), with no ToolFailure. Add a test where the disk read raises OSError and the tool still returns the memory check with the NO_COMPARISON note.
- Rename the helpers `_instances` and `_use_problem` in src/tableau_local_mcp/checks/references.py to public names (e.g. `instances`, `use_problem`), since they are shared inside the checks package. Update every reference, including the import in src/tableau_local_mcp/checks/structure.py:13 and any tests.
- Remove the duplicate `.twb`-selection logic in `read_twb` (src/tableau_local_mcp/checks/read.py:64). Either delete `read_twb` and point its test callers at `read_package` or a test helper, or have `read_twb` and `read_package` share one selection function, so both follow the same rule when there are several `.twb` entries.

**Changes**:

applied
