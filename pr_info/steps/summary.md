# Summary: Find and strip Tableau workbook fingerprints (#92)

## Goal

Tableau writes a device and author fingerprint into every saved workbook: up to 8 attributes on
the root `<workbook>` and one `WorkbookFingerprinting` entry in the
`<document-format-change-manifest>`. This PR adds one implementation that finds and removes them,
and uses it in three places:

- **CLI:** `tableau-local-mcp fingerprint check <files...>` and `tableau-local-mcp fingerprint strip <files...>`
- **CI:** a `push-checks` matrix entry runs `fingerprint check` on every tracked `.twb` / `.twbx`
- **MCP server:** `tableau_save_workbook` strips the fingerprint whenever it writes (only a save with edits writes)

## What matches

- Attribute names, on the root `<workbook>` only, plain or with the prefix
  `_.fcp.WorkbookFingerprinting.<true|false>...`:
  `author-id`, `creator-author-id`, `machine-id`, `creator-machine-id`, `license-type`,
  `creator-license-type`, `site-id`, `creator-site-id`.
- The manifest entry `WorkbookFingerprinting`, a direct child of the root's manifest, in the same
  two forms (the prefixed manifest form is an assumption; only the plain form has been seen).
- All other `_.fcp.*` names stay untouched. A manifest left empty stays as an empty element.
- Findings, output and replies hold names only, never the ID values.

## Architectural / design changes

| Change | Where | Why |
|---|---|---|
| New tree module, imports only `lxml` and `re` | `src/tableau_local_mcp/fingerprints.py`, lowest import layer beside `formula_text \| checks` | `workbook_io` needs it for the save, so it must sit below `workbook_io`; it can't use `xml_order._MANIFEST` and defines its own constant |
| Shared "build the new file as a temp file next to the workbook" step | `_write_temp(filepath, given, tree) -> str` in `workbook_io.py`, split out of `_save_workbook_to_disk` | Save and strip need the same sequence (read source, `workbook_bytes`, write `.twb` or rebuild `.twbx`, fsync, copymode); each caller keeps its own checks and `os.replace` |
| Two public path functions | `find_fingerprints(path)`, `strip_fingerprints(path)` in `workbook_io.py` | They use its private readers and `_write_temp`; no new module or layer needed |
| Save strips a copy | `_save_workbook_to_disk` strips a deep copy after the "nothing changed" check and returns `(written, backup, removed)` | A save without edits writes nothing (#85); a failed save keeps the cached tree, fingerprint included |
| New command module | `src/tableau_local_mcp/fingerprint_command.py`, layer beside `hyper_engine \| worksheet_view \| extract_values`; one new `_COMMANDS` entry | Above `workbook_io`, below `tools`; imports no tool module, so it starts fast |
| Rule changes | `docs/architecture/architecture.md` | `fingerprint strip` is the exception to "only `tableau_save_workbook` changes a user's workbook on disk", and also writes any path given |

The command catches `(*_UNREADABLE, ValueError, EOFError, ToolFailure)` per file: an uncaught
exception would end Python with exit code 1, which reads as "fingerprint found".

Exit codes: `check` 0 clean, 1 found; `strip` 0 on success; both 2 for a missing file, a folder, a
wrong type, an unreadable file, a failed write (read-only included) and for usage errors. One line
on stderr per failed file; the other files are still handled. The overall code is the highest per
file.

`strip` makes no `.bak` (the write is atomic, a backup would keep the ID) and writes nothing for a
clean file. `strip` on a file a running server holds with unsaved edits changes its stamp, so the
server refuses the next save.

## Test fixture

One helper `fingerprint(prefixed: bool = True)` in `tests/check_samples.py` returns the two
`(old, new)` replacements that put a fingerprint with dummy IDs into the sample XML. The unit
tests use it with the existing `damage` fixture; `BEFORE["SAVE-07"]` uses it through `_with`. No
workbook with a fingerprint is committed: the new CI check would fail on it.

## Files

Created:

- `src/tableau_local_mcp/fingerprints.py`
- `src/tableau_local_mcp/fingerprint_command.py`
- `tests/test_fingerprints.py`
- `tests/test_fingerprint_files.py`
- `tests/test_save_fingerprint.py`
- `tests/test_fingerprint_command.py`

Modified:

- `.importlinter`
- `src/tableau_local_mcp/workbook_io.py`
- `src/tableau_local_mcp/tools/workbook.py`
- `src/tableau_local_mcp/__main__.py`
- `tests/check_samples.py`
- `tests/description_snapshot.json`
- `tests/test_mcp_client.py` (only if the tool list passes `TOOL_LIST_LIMIT`)
- `tests/llm_test_setups.py`
- `tests/LLM_TEST_PLAN.md`
- `tests/test_llm_test_run.py`
- `.github/workflows/ci.yml`
- `docs/architecture/architecture.md`
- `README.md`
- `tests/sample_workbooks/basic/README.md`

## Steps

1. Tree module `fingerprints.py` and the test fixture helper
2. `_write_temp` split, `find_fingerprints` and `strip_fingerprints`
3. `tableau_save_workbook` strips the fingerprint
4. The `fingerprint` command
5. CI matrix entry
6. LLM test case SAVE-07
7. Docs
