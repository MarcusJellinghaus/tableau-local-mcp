# Step 11: theme mark palette

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 11 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/themes.py` (`tableau_apply_theme`, `mark_palette`)
- Tests: `tests/schema_cases/cases_look.py`, `tests/tools/test_themes.py`

## WHAT

`mark_palette` writes the palette in step 10's form on every targeted sheet that has a colour
encoding, instead of changing `palette` only on pane encodings that already have one:

```xml
<table><style><style-rule element='mark'>
  <encoding attr='color' field='[federated.sales].[none:Region:nk]' palette='tableau10_0' type='palette'/>
```

## HOW

- For each target sheet: `field = _color_field(table)` (from `worksheet_xml`); with a field,
  `_palette_encoding(table, field).set("palette", params.mark_palette)`; without one, collect
  the sheet name.
- The reply line becomes `Mark Palette → <name>`, followed by
  `Sheets without a color encoding: A, B` when there are any.
- When `mark_palette` is the only setting and no target sheet has a colour encoding, nothing
  changes: return `Error: No targeted worksheet has a color encoding for mark_palette.`
- Description of `mark_palette`: applied to every targeted sheet with a colour encoding.

## ALGORITHM

```
missing = []
for ws in target_ws:
    table = ws.find("table"); field = _color_field(table) if table is not None else None
    if field is None: missing.append(name); continue
    _palette_encoding(table, field).set("palette", params.mark_palette)
report missing in the reply
```

## DATA

Reply as today plus the missing-sheet line.

## TESTS

- Cases: `mark_palette` on all sheets (Sheet 1 has a colour encoding; xpath
  `//worksheet[@name='Sheet 1']/table/style/style-rule[@element='mark']/encoding[@palette='tableau10_0']`).
- `test_themes.py`: the reply names "Sheet 2" as without a colour encoding; `mark_palette`
  alone on sheets without colour encoding returns `Error` and leaves the cache unchanged.
- Slow / integration tests: none.
