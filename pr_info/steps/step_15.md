# Step 15: annotations

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 15 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/annotations.py` (`tableau_add_annotation`,
  `tableau_remove_annotation`; the local `_TABLE_ELEMENT_ORDER` / `_insert_in_table_order`
  are replaced by `_insert_in_order(table, tag, _TABLE_ORDER)` from `worksheet_xml`)
- Tests: `tests/schema_cases/cases_annotations.py`, `tests/tools/test_annotations.py`

## WHAT

```xml
<table>…<rows/><cols/>…<annotations>
  <annotation class='area' id='0'>
    <formatted-text><run fontsize='10' fontcolor='#333333'>Peak</run></formatted-text>
    <text x='0.5' y='0.5'/>
  </annotation>
</annotations>…</table>
```

- `<annotations>` in `<table>` (not `<view>`), at its place: `_insert_in_order(table,
  "annotations", _TABLE_ORDER)`, so it follows `<cols>`, `<subtotals>`, `<mark-labels>` ….
- `annotation_type` other than `area` → `Error: Annotation type '…' needs a target mark,
  which this tool can't set; use 'area'.` Unknown type → same check.
- `id`: the lowest non-negative integer not used by an annotation of the worksheet.
- Position: `<text x=… y=…>` from `x` / `y`, each defaulting to 0.5 (position TK); no
  `x` / `y` attributes on `<annotation>`.
- Text: `_add_formatted_text(anno, text, font_size, font_color)` (`dashboard_xml`), which
  checks the font.
- `tableau_remove_annotation`: removing the last annotation also removes `<annotations>`.

## HOW

- Descriptions: `annotation_type` "only 'area' is supported"; `x` / `y` "text position in the
  annotation area, 0.0–1.0, default 0.5".
- `_TABLE_ORDER` exists in `worksheet_xml` since step 8. `tableau_add_totals` still calls the
  removed `_insert_in_table_order` for `<subtotals>`: switch that call to
  `_insert_in_order(table, "subtotals", _TABLE_ORDER)` too (step 16 rewrites the tool).

## ALGORITHM (add)

```
if annotation_type != "area": return error
annotations = table.find("annotations") or _insert_in_order(table, "annotations", _TABLE_ORDER)
used = {int(a.get("id")) for a in annotations.findall("annotation") if a.get("id", "").isdigit()}
anno = SubElement(annotations, "annotation", {"class": "area", "id": str(min(set(range(len(used) + 1)) - used))})
_add_formatted_text(anno, text, font_size, font_color); SubElement(anno, "text", x=…, y=…)
```

## DATA

Reply as today.

## TESTS

- Cases: add an area annotation with font size and colour; add one to a table that has
  `<subtotals>` and `<mark-labels>` (`prepare`); remove the only annotation (setup: add) —
  xpath `not(//worksheet[@name='Sheet 1']//annotations)`.
- `test_annotations.py`: two annotations get ids 0 and 1 (the schema doesn't check unique
  ids); `point` and `mark` return `Error`; `font_color='red'` returns `Error`.
- Existing annotation tests that expect `<view><annotations>` change to `<table>`.
- Slow / integration tests: none.

If the schema rejects `id` on `<annotation>` or the `<text>` child, write one line to
`pr_info/.blocked.txt` and stop.
