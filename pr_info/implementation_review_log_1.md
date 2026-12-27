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

## Round 2 — 2026-12-27

**Findings**:

`docs/architecture/architecture.md:9` — medium — The intro still says "The server has 82 tools". This PR adds `tableau_check_workbook`, and the issue requires the count to change in `architecture.md`. `README.md` was updated to 83; this line was missed.
`src/tableau_local_mcp/checks/references.py:294` — medium — Findings on datasource-level actions (`datasources/datasource/actions/*`, `in_workbook=False`) get kind `action`, so they carry the hint `→ tableau_remove_action`. That tool only removes workbook-level actions ("Actions of a datasource are not touched", `tools/actions.py:361`), so the hint can't fix the finding. That breaks decision 13 ("each entry proven by a test"). Give datasource-action findings a kind with no hint, or prove a tool that removes them.
`src/tableau_local_mcp/checks/references.py:298` — medium — The same wrong `tableau_remove_action` hint is attached to unknown-field findings on datasource-level actions. `test_datasource_action_is_checked` covers the finding but not the hint.

**Decisions**:

tasks

- Update docs/architecture/architecture.md:9 from "The server has 82 tools" to 83 tools, to match README.md and the new tableau_check_workbook tool.
- In src/tableau_local_mcp/checks/references.py (~lines 294 and 298), stop attaching the `→ tableau_remove_action` repair hint to findings on datasource-level actions (`datasources/datasource/actions/*`, in_workbook=False), because that tool removes only workbook-level actions. Use a separate finding kind with no repair hint for both the broken-reference and the unknown-field findings on datasource actions. Extend test_datasource_action_is_checked to assert that these findings carry no tableau_remove_action hint.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

`docs/architecture/architecture.md:325` — low — The unchanged line "its tests run `check_workbook`" names a function this PR removed with `tests/workbook_check.py`; it should name `check_file` / `package_changes` from `tableau_local_mcp.checks`.

**Decisions**:

dismiss

**Changes**:

dismiss
