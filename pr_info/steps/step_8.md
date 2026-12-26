# Step 8: mark types

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 8 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/worksheet_xml.py` (map, `_mark_class`, `_first_pane`)
- `src/tableau_local_mcp/tools/worksheets_create.py`, `worksheets_modify.py`
  (`tableau_modify_worksheet`, `tableau_set_mark_type`)
- `docs/architecture/architecture.md` (element-order rule)
- Tests: `tests/test_worksheet_xml.py`, `tests/schema_cases/cases_marks.py` (new),
  `tests/tools/test_worksheets_create.py` (from step 3), `tests/tools/test_worksheets_modify.py`

## WHAT

```python
# worksheet_xml.py — input name (lower case) -> schema value
_MARK_TYPES = {
    "automatic": "Automatic", "bar": "Bar", "line": "Line", "area": "Area",
    "circle": "Circle", "square": "Square", "shape": "Shape", "pie": "Pie",
    "gantt bar": "GanttBar", "text": "Text", "map": "Multipolygon",
    "polygon": "Polygon", "density": "Heatmap",
}

def _mark_class(name: str) -> str:
    """Return the schema's mark class for a mark-type name, ignoring case.

    Raises:
        ValueError: "Invalid mark type '<name>'. Use: Automatic, Bar, …" for an unknown name.
    """

def _first_pane(table: etree._Element) -> etree._Element:
    """Return the table's first <pane>; create one inside the existing <panes> when it has none."""
```

## HOW

- `tableau_create_worksheet`: `mark.set("class", _mark_class(params.mark_type))`, checked
  before anything is built; the `measure_filter` override sets `"Square"`.
- `tableau_modify_worksheet`: replaces its local `valid_marks` with `_mark_class`.
- `tableau_set_mark_type`: replaces `valid_types`; sets every pane's mark; with no pane uses
  `_first_pane(table)` (never a second `<panes>`). A new pane holds `<view><breakdown
  value='auto'/></view>` and `<mark>` (pane order: view, mark). `<panes>` itself is created
  with `_insert_in_order(table, "panes", _TABLE_ORDER)` when missing.
- Add `_TABLE_ORDER` (child order of `<table>`, from `Workbook-VisualSpecification-G`:
  view, style, panes, mark-layout, rows, cols, table-calc-densification, pages,
  join-lod-include-overrides, join-lod-exclude-overrides, subtotals, table-calculations,
  show-full-range, extend-time-series, consider-zeros-empty, percentages, mark-labels,
  annotations, page-trail-options, trail-overrides, tooltip-style) to `worksheet_xml.py`.
- Descriptions of `mark_type` keep the input names (Gantt Bar, Map, Density …).
- `docs/architecture/architecture.md`, rule on element order: add "a worksheet's `<table>`
  (`_TABLE_ORDER`)"; step 9 adds `<pane>` (`_PANE_ORDER`) the same way.

## ALGORITHM (`_first_pane`)

```
pane = table.find("panes/pane")
if pane is not None: return pane
panes = table.find("panes") or _insert_in_order(table, "panes", _TABLE_ORDER)
pane = SubElement(panes, "pane"); view = SubElement(pane, "view")
SubElement(view, "breakdown", value="auto"); SubElement(pane, "mark", {"class": "Automatic"})
return pane
```

## DATA

Replies show the schema value (`→ **GanttBar**`).

## TESTS

- `test_worksheet_xml.py`: `_mark_class("gantt bar") == "GanttBar"`, `"MAP"` → `Multipolygon`,
  unknown raises; `_first_pane` on an empty `<panes>` creates one pane inside it.
- Cases (`cases_marks.py`, added to `CASES`): create with `Gantt Bar`, `Map`; modify with
  `Gantt Bar`; set_mark_type with `Density`, `Map`, and on a sheet with an empty `<panes>`
  (`prepare` empties the panes of "Sheet 2").
- `tests/tools/test_worksheets_create.py`: `tableau_create_worksheet` with
  `mark_type='Blob'` returns `Error` (was success).
- `test_worksheets_modify.py`: `tableau_set_mark_type` with `Blob` returns `Error`.
- Slow / integration tests: none.
