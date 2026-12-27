# Step 6 — Note corners: new core module `annotation_xml.py`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_6.md`)
for issue #191 (decision 1, final-round decisions 1–2). Write the tests first, then the
code. This step adds the core module only; step 7 wires it into the tool.

## WHERE

- New: `src/tableau_local_mcp/annotation_xml.py`
- New: `tests/test_annotation_xml.py`
- `.importlinter`: add `annotation_xml` to the layer of `worksheet_xml` and `palette_xml`
- `docs/architecture/architecture.md`: `annotation_xml.py` bullet and the import arrows
  `annotation_xml` → `xml_helpers`, `formula_text` and `value_keys`

## WHAT

```python
Position = list[str | float]

def _add_corners(
    anno: etree._Element,
    table: etree._Element,
    rows: Position | None,
    cols: Position | None,
) -> bool:
    """Append <top-left> and <bottom-right> to an area annotation, tied to the shelves.

    Returns:
        True when a corner names a text value (the reply then says the note shows only
        where that value is on the sheet).

    Raises:
        ToolFailure: For a shelf the note can't be tied to, a missing or wrong position,
            or a position for an empty shelf; the message names the shelf, the field and
            what is needed.
    """

def _shelf_field(table: etree._Element, shelf: str) -> tuple[str, str] | None:
    """Classify a shelf: None when empty, ('text', ref) or ('measure', ref).

    Raises:
        ToolFailure: For any other shelf, with the reason.
    """
```

## HOW

- Shelf text: `table.find(shelf).text`, stripped; empty → None. A single field is a
  text that `formula_text._is_name_chain` accepts; anything else (`/`, `*`,
  parentheses, several chains) → "several fields on Rows" (this also covers combo charts).
- Field data: split the ref with `_split_chain`; datatype from the `<column>` copy behind
  the column-instance in the sheet's `<datasource-dependencies>` of that datasource, else
  `_find_column_in_ds` in the datasource.
- Accepted (allow-list): `none:X:nk` with datatype `string` → text;
  `<agg>:X:qk` with `agg` in `xml_helpers._AGGREGATIONS` (step 1; the same list
  `_is_aggregated_ref` uses, no list of its own here), datatype `integer` or `real`,
  exactly three colon parts → measure.
- Refusal reasons, first match wins: `[:Measure Names]` → Measure Names;
  `[Multiple Values]` → Measure Values; prefix `io` or a set → a set; a column with
  `calculation class='categorical-bin'` → a group; `calculation class='bin'` → a bin;
  datatype `date`/`datetime` → a date; name ending `(generated)` → generated latitude or
  longitude; more than three colon parts → a table calculation; `none:` with datatype
  number or boolean → a number or yes/no dimension; else "neither a text field nor an
  aggregated measure".
- Positions:
  - empty shelf: no position allowed; corner `<node-reference />` with `cell-offset` 0
    (top-left) and 1 (bottom-right).
  - text: one or two values, each written with `value_keys._value_key(str(v), "string")`;
    one value → both corners, offsets 0 and 1; two → first value offset 0 on top-left,
    second offset 1 on bottom-right.
  - measure: exactly two values, each `float(v)` (a text such as `"120"` is accepted);
    Columns: top-left the smaller, bottom-right the larger; Rows: top-left the larger.
  - field present, no position → refuse, e.g. `"Rows has 'Product': give rows_position
    with one or two of its values."` / `"… two numbers of its axis."`
- Columns are the `x-coord`, Rows the `y-coord`. Each corner ends with `<page-reference />`.
  No `text-…` attributes.

## ALGORITHM

```
for shelf, values in (("cols", cols), ("rows", rows)):
    kind = _shelf_field(table, shelf); check values against kind
    tl, br = coord pair for kind (empty / text / measure) as above
for corner, side in (("top-left", 0), ("bottom-right", 1)):
    vc = SubElement(SubElement(anno, corner), "visual-coordinate", class="axis")
    append x-coord(cols side), y-coord(rows side), page-reference
return any shelf was text
```

## DATA

Text coordinate:
```xml
<y-coord cell-offset='0'><node-reference><fields><field>[ds].[none:Product:nk]</field></fields>
  <multibucket><bucket>"Doohickey"</bucket></multibucket></node-reference></y-coord>
```
Measure coordinate:
```xml
<x-coord axis-value='120.0'><node-reference><axis>[ds].[sum:Amount:qk]</axis></node-reference></x-coord>
```
Empty shelf: `<x-coord cell-offset='0'><node-reference /></x-coord>`.

## TESTS

- `tests/test_annotation_xml.py` (exact XML, because the schema and the file check accept
  wrong corners):
  - text on Rows, one value and two values; text on Columns; text on both shelves;
    measure on Columns with text on Rows; two measures (scatter); measure on Rows (larger
    on top); measure given as text `"120"`; empty shelves.
  - parametrized refusals: several fields, Measure Names, Measure Values, set, group,
    bin, discrete and continuous date, number dimension, boolean dimension, generated
    latitude, table calculation, unaggregated number (`none:X:qk`); each message names
    the reason.
  - missing position names the shelf and the field; position for an empty shelf refused;
    one number for a measure refused; a non-number for a measure refused.
- Slow/integration tests exercising this step: none.
