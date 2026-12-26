# Summary: report failures as MCP errors (`isError`) — issue #88

## Goal

A failed tool call reaches the client with `isError: true`. Tools raise
`ToolFailure("<message>")` for every expected failure. One wrapper from mcp-coder-utils,
applied once at registration, turns it into FastMCP's `ToolError`. The library sets
`isError` and adds `Error executing tool <name>: ` in front, so messages have no `Error:`
prefix of their own. The wrapper also logs one line per tool call.

## Architectural and design changes

| Before | After |
|---|---|
| Tools return failures as text starting with `Error`; `isError` is false | Tools raise `ToolFailure`; the client gets `isError: true` |
| 80 `except Exception` blocks turn any exception into text | Removed. Unexpected exceptions propagate; the wrapper logs them and the library reports them as errors |
| Helpers raise `ValueError` / `FileNotFoundError`; library errors (`XMLSyntaxError`, zip errors, `HyperException`, `OSError`) reach the reply as `Type: text` | Helpers raise `ToolFailure`. Expected library errors become `ToolFailure` at one place per kind (reading, saving, Hyper), with the file named as the caller gave it |
| No log line per tool call | `wrap_tool` logs name, duration, outcome and exception type name — never parameters, never the message |

### The wrapper (`app.py`)

- `TableauFastMCP.add_tool` wraps `fn` with
  `wrap_tool(fn, error_class=ToolError, name=<registered name>)`, then calls the parent.
  `@mcp.tool` calls `add_tool` internally and returns the plain function, so both ways
  of registering are covered (79 `@mcp.tool` tools, plus `tableau_query_hyper` through
  `mcp.add_tool`), and the module functions stay unwrapped: direct calls in tests raise
  `ToolFailure`.
- `app.py` is the only module in `src/` that imports `ToolError`
  (`mcp.server.fastmcp.exceptions`). All others import only `ToolFailure` from
  `mcp_coder_utils.tool_wrapper`.
