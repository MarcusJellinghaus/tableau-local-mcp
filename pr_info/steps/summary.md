# Summary: Clean saves (#85)

Issue #85: a save changes only what was edited, so a PR diff shows the edit and nothing else. The
server leaves no temp folders behind.

## Goals (from the issue)

- XML is written in Tableau's own style: single quotes, ` />`, attributes sorted with `xmlns` last,
  Tableau's file start, 2-space indentation of new elements. Line endings follow the source file.
- Untouched parts of a file saved by Tableau stay byte-identical for the constructs the sample
  `tests/sample_workbooks/basic/demo.twbx` covers. For the rest, only the content is guaranteed.
- The writer never changes content: a content check (c14n2) runs before the file is replaced.
- `.twbx`: entry order, timestamps, compression types, attributes and the archive comment are kept,
  also for the replaced `.twb` entry. The same content gives the same bytes.
- A save with nothing changed since the read writes nothing, makes no backup and says so.
- The `.twb` of a `.twbx` is read straight from the zip, without a temp folder.
- Hyper logs and extracts go into one temp folder per server, deleted on exit. A replaced extract is
  deleted at once.

## Architectural / design changes

| Area | Before | After |
|---|---|---|
| XML output | `tree.write(..., pretty_print=True)` (lxml style: `"`, `/>`, LF) | New module `twb_writer.py`: indents a copy of the tree, writes it in Tableau's style, checks the content |
| Indentation | None for new elements | `indent_copy()` at save time, on a copy: only elements with children and no real text; whitespace-only text with a line break in an element without children (not `<run>`) becomes `None`, so a removed only child gives `<worksheets />` |
| Content check | None | `workbook_bytes()` parses its own output again and compares c14n2 with the indented copy; a difference raises `ValueError`, nothing is written, edits stay in memory |
| Line ending | Always LF | Read at save time from the source `.twb` bytes (the file was just checked unchanged on disk), so no new state is stored |
| Reading a `.twbx` | `.twb` extracted to a `tableau_mcp_*` temp folder that is never deleted | `.twb` bytes read with `ZipFile.read`, parsed from memory; `_resolve_twb_path` removed |
| Writing a `.twbx` | `.twb` written to a temp file and added with `ZipFile.write` (new timestamp, new compression); comment dropped | Every entry written with `writestr(copy.copy(source_info), data)`; archive comment copied; no temp folder |
| Save without edits | Rewrites the file and makes a backup | `_tree_hash` equals the hash stored at parse time → no write, no backup, a reply that is not an error |
| Save return value | `str | None` (backup path) | `tuple[bool, str | None]`: (written, backup path) |
| Hyper temp files | `hyper_logs_*` and `tableau_hyper_*` folders, never deleted | One `tableau_local_mcp_*` folder per server, created on first use, deleted through `atexit`; `logs/` plus one `mkdtemp` subfolder per extract; a replaced extract file is deleted at once |

Order of checks on save: changed on disk → nothing changed → read-only file. Atomic replace, the
second changed-on-disk check and the file mode stay as they are.

Layering: `twb_writer` joins the lowest `.importlinter` layer (`app | state | xml_helpers |
models_common | twb_writer`); `workbook_io` imports it. `main()` is not changed (cleanup is
`atexit`), which avoids a conflict with #86.

Decisions taken in the discussion:

- The leftover-whitespace rule above (`<run>` excluded) is accepted as the way to tell an indentation
  leftover from real text.
- Reply for a save without changes: `No changes since the workbook was read: nothing written, no backup made.`
- lxml's `etree.indent` is not used: it also indents elements with real text (mixed content), which
  the issue forbids and the content check could not catch.
- `context.clear()` stays as it is: everything left in the temp folder is deleted on exit.
- Fingerprint removal (#92) is out of scope.

## Files

Created:

- `src/tableau_local_mcp/twb_writer.py`
- `tests/test_twb_writer.py`
- `tests/test_sample_workbook.py`

Modified:

- `src/tableau_local_mcp/workbook_io.py`
- `src/tableau_local_mcp/hyper_engine.py`
- `src/tableau_local_mcp/tools/workbook.py`
- `.importlinter`
- `docs/architecture/architecture.md`
- `README.md`
- `.gitattributes`
- `.claude/CLAUDE.md`
- `tests/conftest.py` (docstring only)
- `tests/test_save_workbook.py`
- `tests/test_failed_calls.py`
- `tests/test_project_dir.py`
- `tests/test_hyper_engine.py`

## Steps

1. `twb_writer` module: indent, serialize, content check.
2. Read the `.twb` of a `.twbx` straight from the zip.
3. Rebuild `.twbx` archives with the source entries' metadata and comment.
4. Save through `twb_writer`; sample workbook tests.
5. A save without changes writes nothing.
6. One Hyper temp folder per server, deleted on exit.
7. Docs and repository files.
