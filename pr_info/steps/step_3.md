# Step 3 — Reference lines go into the pane, valid and with unique ids

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) only.
Write the tests first and confirm they fail, then implement until they pass and the project's checks
are clean. Produce exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/annotations.py`: `tableau_add_reference_line`,
  `tableau_remove_reference_line`, `AddReferenceLineInput.custom_value` description
- `tests/tools/test_annotations.py` (new)

Uses `_table_style_rule` and `_resolve_field_full` from `xml_helpers` (step 2 added the former).

## WHAT

No new public functions. Module constants:

```python
_FORMULAS = {"average", "median", "min", "max", "sum", "total", "custom"}
_AFTER_REFERENCE_LINES = ("customized-tooltip", "customized-label", "style")
```

`custom_value` description: "Required for 'custom': the fixed value for the line (0 is valid).
Ignored for other formulas."

## ALGORITHM (`tableau_add_reference_line`)

```
if formula not in _FORMULAS: error;  if formula == "custom" and custom_value is None: error
find ws, table (errors as now); ds, ds_name; info = _resolve_field_full(axis_field, ds, ds_name) -> error if None
ref = info["qualified_ref"]; panes = table.findall(".//pane") -> "Error: Worksheet 'X' has no pane." if empty
pane = first pane whose x-axis-name or y-axis-name == ref, else panes[0]
ids = {rl.get("id") for rl in ws.iter("reference-line")}; n = 0; while f"refline{n}" in ids: n += 1
build <reference-line> (attributes below); insert before first child of pane with tag in
    _AFTER_REFERENCE_LINES, else append; formats (stroke-color, fill-above, fill-below) go to
    _table_style_rule(table, "refline") with id=ref_id
```

`tableau_remove_reference_line`: collect the ids of the removed lines; then remove every
`ws.findall(".//style-rule[@element='refline']/format")` whose `id` is in that set (covers
`<table><style>` and formats older versions left in `<worksheet><style>`).

## DATA

```xml
<reference-line id="refline0" axis-column="[federated.sales].[sum:Amount:qk]"
  value-column="[federated.sales].[sum:Amount:qk]" scope="per-table" label-type="automatic"
  z-order="1" formula="average" enable-instant-analytics="true"/>
```

- `custom` → `formula="constant" value="<str(custom_value)>"`; `custom_value` with another formula ignored.
- `label_text` → `label` + `label-type="custom"` (as now). `z-order` = number of existing lines + 1 (as now).
- `fill_above="#hex"` → `fill-above="true"` plus `<format attr="fill-above" id="refline0" value="#hex"/>`
  in the refline rule; `fill_below` likewise. `line_color` → `<format attr="stroke-color" id=… value=…/>`.
- Reply as now (Formula shows the input formula).
- Errors (`Error: …`, tree unchanged): unknown formula, custom without value, unknown field, no pane.

If a line built as above with default label/scope fails `schema_errors`, write one line to
`pr_info/.blocked.txt` and stop.

## TESTS

`tests/tools/test_annotations.py`, with `sheet_workbook(["Amount"], ["Region"])` and `schema_errors`:

- average line → `schema_errors == []`, line is a child of the pane right after `<encodings>`,
  required attributes present with the values above, nothing under `<view>`
- custom with `custom_value=0` → `formula="constant" value="0.0"`, schema valid
- `line_color`, `fill_above`, `fill_below` → `fill-above="true"`, formats in `<table><style>` refline
  rule with the line's id, nothing in `<worksheet><style>`, schema valid
- parametrized errors with tree unchanged: unknown formula, custom without value, unknown field,
  all panes removed from the cached tree
- add two, remove `refline0`, add → new id is `refline0`, ids unique
- add with colour, remove it, add with colour → exactly one `stroke-color` format with id `refline0`
- second pane added to the cached tree with `y-axis-name` = Amount's ref → line goes into that pane

Slow/integration tests: none.