- Not used: `expected` (no `ValueError`: it would hide bugs), `limit_text` and
  `max_error_chars` (#89 owns them), `log_traceback` (a traceback holds the message).

### One conversion point per kind of library error

- **Reading a workbook** (`workbook_io`): one tuple `_UNREADABLE = (OSError,
  etree.XMLSyntaxError, zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError)`
  and one function `_unreadable(given, exc) -> ToolFailure`. `_parse_workbook` uses them
  once. `hyper_engine` (`_extract_names`, `_unpack`) reuses them for `.twbx` files.
  A `.twbx` without a `.twb` entry raises `zipfile.BadZipFile`, so it goes the same way.
- **Saving** (`_save_workbook_to_disk`): one `except OSError` around the whole write
  sequence (read source, temp file, write, mode copy, backup, replace). The backup clean-up
  on a failed replace stays.
- **Hyper** (`hyper_engine`): one function `_hyper_failure(exc, given, extract, *paths)
  -> ToolFailure`. It names the given file and the extract, and replaces the temp paths in
  Hyper's text with the given file. Each Hyper tool has one `except HyperException`.

### Classification of replies (from the issue's table)

`isError: true` (raise): not found, refused, save failed, out of range, invalid or used
caption, several connections, "Multiple datasources…", every "No changes specified" /
"No … changes specified" / "No theme properties were provided.", remove tools that find
nothing to remove ("No matching filters/sorts/datasource filters/annotations found",
"No reference lines found to remove.", "No '<x>' encoding found…"), "No parameters found"
from remove/modify parameter, Hyper describe and extract-selection failures, save with no
workbook in memory.

`isError: false` (return text): save without changes, "already in the requested state"
replies (legend already shown or hidden, field already on the shelf, standard size
already set, "No grand totals to remove", aliases already absent), success with notes,
empty lists ("No parameters found in this workbook" from the list tool, "No worksheets
found.", "No actions found…", …), Hyper list without tables, query with 0 rows, field
dependencies without references.

Decision taken while planning: "No theme properties were provided.", "No axis changes
specified." and "No format changes specified." count as "No changes specified" → errors.

### Guard tests that drive the work

`tests/test_tool_failures.py` (step 2):

- a source scan over the whole package: no string literal starts with `Error`, and no
  `except Exception` block contains a `return`;
- a table of one failing call per tool module through a real client session
  (`isError: true` and the message), plus a check that every converted module has a row;
- a temporary set `_NOT_CONVERTED` of tool modules the scan and the table skip. Each
  module step deletes its own entries; step 13 deletes the empty set.

`tests/test_failed_calls.py` accepts a raised `ToolFailure` or an `Error` reply from
step 2 on; step 14 drops the `Error` alternative. The same transitional outcome applies
from step 2 on to the other test sets that run failing calls of tools from several
modules in one test: `tests/test_project_dir.py::test_all_tools_with_a_filepath_refuse_outside_paths`,
`tests/test_xml_helpers.py::test_name_only_a_copy_uses_is_an_error_and_changes_nothing`
and the dashboards, dashboard_tree and annotations rows of `tests/test_name_lookups.py`.
Their message checks run on the `ToolFailure` message or on the reply. Step 14 drops the
`Error` alternative there too.

### Transitional state (steps 3–13)

A shared helper converted before its calling tool module makes that tool reply
`Error …: ToolFailure: <message>` as text until the module's own step. Where an existing
test breaks because a narrow `except ValueError` no longer catches a converted helper,
widen it to `except (ValueError, ToolFailure)`; the module's own step deletes the handler.

## Files

### Created

- `tests/test_tool_wrapper.py` — wrapper: `isError` through a client, log lines, tool list
  unchanged
- `tests/test_tool_failures.py` — source scan, client-session failure table, module coverage
- `tests/test_damaged_files.py` — damaged `.twb`/`.twbx` (entity expansion included) and
  damaged extract messages
- `tests/tools/test_<module>_failures.py` — only where a module's test file would pass 600
  lines (`test_dashboard_layout.py`, `test_actions.py`, `test_field_organization.py`,
  `test_dashboard_bounds.py`, `test_filters_worksheet.py` are close)

### Modified — source

- `src/tableau_local_mcp/app.py` — wrapper in `add_tool`
- `src/tableau_local_mcp/workbook_io.py`, `twb_writer.py` — reading, path, save
- `src/tableau_local_mcp/xml_helpers.py`, `worksheet_xml.py`, `dashboard_xml.py`,
  `action_xml.py` — `ToolFailure`; `xml_helpers._check_formula` (control characters)
- `src/tableau_local_mcp/hyper_engine.py` — `ToolFailure`, `_hyper_failure`,
  `_resolve_hyper_path` returns the chosen extract too
- all 28 modules in `src/tableau_local_mcp/tools/` — raise instead of returning `Error…`
  text, `except Exception` removed, docstrings

### Modified — tests and docs

- `tests/test_mcp_client.py`, `tests/test_failed_calls.py`, `tests/conftest.py`,
  `tests/tools/conftest.py`, `tests/test_dashboard_xml.py`, `tests/test_twb_writer.py`,
  `tests/test_hyper_engine.py`, `tests/test_worksheet_xml.py`, `tests/test_save_workbook.py`,
  `tests/test_project_dir.py`, the tool tests in `tests/tools/`
- `tests/llm_test_run.py`, `tests/test_llm_test_run.py`, `tests/LLM_TEST_PLAN.md`
- `docs/architecture/architecture.md`, `README.md`

## Steps

1. Wrapper at registration
2. Guard tests
3. Shared XML helpers (`xml_helpers`, `worksheet_xml`, `dashboard_xml`, `action_xml`)
4. Reading and saving workbooks (`workbook_io`, `twb_writer`, `tools/workbook.py`); after
   step 3, because `tools/workbook.py` relies on `_find_datasource` raising `ToolFailure`
5. Hyper (`hyper_engine`, `tools/hyper.py`)
6. Dashboards (`dashboards`, `dashboard_layout`, `dashboard_tree`)
7. Actions (`actions`)
8. Worksheets (`worksheets_create`, `worksheets_manage`, `worksheets_modify`,
   `worksheets_combo`)
9. Calculations and field properties (`calc_fields`, `field_organization`,
   `field_properties`, `field_dependencies`)
10. Groups, sets, parameters, custom SQL (`groups_bins`, `sets`, `parameters`, `custom_sql`)
11. Filters and sorts (`filters`, `filters_datasource`, `filters_worksheet`, `sorts`)
12. Look and feel (`encodings`, `formatting`, `themes`, `tooltips`)
13. Annotations and analysis visuals; delete the empty `_NOT_CONVERTED`
14. Remove the last `Error` reply checks from the tests (`test_failed_calls.py` and others)
15. LLM test run judges failures by `isError` (`_ERROR_TEXT`, `LLM_TEST_PLAN.md`)
16. Architecture and README

## Routine for every tool module (steps 4–13)

1. Each `return "Error…"` / `return f"Error…"` → `raise ToolFailure("<message>")`, without
   the `Error:` / `Error <doing x>:` prefix. Keep "Available: …" lists and hints.
2. Replies worded differently that are failures (see the classification) → raise too.
3. Delete every `except Exception` block and every `except ValueError` that only turns a
   helper's error into text. Raise before `_store_workbook`.
4. Docstrings: drop "or an error message" from `Returns:`; a function that raises
   `ToolFailure` itself gets `Raises:` with one line
   (`ToolFailure: If <short reason>; the message says why.`); remove `# noqa: DOC501`
   comments that justified caught errors.
5. Tests: failure checks → `with pytest.raises(ToolFailure, match=...)`; delete
   `assert not reply.startswith("Error")` checks for this module's tools; add an explicit
   test for each failure reply worded differently.
6. In `tests/test_tool_failures.py`: delete the module from `_NOT_CONVERTED` and add one
   row to `CLIENT_CASES`.
