# review-implementation review log 1

## Round 1 — 2026-12-30

**Findings**:

`src/tableau_local_mcp/tools/worksheets_create.py:315` — low — When the chart replaces a given `color` with Measure Names, that field's dependency is still written: it was resolved at :193 and `_add_dependencies` (:346) writes every entry of `resolved`. A colour field that sits on no shelf therefore leaves an unused `<column-instance>` on the sheet. The text table already does the same with a replaced `label`.
`src/tableau_local_mcp/tools/encodings.py:463` — low — `_listed_measures` and `palette_xml._sheets_showing` (`src/tableau_local_mcp/palette_xml.py:240`) repeat the same lookup: the sheet's view, then its Measure Names filter, then `_shown_measures`. One shared helper in `filter_xml.py` that takes a table would remove the copy.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/worksheets_create.py, when the multi-measure chart replaces a given `color` field with Measure Names (around :315), drop that colour field's entry from `resolved` before `_add_dependencies` (:346) runs, so no unused `<column-instance>` is written for a field that sits on no shelf. Apply the same fix to the text-table path where a given `label` is replaced. Add a test that asserts the replaced colour/label field gets no column-instance on the sheet.
- Extract the shared lookup (the sheet's view, then its Measure Names filter, then `_shown_measures`) into one helper in src/tableau_local_mcp/filter_xml.py that takes a table, and use it from both `_listed_measures` in src/tableau_local_mcp/tools/encodings.py (:463) and `_sheets_showing` in src/tableau_local_mcp/palette_xml.py (:240) in place of the duplicated code.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-30

**Findings**:

I found nothing substantive to report on #237 in round 2.

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
