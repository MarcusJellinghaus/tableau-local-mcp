# Step 5: legend

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 5 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/encodings.py` (`tableau_set_legend`)
- Tests: `tests/schema_cases/cases_look.py`, `tests/tools/test_encodings.py` (new)

## WHAT

`tableau_set_legend` adds or removes the legend card in the sheet's window:

```xml
<edge name='right'><strip size='160'><card pane-specification-id='0' param='[federated.sales].[none:Region:nk]' type='color'/></strip></edge>
```

No `<worksheet><style>` any more.

## HOW

- `legend_type` must be `color`, `size` or `shape`, else `Error`.
- The field is the `column` of the first `<encodings>/<{legend_type}>` in the sheet's panes;
  none → `Error: Worksheet '…' has no {legend_type} encoding.`
- Window: `_worksheet_window(root, name)` from `worksheet_xml`.
- Show: if no `card[@type=legend_type][@param=column]` exists, append it in a new `<strip>`
  of the `right` edge (edge created when missing, appended after the existing edges).
- Hide: remove the matching card, then its strip / edge when left empty. Nothing to hide →
  reply that the legend is already hidden (no ✅, no store).

## ALGORITHM

```
column = first encoding column of type legend_type, else error
win = _worksheet_window(root, ws_name); cards = win.find("cards")
match = [c for c in cards.iter("card") if c.get("type") == legend_type and c.get("param") == column]
visible: if not match: edge = right edge or new; strip = SubElement(edge, "strip", size="160"); card(...)
hidden: remove match, then empty strip / edge
```

## DATA

Replies as today (`✅ Shown **color** legend on **Sheet 1**`). Tool description: shows or hides
the legend card of a color, size or shape encoding.

## Size

`encodings.py` (467 lines) is at risk (summary, "600-line limit"). If the step would push it
past 600, `tableau_set_legend` with its input model and private helpers moves to a new
`tools/legend.py` (registered in `server.py`), and the step says so.

## TESTS

- Cases: show colour legend (base "Sheet 1" has a colour encoding; xpath
  `//window[@name='Sheet 1']//card[@type='color']`); hide after a show in setup.
- `test_encodings.py`: no size encoding → `Error`; showing twice adds one card.
- Slow / integration tests: none.
