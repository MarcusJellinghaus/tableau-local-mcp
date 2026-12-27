# Step 1: `describe/` package and layer; filter and tooltip readers moved

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 1 only. Issue #126 gives the
background ("Code structure"). This step moves code and adds a layer; no tool reply changes.
Write the tests first, then the code. One commit.

## WHERE

- Create `src/tableau_local_mcp/describe/__init__.py` (docstring only, no imports, so that a
  tool importing `describe.sheets` never loads the command).
- Create `src/tableau_local_mcp/describe/sheets.py`.
- Change `src/tableau_local_mcp/tools/filters.py`, `src/tableau_local_mcp/tools/tooltips.py`.
- Change `.importlinter`, `docs/architecture/architecture.md`.

## WHAT

Move unchanged (names, docstrings and behaviour kept) into `describe/sheets.py`:

- from `tools/filters.py`: `_FilterValues`, `_members(groupfilter)`, `_read_filter(filt) ->
  _FilterValues`, `_sheet_filters(ws) -> list[etree._Element]`;
- from `tools/tooltips.py`: `_extract_tooltip_text(elem) -> str`, `_Tooltip`,
  `_formatted_tooltip(formatted) -> _Tooltip`, `_read_tooltip(ws) -> _Tooltip`.

The formatting stays in the tools: `_count`, `_filter_line`, `_filter_details`,
`_sheet_details` in `tools/filters.py`; `_tooltip_details` in `tools/tooltips.py`.

## HOW

- The tools import the moved names from `tableau_local_mcp.describe.sheets`.
- `.importlinter`, layers contract: insert a line `describe` between `tools` and
  `hyper_engine | worksheet_view | extract_values`.
- `.importlinter`, new contract:

  ```ini
  [importlinter:contract:describe-light]
  name = describe loads neither the MCP app nor the Hyper API
  type = forbidden
  source_modules =
      tableau_local_mcp.describe
  forbidden_modules =
      tableau_local_mcp.app
      tableau_local_mcp.extract_values
      tableau_local_mcp.hyper_engine
  ```

- `architecture.md`: one paragraph for `describe/` in the core module list (what it holds,
  that its modules import each other, that it imports neither `app`, `extract_values` nor
  `hyper_engine`), and `tools` → `describe` → core modules in the "Imports run one way" text.

## ALGORITHM

None: a move.

## DATA

Unchanged: `_FilterValues(kind, included, excluded, other)`, `_Tooltip(kind, text, viz)`.

## TESTS

- `tests/describe/test_describe_sheets.py` (new): `_read_filter` on a member, union, except,
  range and relative-date filter; `_read_tooltip` for custom, empty custom, default and
  no-view sheets, Viz in Tooltip sheet names; imported from `tableau_local_mcp.describe.sheets`.
- Existing filter and tooltip tests pass unchanged; they prove the replies didn't change.
- Slow or integration tests: none.
