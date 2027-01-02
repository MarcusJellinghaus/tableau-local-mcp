# Filter on a bin by its start values (#275, epic #262)

## Goal

Tableau stores a bin's **number** in a filter; people see its **start value**.
`add_worksheet_filter` takes start values and writes numbers; `list_filters` and `describe`
translate back. `start = peg + number × size`.

The issue's "Decisions" and "Constraints" sections are binding. Read the issue first.

## Architectural / design changes

- **New core module `bin_values.py`.** The only place that holds the start/number formula,
  the number parsing, the test for a "plain bin" and the refusals. Writing and reading both
  use it, so refusing bins with `peg` other than 0 later is a change in `_scale` only.
  - Layer in `.importlinter`: the line `workbook_io | … | csv_workbook` (above `field_refs`).
  - Imports only `field_refs`, `xml_helpers`, `lxml` and `ToolFailure`.
- **Plain bin** = a `[none:<name>:<suffix>]` instance of a datasource column with
  `calculation class='bin'`. `min:`, `cnt:`, `sum:` of a bin are never translated.
- **The definition comes from the datasource**, not from the sheet's copy. The copy is only
  used to recognise a bin whose definition is gone (reading, shows `bin number n`).
- **Writing:** one call in `add_worksheet_filter` translates (or refuses) the values before
  the filter is built. `filter_xml._member` never quotes a bin's values.
- **Reading:** `describe.sheets._read_filter` takes an optional converter, given only for
  worksheet filters. Without it the behaviour is as today.
- **Size change note:** `field_properties._set_bin_size` words worksheet filters separately.
- Exact arithmetic with `fractions.Fraction`.

## Choices where the issue is silent

1. "Bin definition missing" = the datasource has no such column, but the sheet's copy of it
   is a bin.
2. After a size change, a worksheet filter holding only `%null%` is not named at all.
3. A range at the top level of a bin filter is shown as start values, not `function range`.
4. `list_filters` shows a bin's values in number order, not file order.

## Files

Created:

- `src/tableau_local_mcp/bin_values.py`
- `tests/bin_samples.py`
- `tests/test_bin_values.py`
- `tests/tools/test_bin_filters.py`
- `tests/tools/test_bin_filters_reading.py`

Modified:

- `src/tableau_local_mcp/filter_xml.py`
- `src/tableau_local_mcp/tools/filters_worksheet.py` (573 lines, limit 600)
- `src/tableau_local_mcp/tools/filters.py`
- `src/tableau_local_mcp/tools/field_properties.py`
- `src/tableau_local_mcp/describe/sheets.py`
- `src/tableau_local_mcp/describe/markdown_sheets.py`
- `.importlinter`
- `docs/architecture/architecture.md`
- `tests/test_mcp_client.py` (`TOOL_LIST_LIMIT`)
- `tests/description_snapshot.json`
- `tests/tools/test_bin_size.py`
- `tests/LLM_TEST_PLAN.md`
- `tests/llm_test_setups.py`

## Steps

1. [Write filters by start values](step_1.md)
2. [Read filters on a bin](step_2.md)
3. [Note after a bin size change](step_3.md)

## Open items for the owner

The "Look in Tableau before the merge" list of the issue. If a `peg` other than 0 disagrees
with the formula, `bin_values._scale` has to refuse such bins.
