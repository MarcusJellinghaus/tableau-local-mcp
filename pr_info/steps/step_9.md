# Step 9: add and remove encoding

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 9 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py` (`_PREFIX_TO_DERIVATION` gets `"med": "Median"`)
- `src/tableau_local_mcp/worksheet_xml.py` (`_PANE_ORDER`)
- `src/tableau_local_mcp/tools/encodings.py` (`tableau_add_encoding`, `tableau_remove_encoding`)
- `src/tableau_local_mcp/tools/field_dependencies.py` (reader for `<text>` / `<lod>`)
- `docs/architecture/architecture.md` (element-order rule names `<pane>` / `_PANE_ORDER`)
- Tests: `tests/schema_cases/cases_marks.py`, `tests/tools/test_encodings.py`,
  `tests/tools/test_field_dependencies.py`

## WHAT

```python
# encodings.py
_ENCODING_TAGS = {"color": "color", "size": "size", "label": "text", "text": "text",
                  "detail": "lod", "tooltip": "tooltip", "shape": "shape"}
_REPEATABLE = {"lod", "tooltip"}
_AGG_PREFIX = {"sum": "sum", "avg": "avg", "min": "min", "max": "max", "count": "cnt",
               "countd": "ctd", "median": "med", "none": "none"}

# worksheet_xml.py — child order of <pane> (PaneSpecification-G)
_PANE_ORDER = ["view", "mark", "mark-sizing", "add-in", "encodings", "label-data", "dropline",
               "trendline", "reference-line", "customized-tooltip", "customized-label", "style"]
```

## HOW

`tableau_add_encoding`:

- Unknown `encoding_type` → `Error` (checked first). Unknown `aggregation` → `Error: Unknown
  aggregation '…'. Use: sum, avg, …` (no silent `sum`).
- Field: `_resolve_field_full(field_name, ds, ds_name)` (gives `usr:` for calculated measures,
  `:ok` for ordinal fields); unknown → `Error` with the available fields as today. For a
  measure with an `aggregation`, resolve again as `f"{_AGG_PREFIX[agg]}:{internal}:qk"`, so
  prefix and derivation come from `_PREFIX_TO_DERIVATION` (`ctd` / `CountD`, `med` / `Median`).
- Pane: `_first_pane(table)`; `<encodings>` = existing or
  `_insert_in_order(pane, "encodings", _PANE_ORDER)` (right place when the pane has `<style>`).
- Tag `_ENCODING_TAGS[type]`: non-repeatable tags replace the existing one; `lod` / `tooltip`
  append, unless one with the same `column` exists (reply "already on …", no store).
- Dependencies: `_add_dependencies(view, ds, [info])` replaces the hand-written block.
- No `type=` attribute on the element (not in the schema).

`tableau_remove_encoding`: removes every `encodings/<tag>` of all panes (and a legacy
`encodings/encoding[@attr=type]` from earlier versions); unknown type → `Error`.

`tableau_get_field_dependencies`: the encoding loop also scans `text` (shown as "Label
encoding") and `lod` ("Detail encoding").

## ALGORITHM (add)

```
tag = _ENCODING_TAGS[type]; info = resolve field (with aggregation for measures)
pane = _first_pane(table); encs = pane.find("encodings") or _insert_in_order(pane, "encodings", _PANE_ORDER)
same = encs.findall(tag)
if tag in _REPEATABLE: if any(e.get("column") == ref for e in same): return already-there reply
else: remove all of same
SubElement(encs, tag, column=info["qualified_ref"]); _add_dependencies(view, ds, [info])
```

## DATA

Reply as today, with the reference written.

## Size

`encodings.py` is at risk (summary, "600-line limit"); replacing the hand-written dependency
block with `_add_dependencies` shrinks it. If the step would still push it past 600,
`tableau_set_color_palette` with its input model moves to a new `tools/color_palette.py`
(registered in `server.py`; step 10 rewrites it there), unless step 5's move was enough; the
step says so.

## TESTS

- Cases (`cases_marks.py`): one per type (color, size, label, detail, tooltip, shape) on
  "Sheet 2"; a second detail field adds a second `<lod>`
  (xpath `count(//worksheet[@name='Sheet 2']//encodings/lod)=2` via setup); a pane with
  `<style>` and no `<encodings>` (`prepare`); remove an encoding written by
  `tableau_create_worksheet` (Sheet 1's `<color>`).
- `test_encodings.py`: Profit Ratio gets `usr:`; Order Date gets `:ok`; `countd` gives `ctd:`
  with derivation `CountD`; `median` gives `med:` / `Median`; `aggregation='mode'` returns
  `Error`.
- `test_field_dependencies.py`: a `<text>` and a `<lod>` encoding are reported.
- `tests/test_failed_calls.py` case `encoding` still passes.
- Slow / integration tests: none.
