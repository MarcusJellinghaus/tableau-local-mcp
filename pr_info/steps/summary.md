# #78 Check every modifying tool against Tableau's schema and fix invalid output

## Goal

Every tool that changes a workbook writes XML that Tableau's schema (XSD 26.1 to 26.3 in
`src/tableau_local_mcp/schemas/`) accepts and does what its reply says. One parametrised test
holds a case for every modifying tool and fails when a tool has no case.

The issue (#78) holds the full list of bugs, target forms and decisions. Each step quotes what it
needs; the issue is the reference when a detail is unclear.

## Architectural / design changes

### New core module `worksheet_xml.py`

One new flat core module beside `dashboard_xml.py`, in the same import-linter layer
(`workbook_io | dashboard_xml | action_xml | worksheet_xml`). It imports only `xml_helpers`.
It holds the worksheet code that several tool modules need (tool modules can't import each other):

| Helper | Used by |
|---|---|
| `_new_uuid()` | create, duplicate, combo |
| `_add_dependencies(view, ds, infos)`: adds missing `<datasources>` entry, `<datasource-dependencies>`, `<column>` and `<column-instance>` | create, combo, modify, reorder, filters, sorts, encodings |
| `_worksheet_window(root, name, hidden=True)`: finds the sheet's `<window>` or creates the full one | create, duplicate, combo, size, legend, title |
| `_MARK_TYPES`, `_mark_class(name)`: the one mark-type map, ignoring case | create, modify, set_mark_type, combo |
| `_TABLE_ORDER`, `_PANE_ORDER`: child order of `<table>` and `<pane>` for `_insert_in_order` | annotations, totals, tooltip, encodings, reference line |
| `_first_pane(table)`: first `<pane>`, created inside the existing `<panes>` | set_mark_type, tooltip, encodings |
| `_color_field(table)`, `_palette_encoding(table, field)`: the colour field and its palette encoding in `<table><style>` | set_color_palette, apply_theme |

Each helper is added in the first step that uses it (no unused code). Step 1 only moves the
dependency, window and uuid code out of `tableau_create_worksheet`, without behaviour change.

### Shared text helpers stay in `dashboard_xml.py`

Tool modules already import `dashboard_xml`, and `worksheet_xml` needs none of these helpers,
so nothing moves down a layer:

- `_check_color(value, alpha=False)`: the one hex colour check; `alpha=True` also accepts
  `#AARRGGBB` (only where a tool documents it: `tableau_apply_theme`,
  `tableau_add_reference_line`).
- `_check_font(font_size, font_color)`: the one font check.
- `_add_formatted_text(parent, text, font_size, font_color, font_name=None)`: gets a font name.
- `_set_dashboard_title` becomes `_set_layout_title(parent, text, ...)`: the one title helper,
  writing `<layout-options><title>` as the first child of a dashboard or a worksheet;
  `_remove_layout_title(parent)` clears it.

### Reuse instead of new insert functions

`_insert_in_order(parent, tag, order)` (xml_helpers) inserts every new child; the local
`_TABLE_ELEMENT_ORDER` / `_insert_in_table_order` in `annotations.py` and the hand-written
placement in tooltips, encodings and combo chart go away. `_table_style_rule` is the one way
into `<table><style>`; `_build_shelf` builds every shelf; `_resolve_field_full` resolves every
field reference.

### Readers change with their writers

Each reader that must follow a new form changes in the same step as the tool that writes it, so
writer and reader never disagree (e.g. `tableau_list_fields` with `tableau_format_field`).

### Rules kept

- Failures return `Error …` text; `tests/tool_snapshot.json` stays unchanged (no pydantic
  field type changes). Descriptions and docstrings change where behaviour changes.
- Invalid elements already in older workbooks are not migrated.

## Test design

`tests/schema_cases/`:

- `schema_case.py`: `BASE_TWB` (one static 26.3 workbook, schema-valid: datasource `Sales`
  with Amount, Region, Order Date and the calculated measure Profit Ratio; a Parameters
  datasource; worksheets "Sheet 1" and "Sheet 2" with windows; dashboard "Dash" showing
  "Sheet 1") and the `Case` dataclass.
- `cases_<topic>.py`: lists of `Case`, one file per topic, each below 600 lines. All imports
  of these files are package-qualified (`from schema_cases import cases_look`,
  `from schema_cases.schema_case import BASE_TWB, Case`), so mypy and pytest both resolve
  them (step 2).
- `test_schema_cases.py`: the one parametrised test over all case lists, the base-workbook
  validity test and (last step) the completeness test.

```python
@dataclass(frozen=True)
class Case:
    id: str                                   # pytest id, "<tool>-<option>"
    tool: Callable[[Any], Coroutine[Any, Any, str]]
    model: type[BaseModel]
    args: dict[str, Any]                      # without filepath
    xpath: str | None = None                  # must match after the call (the value check)
    setup: tuple[Call, ...] = ()              # (tool, model, args) run first, must not fail
    prepare: Callable[[str], str] | None = None  # edits BASE_TWB text for a variant
```

Each case asserts: the reply doesn't start with `Error`, the cached XML changed, the schema
reports no errors, and `xpath` matches. Error replies (e.g. size `fixed`) and things the schema
can't see (duplicate annotation ids, duplicate palette names, a list parameter holding a
`<range>`) are tested in the tool's own test file under `tests/tools/`.

The source scan of `test_modifying_tools_do_not_use_the_cached_tree` becomes the fixture
`modifying_tools` in `tests/conftest.py` (name → coroutine); the completeness test compares
its names with the cases' tool names by equality.

## Files

### Created

- `src/tableau_local_mcp/worksheet_xml.py`
- `tests/test_worksheet_xml.py`, `tests/test_dashboard_xml.py`
- `tests/schema_cases/schema_case.py`
- `tests/schema_cases/test_schema_cases.py`
- `tests/schema_cases/cases_worksheets.py`, `cases_look.py`, `cases_marks.py`,
  `cases_annotations.py`, `cases_datasource.py`, `cases_filters.py`, `cases_dashboards.py`
- `tests/tools/test_worksheets_manage.py`, `test_encodings.py`, `test_tooltips.py`,
  `test_groups_bins.py`, `test_sets.py`, `test_parameters.py`, `test_worksheets_create.py`,
  `test_worksheets_combo.py`

### Modified

- `src/tableau_local_mcp/dashboard_xml.py`, `xml_helpers.py` (`med` prefix)
- `src/tableau_local_mcp/tools/`: `worksheets_create.py`, `worksheets_combo.py`,
  `worksheets_modify.py`, `worksheets_manage.py`, `encodings.py`, `formatting.py`, `themes.py`,
  `annotations.py`, `tooltips.py`, `groups_bins.py`, `sets.py`, `parameters.py`, `workbook.py`,
  `filters_worksheet.py`, `sorts.py`, `dashboards.py`, `analysis_visuals.py`,
  `field_dependencies.py`
- `.importlinter`, `docs/architecture/architecture.md`
- `tests/conftest.py`, `tests/test_failed_calls.py`, `tests/test_round_trips.py`,
  `tests/tools/test_formatting.py` and other existing tests that assert an old form

### 600-line limit

CI fails for a file above 600 lines. Files at risk (lines on main): `analysis_visuals.py` (547),
`worksheets_create.py` (542), `worksheets_modify.py` (535), `filters_worksheet.py` (534),
`parameters.py` (518), `formatting.py` (500), `encodings.py` (467), all under
`src/tableau_local_mcp/tools/`.

Rule: a step that would push one of them past 600 lines moves the new or touched code into a
sibling module under `tools/`, and says so in that step's commit and in a line in the step file.
Tool modules can't import each other (`tools-independent` contract), so what moves is whole
tools (with their input models and private helpers), into a new module registered in the
`server.py` tool import list; a helper that both modules need goes into a core module instead.
The move uses `move_symbol`; the moved tool's tests move to the matching test file. Steps 5, 6, 7, 9, 10, 12, 16, 17, 20 and 22-25 carry a note on this rule.

## Steps

| Step | Content |
|---|---|
| 1 | `worksheet_xml.py`: dependency, window and uuid code out of `tableau_create_worksheet` |
| 2 | Test harness, first cases |
| 3 | Worksheet title and hidden title |
| 4 | Worksheet size |
| 5 | Legend |
| 6 | Worksheet format |
| 7 | Colour checks of `tableau_set_axis` and `tableau_apply_theme` |
| 8 | Mark types |
| 9 | Add and remove encoding (+ dependency reader for text / lod) |
| 10 | Colour palette (+ visuals reader for palettes) |
| 11 | Theme mark palette |
| 12 | Combo chart (+ visuals reader for dual axis) |
| 13 | Tooltip |
| 14 | Reference line checks |
| 15 | Annotations |
| 16 | Totals (+ visuals reader for totals) |
| 17 | Number format (+ `tableau_list_fields`) |
| 18 | Groups and bins (+ dependency reader for the bin's column) |
| 19 | Sets (+ `tableau_list_sets`) |
| 20 | Parameters |
| 21 | Connection |
| 22 | `tableau_create_worksheet` fixes |
| 23 | Duplicate and remove worksheet |
| 24 | Missing dependencies in shelves, filters and sorts |
| 25 | Quoted members of worksheet filters |
| 26 | Cases for the remaining tools, completeness check |
