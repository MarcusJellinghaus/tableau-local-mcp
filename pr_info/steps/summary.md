# Summary: Type and lint clean-up 1 — core modules (#30)

## Goal

Remove the legacy checker exception headers from the four core modules and fix every
finding they hid. Behaviour, tool schemas and client-visible text stay unchanged.

- `# ruff: noqa: …` goes from all four modules.
- `# mypy: ignore-errors` goes from `xml_helpers.py` (the only core module that has it).
- No core module has a `# pylint: disable=…` header; pylint already finds nothing.

Shared rules: epic #9, section "Clean-up rules".

## Architectural / design changes

No structural change: no module, function, class or global is added, moved or renamed.
What changes:

- **Typed helper contract.** Three helpers in `xml_helpers.py` get full annotations.
  The tool modules that #33–#36 clean up call them, and these signatures are their
  contract:
  ```python
  _find_ws_datasource(root: etree._Element, ws: etree._Element, datasource_name: str | None = None) -> tuple[etree._Element, str]
  _find_column_in_ds(ds: etree._Element, field_name: str) -> etree._Element | None
  _resolve_field_full(simple_name: str, ds_elem: etree._Element, ds_name: str) -> dict[str, Any] | None
  ```
  `ws` stays non-optional.
- **Modern optional syntax.** `Optional[X]` becomes `X | None` (UP045), and the
  `typing.Optional` imports go. In `models_common.py` this is a pydantic field; the
  generated JSON schema must stay identical.
- **Google-style docstrings.** Existing "Returns …" prose moves into `Returns:` sections;
  `Raises:` sections are added for the raised exceptions (D205, D212, D209, DOC201, DOC501).
  The `_resolve_field_full` docstring lists the keys it really returns; the promised key
  `column_instance_elem` doesn't exist.
- **One local rename.** `match_pass` → `match_by` in `_resolve_field_full` (clears both S105).
- **One line-level suppression.** `_hyper_log_dir` stays a module global (decided in #23):
  ```python
  global _hyper_log_dir  # noqa: PLW0603  # created on first use, then shared by every Hyper start
  ```
  No other suppression, no `# type: ignore`, no `pyproject.toml` entries.
- **Docs.** `.claude/CLAUDE.md`, "Code quality checks": the four core modules are removed
  from the sentence on modules that carry exception header lines.

Untouched on purpose:

- Class docstrings and `Field` descriptions of `ReadWorkbookInput` and
  `DatasourceSelector` are sent to MCP clients.
- The tool modules' header lines. Typing the helpers exposes exactly two planned mypy
  errors in them (`arg-type` in `dashboard_layout.py` → #35, `unreachable` in
  `filters_worksheet.py` → #36); their own headers hide them.

## Verification approach (KISS)

One scratch probe, `.scratch/test_probe_30.py`, created in step 1 before any edit and
deleted in step 4. It is never committed.

- Test 1 dumps the full `list_tools()` output (descriptions and output schemas included).
- Test 2 runs the three typed helpers over a small grid of inputs on inline XML.
- First run writes baselines `.scratch/probe_30_tools.json` and
  `.scratch/probe_30_helpers.json`; every later run asserts equality with them.
- Step 1 also records the full test count in `.scratch/probe_30_test_count.txt`;
  step 4 compares against it.

No committed test is added or changed: the test count stays the same.

## Files

Modified (committed):

| File | Step |
|------|------|
| `src/tableau_local_mcp/models_common.py` | 1 |
| `src/tableau_local_mcp/workbook_io.py` | 2 |
| `src/tableau_local_mcp/hyper_engine.py` | 3 |
| `src/tableau_local_mcp/xml_helpers.py` | 4 |
| `.claude/CLAUDE.md` | 4 |

Scratch only (gitignored, deleted in step 4): `.scratch/test_probe_30.py`,
`.scratch/probe_30_tools.json`, `.scratch/probe_30_helpers.json`,
`.scratch/probe_30_test_count.txt`.

No files or folders are created in `src/` or `tests/`.

## Steps

One commit each, in this order:

1. `models_common.py` (plus probe and baselines, taken first)
2. `workbook_io.py`
3. `hyper_engine.py`
4. `xml_helpers.py` and `.claude/CLAUDE.md`; final verification and probe clean-up

Every step: remove the module's header lines, then mypy (with `lxml-stubs`, dev extra),
ruff and pylint (run explicitly) are green for that module. Run the formatter before
the commit. The probe and `tests/test_tool_snapshot.py` stay green.

Hyper occasionally fails to start ("Failed to start a new Hyper instance"): repeat such a
call before treating it as a regression.
