# Step 3: Shared XML helpers

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`):
the shared XML helper modules raise `ToolFailure` instead of `ValueError` for user
errors. Tool modules are not converted yet; adapt them only as the summary's
"Transitional state" says. Write or change the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py` — `_find_datasource` (no datasources, several
  datasources "Multiple datasources found. Please specify datasource_name…", several
  caption matches, not found) and the second lookup around line 392–400
- `src/tableau_local_mcp/worksheet_xml.py` — invalid mark type
- `src/tableau_local_mcp/dashboard_xml.py` — `_check_zone`, `_check_dashboard_size`,
  `_set_fixed_size`, `_check_color`, `_check_font`, the raise near line 357
- `src/tableau_local_mcp/action_xml.py` — the four `raise ValueError`
- `tests/test_dashboard_xml.py`, `tests/test_worksheet_xml.py`, `tests/test_xml_helpers.py`,
  `tests/test_name_lookups.py`, and tool tests that break (see HOW)

## WHAT

Every `raise ValueError(<user message>)` in these four modules → `raise
ToolFailure(<same message>)`; docstrings `Raises: ValueError:` → `ToolFailure:`. Leave a
`ValueError` that signals a bug, if any, as it is (say so in its docstring).

This step comes before step 4 on purpose: `tools/workbook.py` (converted in step 4) calls
`_find_datasource`, so it must already raise `ToolFailure` when step 4 removes the
handlers there.

## HOW

- `from mcp_coder_utils.tool_wrapper import ToolFailure`.
- Find the callers with `find_references` per changed helper. A narrow handler in a tool
  module (`except ValueError as e: return f"Error: {e}"`) no longer catches the helper:
  widen it to `except (ValueError, ToolFailure) as e:` only where an existing test
  breaks. Known callers: `workbook` (`_find_datasource`, handlers ~323 and ~501), the
  eight dashboard tools (`_check_zone`, `_check_dashboard_size`), `encodings`,
  `formatting`, `themes`, `tooltips`, `worksheets_*`, `annotations`. These handlers go in
  the module steps.
- Tests that compare whole replies (`tests/tools/test_dashboard_bounds.py`) must still
  pass; widening the handler keeps the `Error: <message>` text.

## ALGORITHM

None: a type change per raise site.

## DATA

Messages unchanged.

## TESTS

- `tests/test_dashboard_xml.py`, `tests/test_worksheet_xml.py`: `pytest.raises(ValueError)`
  for these helpers → `pytest.raises(ToolFailure)`.
- `tests/test_xml_helpers.py`, `tests/test_name_lookups.py`: the same where they expect
  the error type.
- An explicit test that `_find_datasource` on a workbook with two datasources and no name
  raises `ToolFailure` matching `Multiple datasources`.
- The full test run stays green.

Slow or integration tests: none.
