# Issue #211: read_xml, show and search the XML inside a workbook

## Goal

- A new read-only tool `read_xml` for `.twb` and `.twbx`: show one part of the workbook XML, or
  search it, with secrets hidden.
- `describe_workbook` lists the files inside a `.twbx`, and its cut overview names the right input
  (`sheet_name`).

The issue text is the specification. Its "Decisions" and "Defaults taken in the analysis" apply.

## Design

**Flow of `read_xml`:**

```
cached tree -> deep copy -> hide values -> indent_copy -> numbered_text
            -> pick lines (a part, or search hits) -> cut at the reply limits
```

- Hiding runs before showing and searching, so neither can reveal a secret.
- Only attribute values change. No element is removed, so line numbers stay those of the whole
  written workbook.
- Nothing is written to disk and the cached tree is never changed.

**Architectural changes:**

- **No new core module and no new layer.** Hiding, showing and searching live in
  `tools/read_xml.py`. `.importlinter` stays as it is.
- **`twb_writer.numbered_text`** (new): the writer also reports the first and last line of each
  element. lxml's `sourceline` is not used: it is wrong after an edit, and also on a freshly parsed
  text past line 65,535 (probed: off by one).
- **`datasource_info`** stays the one place that says which connection values may be shown: the
  allow list becomes a named constant there (`_CONNECTION_ATTRS`).
- **One cutting routine** serves shown parts and search hits: both are a list of
  (line number, text).

## Files

Created:

- `src/tableau_local_mcp/tools/read_xml.py`
- `tests/tools/test_read_xml.py`

Modified, source:

- `src/tableau_local_mcp/tools/describe_workbook.py`
- `src/tableau_local_mcp/twb_writer.py`
- `src/tableau_local_mcp/datasource_info.py`
- `src/tableau_local_mcp/server.py`

Modified, tests:

- `tests/tools/test_describe_workbook.py`, and other tests that compare a `.twbx` overview
- `tests/test_twb_writer.py`
- `tests/test_tool_failures.py`, `tests/test_server.py`, `tests/test_mcp_client.py`
- `tests/test_project_dir.py` (step 2)
- `tests/tool_snapshot.json` (steps 2 and 3), `tests/description_snapshot.json` (all steps; step 1
  because the `describe_workbook` docstring changes)
- `tests/LLM_TEST_PLAN.md`

Modified, docs:

- `README.md` (all steps), `docs/architecture/architecture.md`, `docs/scope.md`,
  `docs/workbook-structure.md`
- `.claude/skills/tableau_ui_test/SKILL.md`

## Steps

1. [`describe_workbook`: file list and hint](step_1.md)
2. [`read_xml`: show a part](step_2.md)
3. [`read_xml`: search](step_3.md)

## Open items for the owner

- Links in the XML are shown unfiltered, as the issue says ("Custom SQL text and links stay
  visible, as in the other tools"). A link holding `?token=…` is therefore visible. Only the
  command `describe` filters links today.
- Registering the server in `.mcp*.json` is outside this issue.
- #265 also changes `describe_workbook`; whichever merges second rebases.
