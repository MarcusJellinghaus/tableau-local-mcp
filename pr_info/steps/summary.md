# Summary: #193 — Tableau refuses or can't show our output (relative date filter, range size, sheet ids, density mark)

## Problem

Four forms the server writes are refused or broken in Tableau Public 2026.3.3 when the workbook
is in format 18.1, and the workbook check finds none of them:

1. `tableau_add_relative_date_filter` writes `period-type-v2`; an 18.1 manifest without
   `ISO8601PeriodTypes` makes Tableau refuse the file.
2. `tableau_set_dashboard_size` (mode `range`) writes half a minimum or maximum (e.g. only
   `minwidth`); showing the dashboard gives internal error 6A063CF5.
3. New sheets, dashboards and windows get a `<simple-id>` even when the manifest lacks
   `SheetIdentifierTracking` (sheets, dashboards) or `WindowsPersistSimpleIdentifiers` (windows).
4. Mark type Density writes `<mark class='Heatmap'/>`; without the manifest entry `Heatmap` the
   file is refused.

## Design: one rule, "follow the manifest"

The form a tool writes depends on the workbook's `<document-format-change-manifest>`, never on the
`version` attribute. `<ManifestByVersion />` declares everything.

| Form | Declared by | Not declared → the tool | Entry ever added? |
|---|---|---|---|
| `period-type-v2` on a relative date filter | `ISO8601PeriodTypes` | writes `period-type` | never |
| `<simple-id>` on worksheet / dashboard | `SheetIdentifierTracking` | writes no id | never |
| `<simple-id>` on window | `WindowsPersistSimpleIdentifiers` | writes no id | never |
| `<mark class='Heatmap'/>` | `Heatmap` | adds the entry `Heatmap` | yes (no older form) |

Range size isn't a manifest question: a minimum and a maximum are each given completely (width
and height) or not at all. Anything else is refused before the workbook changes.

### Architectural changes

- **`xml_order.py`, the manifest helpers.**
  - `_manifest_has` also accepts an entry with a `_.fcp.<Feature>.true...` prefix and ignores one
    with `false`. That is how the checker sees the manifest after `clean_fcp`, so tools and check
    agree on what counts as declared. No import from `checks` is needed.
  - New: `_new_uuid` (moved from `worksheet_xml.py`), `_add_simple_id(root, parent, entry)`,
    `_declare_marks(root, *mark_classes)` and the two id entry names `_SHEET_IDS` and
    `_WINDOW_IDS`.
- **Tools.**
  - Every place that writes a new id calls `_add_simple_id`.
  - The four mark tools call `_declare_marks`.
  - The relative date filter picks its attribute with `_manifest_has`.
  - `tableau_duplicate_worksheet` gives an id the copy already has a new uuid, and never adds one.
- **Checker (`checks/structure.py`).**
  - A small lookup `_declared(root, entry)` serves the existing sort rule and four new rules, one
    finding kind each:
    - `date-filter`: one finding per owner, i.e. per worksheet.
    - `simple-id`: one finding per missing entry, per workbook; no hint.
    - `heatmap`: one finding per workbook.
    - `dashboard-size`: one finding per incomplete bound of a dashboard's own range `<size>`.
  - `schema_findings` validates a private copy. Where the manifest doesn't declare the new form,
    the copy has `period-type` renamed to `period-type-v2` and numbered placeholder ids on
    worksheets and dashboards without one. No schema message is filtered by text. All other rules
    see the real (cleaned) tree.
- **Reader.** `describe/sheets.py::_read_filter` reads `period-type-v2`, else `period-type`.
- **Not changed.**
  - Workbooks saved earlier are not repaired.
  - `csv_workbook.py`, whose template declares both id entries.
  - Tool descriptions: the range rule is in the error message only, so `tool_snapshot.json` and
    `TOOL_LIST_LIMIT` stay as they are.

## Files

Modified, source:
- `src/tableau_local_mcp/xml_order.py`: manifest helpers, `_new_uuid`, `_add_simple_id`,
  `_declare_marks`
- `src/tableau_local_mcp/worksheet_xml.py`: `_new_uuid` moved out; `_worksheet_window` uses
  `_add_simple_id`
- `src/tableau_local_mcp/tools/worksheets_create.py`: create and duplicate
- `src/tableau_local_mcp/tools/worksheets_combo.py`
- `src/tableau_local_mcp/tools/worksheets_modify.py`
- `src/tableau_local_mcp/tools/dashboards.py`
- `src/tableau_local_mcp/tools/dashboard_layout.py`: `tableau_set_dashboard_size`
- `src/tableau_local_mcp/tools/filters_worksheet.py`
- `src/tableau_local_mcp/describe/sheets.py`
- `src/tableau_local_mcp/checks/structure.py`, `checks/run.py`, `checks/report.py`

Modified, docs:
- `src/tableau_local_mcp/schemas/README.md` (section "Format 18.1")
- `docs/architecture/architecture.md` (the `xml_order.py` bullet and the manifest rule)
- `tests/LLM_TEST_PLAN.md` (DASH-04 check; new density case WS-12)

Modified, tests:
- `tests/check_samples.py`: `write_undeclared_sample`, the 18.1 sample without id entries and ids
- `tests/test_xml_order.py`, `tests/test_worksheet_xml.py`
- `tests/checks/test_check_hints.py`, `tests/checks/test_checks.py` (range size rule)
- `tests/describe/test_describe_sheets.py`
- `tests/tools/test_filters_worksheet.py`, `tests/tools/test_sample_field_lookups.py`
- `tests/tools/test_dashboard_layout.py`, `tests/tools/test_dashboard_bounds.py`
- `tests/schema_cases/cases_dashboards.py`, `tests/schema_cases/reply_cases_dashboards.py`,
  `tests/reply_snapshot.json`
- any other test that expects an id in a workbook whose manifest doesn't declare it

Created:
- `tests/checks/test_check_manifest.py`: the new check rules
- `tests/tools/test_manifest_forms.py`: the tools on the unmodified 18.1 sample (declared and
  undeclared)
- `tests/tools/test_dashboard_range_size.py`: refusal of incomplete range bounds

## Steps

1. `_manifest_has` accepts `true`-prefixed entries.
2. Relative date filter: check rule, schema copy, tool, reader, hint, docs.
3. Sheet ids: check rule, placeholders in the schema copy, `_add_simple_id` in every writer, docs.
4. Density (`Heatmap`): check rule, `_declare_marks` in the four mark tools, hint, docs.
5. Range size: tool refusal, check rule, hint, updated tests and cases, docs.

## Shared test material

- The unmodified 18.1 sample: `damage(*replacements)` from `tests/conftest.py` writes
  `copy.twbx`. Its manifest declares `SheetIdentifierTracking` and
  `WindowsPersistSimpleIdentifiers` but not `ISO8601PeriodTypes` or `Heatmap`.
- The `sample` fixture in `tests/tools/conftest.py` changes the version to 26.3 and keeps the
  18.1 manifest.
- `SCHEMA_TWB` (`sheet_workbook`, schema cases) has `<ManifestByVersion />`, so those workbooks
  keep the new forms.
- `test_modifying_tool_writes_valid_xml` validates against the raw schema. Undeclared 18.1 files
  are judged with `check_file` / `check_root` instead.
