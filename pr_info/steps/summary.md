# Summary — #45: Tools report success but do something else

## Goal

Seven tools finish without an error although the result is wrong, invalid (against Tableau's XSD in
`src/tableau_local_mcp/schemas/`) or incomplete. After this change each one does what its reply says,
or returns `Error: …` and leaves the cached workbook unchanged.

## Design principles (apply to every step)

- **Check first, write second.** `_parse_workbook` returns the cached tree itself, so an early return
  after a change undoes nothing. Each tool first resolves and validates all input and collects what it
  will write; only then does it touch the tree. That also removes the "empty rule left behind" and
  "theme purged anyway" bugs without extra code.
- **Resolve fields with `_resolve_field_full`** (as `tableau_create_worksheet` does), never with a fixed
  `sum:`/`none:` prefix: calculated measures become `usr:…`, dimensions `none:…:nk`.
- **Element checks use `is not None`**, never truth tests: an lxml element without children is false.
- **Tool modules don't import each other** (architecture rule), so code shared by two tool modules goes
  into `xml_helpers.py`.
- KISS: no generic ordering framework, no new modules; a handful of small helpers.

## Architectural / design changes

- `xml_helpers.py` gains three small shared helpers:
  - `_build_shelf(refs)`: moved out of `tableau_create_worksheet` (nested today) so
    `tableau_reorder_shelves` joins fields the same way: `a` or `(a / b)`.
  - `_table_style_rule(table, element)`: find or create `<table><style>` (right after `<view>`) and the
    `<style-rule element=…>` in it. Used by `tableau_set_axis` and `tableau_add_reference_line`, which
    stop writing to `<worksheet><style>` (invalid in the schema).
  - `_action_info(action)`: maps the command name (`tsc:tsl-filter`, `tsc:brush`, `tsc:tsl-navigate`)
    to the action type (filter, highlight, url) and reads the URL from the `url` param. Used by
    `tableau_list_actions` and `tableau_analyze_visuals`.
- Axis ranges move from an invalid `<view><range>` to an `<encoding attr="space" …>` in the axis style
  rule of `<table><style>`; the range type follows from which ends are fixed.
- Reference lines move from `<view>` into the `<pane>`, after `<encodings>` and before
  `<customized-tooltip>`, `<customized-label>` and `<style>`. `custom` is written as
  `formula="constant"` plus `value`.
- `tableau_apply_theme` and `tableau_rename_dashboard` validate names before any change; dashboards are
  found by a loop, not an XPath with the name quoted into it.
- Tests: `conftest.py` gains a `sheet_workbook` factory fixture: a 26.x workbook (so `schema_errors`
  can validate it) with worksheet "Sheet 1" built by `tableau_create_worksheet` from given rows/cols.
  `tests/test_schemas.py` uses it instead of its own copy of the workbook text.

No new modules, no change to tool names, input fields or `tests/tool_snapshot.json`.

## Decision taken during planning

`tableau_set_axis` with a `field_name` applies one check to ranges and formats alike: the field must
resolve, be a measure and be on Rows or Columns (that gives `scope`), else `Error: …`. The issue
requires this for ranges; for formats it falls out of the same check-first code path.

## Files

Modified:

- `src/tableau_local_mcp/xml_helpers.py`: `_build_shelf`, `_table_style_rule`, `_action_info`
- `src/tableau_local_mcp/tools/worksheets_create.py`: use the shared `_build_shelf`
- `src/tableau_local_mcp/tools/worksheets_modify.py`: `tableau_reorder_shelves`
- `src/tableau_local_mcp/tools/formatting.py`: `tableau_set_axis`
- `src/tableau_local_mcp/tools/annotations.py`: `tableau_add_reference_line`, `tableau_remove_reference_line`
- `src/tableau_local_mcp/tools/themes.py`: `tableau_apply_theme`
- `src/tableau_local_mcp/tools/actions.py`: `tableau_list_actions`
- `src/tableau_local_mcp/tools/analysis_visuals.py`: `_analyze_actions`, `_format_visual_analysis`
- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_rename_dashboard`
- `tests/conftest.py`: `sheet_workbook` fixture and the 26.x workbook text
- `tests/test_schemas.py`: use `sheet_workbook`

Created:

- `tests/tools/test_worksheets_modify.py`
- `tests/tools/test_formatting.py`
- `tests/tools/test_annotations.py`
- `tests/tools/test_themes.py`
- `tests/tools/test_actions.py`
- `tests/tools/test_dashboards.py`

Tests for `src/tableau_local_mcp/tools/<topic>.py` live in `tests/tools/test_<topic>.py`; the shared
fixtures in `tests/conftest.py` apply there too.

## Steps

1. `tableau_reorder_shelves` + shared `_build_shelf` + `sheet_workbook` fixture
2. `tableau_set_axis` + `_table_style_rule`
3. `tableau_add_reference_line` / `tableau_remove_reference_line`
4. `tableau_apply_theme`
5. `tableau_list_actions` / `tableau_analyze_visuals` + `_action_info`
6. `tableau_rename_dashboard`

## Out of scope

Other tools that write to `<worksheet><style>`; a dashboard name that clashes with a worksheet name;
whether Tableau draws line, fill and range as intended (checked by hand in Tableau Desktop after merge).
