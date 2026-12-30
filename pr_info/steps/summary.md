# Summary: several measures in one chart (#237)

## Goal

`tableau_create_worksheet` with `measure_filter` and `mark_type` Bar, Line or Area builds one chart of the chosen measures: Measure Values on a shelf, Measure Names on Color, one pane. The order of the measures comes from the existing `<manual-sort>`; in a vertical stacked bar the first measure is on top. `tableau_set_color_palette` gives each measure of such a sheet its own colour. Every other mark type, or none, still builds the text table as today.

Target notation (seen in Tableau, #241 checks 1 and 2):

```xml
<rows>[ds].[Multiple Values]</rows>            <!-- or Columns, see the shelf rule -->
<cols>[ds].[none:Region:nk]</cols>
<color column="[ds].[:Measure Names]"/>        <!-- in the one pane's <encodings> -->
<filter class="categorical" column="[ds].[:Measure Names]"> … members … </filter>
<manual-sort column="[ds].[:Measure Names]" direction="ASC"> … same order … </manual-sort>
```

Colour per measure, in the data source's mark style rule:

```xml
<encoding attr="color" field="[:Measure Names]" type="palette">
  <map to="#5f9ed1"><bucket>"[ds].[sum:Sales:qk]"</bucket></map>
</encoding>
```

## Architectural / design changes

- **`filter_xml.py` reads a sheet's Measure Names filter.** Two small helpers move out of `_set_measures` in `tools/worksheets_modify.py`:
  - `_measure_names_filter(view)` finds the filter;
  - `_shown_measures(view, filt, key)` gives the measures the sheet shows, in order, or None for "all", "all except" or a filter that isn't a plain list.

  `tableau_modify_worksheet` and `tableau_set_color_palette` both use them, since tool modules can't import each other. This also frees lines in `worksheets_modify.py`, which is at the 600-line limit.
- **One code path for the table and the chart in `tableau_create_worksheet`.** The existing `measure_filter` block stays: it writes the Measure Names and Measure Values dependencies, the filter and the `<manual-sort>`. One flag, `chart = mark_class in ("Bar", "Line", "Area")`, changes four things:
  1. the mark isn't forced to Text;
  2. Measure Values goes on the shelf `_values_shelf` picks, and Measure Names isn't added to Columns;
  3. Color becomes Measure Names, and a given `color` is replaced, with a note; Text isn't forced, and `label` stays as given;
  4. another measure on Rows or Columns is refused.
- **Colour per measure in `palette_xml.py`.** `_measure_colors(root, field, pairs)` finds or creates the Measure Names colour entry in the data source. It replaces only the `<map>` elements of the listed measures and keeps everything else in the entry: other measures' maps, `palette=`, `reverse=`, `<color-palette>`. It doesn't call `_new_encoding`, which would drop the maps, and it copies no column-instances: the Superstore sample shows only the maps, and the maintainer's check in Tableau decides whether more is needed. `_sheets_showing(root, field, refs)` names the sheets coloured by that Measure Names field that show one of the measures; a sheet without a filter that lists the measures counts, because it can show any measure.
- **`tools/encodings.py` keeps only the checks and the reply.** The new path applies to a sheet coloured by Measure Names whose filter lists the measures. There, `custom_colors` always means one colour per measure, also with one entry:
  - the list must match the number of measures; a refusal names them in order;
  - `reverse` turns the list round;
  - the first colour no longer becomes the mark colour;
  - `palette_name` together with `custom_colors` is refused;
  - nothing goes to `<preferences>`;
  - the reply names each measure with its colour.

  Every other case works as today.
- **`field_removal._remove_with_copies` removes the `<map>` of a removed field** from Measure Names colour entries, and only from those, so that values in the maps of dimension colours (`"East"`) are never read as fields.

## Files

Created:

- `tests/tools/test_measure_chart.py`: the chart of `tableau_create_worksheet`
- `tests/tools/test_measure_colors.py`: the colours per measure of `tableau_set_color_palette`

Modified, source:

- `src/tableau_local_mcp/filter_xml.py`
- `src/tableau_local_mcp/tools/worksheets_modify.py` (texts only, net fewer lines)
- `src/tableau_local_mcp/tools/worksheets_create.py`
- `src/tableau_local_mcp/palette_xml.py`
- `src/tableau_local_mcp/tools/encodings.py`
- `src/tableau_local_mcp/field_removal.py`

Modified, tests:

- `tests/test_filter_xml.py`
- `tests/test_palette_xml.py`
- `tests/test_field_removal_cleanup.py`
- `tests/tools/test_worksheets_create.py`
- `tests/schema_cases/reply_cases_worksheets.py`, `tests/schema_cases/cases_worksheets.py`
- `tests/schema_cases/cases_marks.py`, and the module that holds the reply cases of `tableau_set_color_palette`
- `tests/reply_snapshot.json`, `tests/description_snapshot.json`, `tests/tool_snapshot.json` (only if it changes)
- `tests/llm_test_setups.py`, `tests/LLM_TEST_PLAN.md`

Modified, documents:

- `README.md`
- `docs/architecture/architecture.md`

## Steps

1. `filter_xml` helpers for the Measure Names filter; `_set_measures` uses them.
2. The chart in `tableau_create_worksheet`; texts of `tableau_modify_worksheet`.
3. One colour per measure in `tableau_set_color_palette`.
4. Removing a calculated field removes its `<map>`.
5. Architecture document and LLM test case WS-14.

## Not in this plan

The maintainer's look in Tableau before the merge (two given colours, horizontal bars, areas and lines, negative values) isn't a step.
