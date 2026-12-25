# Step 2 — `tableau_set_axis` writes valid ranges and formats, or fails

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only.
Write the tests first and confirm they fail, then implement until they pass and the project's checks
are clean. Produce exactly one commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`: new `_table_style_rule`
- `src/tableau_local_mcp/tools/formatting.py`: `tableau_set_axis`, `SetAxisInput.field_name` description,
  module-level `_set_format` (replaces the nested `set_format`)
- `tests/tools/test_formatting.py` (new)

## WHAT

```python
# xml_helpers.py
def _table_style_rule(table: etree._Element, element: str) -> etree._Element:
    """Find or create <style> in <table> (right after <view>) and its <style-rule element=…>."""

# formatting.py
def _set_format(rule: etree._Element, attr: str, value: str,
                field: str | None = None, scope: str | None = None) -> None:
    """Upsert <format>, matching attr, field and scope; with a field also set class="0"."""
```

`field_name` description: "Field whose axis to configure (e.g., 'Sales'); must be a measure on Rows or
Columns. Required for fixed_range_min / fixed_range_max. If None, formats apply to all axes."

## HOW

- `_table_style_rule`: `style = table.find("style")`; if `None`, insert a new `<style>` at
  `index(view) + 1` (0 without `<view>`). Find the rule by a loop over `style.findall("style-rule")`,
  else `SubElement(style, "style-rule", element=element)`.
- `tableau_set_axis` no longer touches `<worksheet><style>` or `<view>`.

## ALGORITHM

```
formats = [(attr, value, change_text) for each given title/subtitle(+auto-subtitle)/hide_axis/hide_gridlines/tick_color]
has_range = min is not None or max is not None
if not formats and not has_range: return "No axis changes specified."      # tree untouched
find ws (error), table = ws.find(".//table") -> "Error: Worksheet 'X' has no table." if None
if has_range and not field_name: error;  if field_name: info = _resolve_field_full(...) -> error if None,
    error if column role != "measure"; scope = "rows" if ref in rows text, "cols" if in cols text, else error
existing = encoding attr="space" with same field+scope in the table's axis rule (read-only lookup);
    merged min/max = params over existing values; error if both set and min >= max
write: rule = _table_style_rule(table, "axis"); _set_format(...) for each format (field/scope if field_name);
    upsert encoding, set min/max from merged, range-type = fixed | fixedmin | fixedmax
```

## DATA

Range (schema form, in `<table><style><style-rule element="axis">`):

```xml
<encoding attr="space" class="0" field="[federated.sales].[sum:Amount:qk]" field-type="quantitative"
          scope="rows" type="space" min="0.0" max="100.0" range-type="fixed"/>
```

- only min → `range-type="fixedmin"`, no `max`; only max → `fixedmax`, no `min`; values via `str(float)`.
- Field format: `<format attr="title" class="0" field="…" scope="rows" value="…"/>`; without
  `field_name` as now: `<format attr="title" value="…"/>`.
- Reply lists `Range min → …` / `Range max → …` with the other changes.
- Errors (`Error: …`, tree unchanged): range without `field_name`; unknown field; dimension; field on
  neither shelf; worksheet without a table; min not below max.

If the issue's encoding example above fails `schema_errors`, write one line to `pr_info/.blocked.txt`
and stop.

## TESTS

`tests/tools/test_formatting.py`, with `sheet_workbook` (Amount on rows, Region on cols unless stated) and
`schema_errors`; "unchanged" = `etree.tostring` of the cached root equal before and after:

- min+max on a plain column → `schema_errors == []`, encoding attributes exactly as in DATA, reply
  lists the range
- min only → `fixedmin` without `max`; max only → `fixedmax` without `min`
- second call with only max on an existing min+max range → one encoding, old min kept, `fixed`
- Amount on cols → `scope="cols"`
- parametrized errors, each with tree unchanged: range without field, unknown field, `Region`,
  field on neither shelf (`rows=["Region"], cols=[]`), table removed from the cached worksheet, min ≥ max
- title with `field_name` → format in `<table><style>` axis rule with field/scope/class, nothing in
  `<worksheet><style>`, schema valid
- title without field, then title with field → two formats (no overwrite)
- no settings → "No axis changes specified." and tree unchanged

Slow/integration tests: none.
