# Step 9 — Legends shown or hidden in the sheet details

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 9 only: tests first,
then the code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/describe/sheets.py` — `_sheet_settings` (legend part)
- `src/tableau_local_mcp/tools/describe_workbook.py` — `_details` passes `root`, docstring
- `src/tableau_local_mcp/describe/markdown_sheets.py` — `_worksheet_section` passes `root`
- `tests/describe/test_describe_sheets.py`, `tests/tools/test_sheet_settings.py`,
  `tests/describe/test_describe_markdown_sheets.py`
- `tests/description_snapshot.json` (regenerated)

## WHAT

`_sheet_settings` gets a first parameter `root` (the legend cards are in the workbook's
windows), and both callers from step 8 (tool `_details`, command `_worksheet_section`)
pass it:

```python
def _sheet_settings(
    root: etree._Element, ws: etree._Element, ref: Callable[[str], str]
) -> list[tuple[str, str]]:
```

It adds one pair `("legends", …)` when the sheet has a colour, size or shape encoding.
Uses `worksheet_xml._find_cards`.

## ALGORITHM

```
cards = <cards> of the ./windows/window[@class='worksheet'] named like ws, or None
items = []
for kind in ("color", "size", "shape"):
    for column in dict.fromkeys(e.get("column") for e in ws.iterfind(f".//pane/encodings/{kind}") if e.get("column")):
        shown = cards is not None and _find_cards(cards, kind, column)
        items.append(f"{kind} {ref(column)} {'shown' if shown else 'hidden'}")
items -> ("legends", ", ".join(items))
```

## HOW

A missing legend card means hidden, as in `tableau_set_legend`. A sheet without a colour,
size or shape encoding gets no `legends` pair, so it stays as short as today. Wiring is
the one from step 8. Docstring of `tableau_describe_workbook`: add "legends".

## DATA

Tool: `legends: color Region shown, size sum:Amount:qk hidden`.
Command: `- legends: color Region shown, size SUM(Amount) hidden`.

## TESTS

- `tests/describe/test_describe_sheets.py`: card present → shown, absent → hidden, sheet
  without window cards → hidden, no encoding → no pair.
- `tests/tools/test_sheet_settings.py`: `tableau_set_legend` `visible=False` then `True` →
  read back each time with `tableau_describe_workbook` `name`.
- `tests/describe/test_describe_markdown_sheets.py`: the command line.
- Regenerate `tests/description_snapshot.json`, tool list under `TOOL_LIST_LIMIT`. The
  1,544-character budget is shared across epic #195; if the added words don't fit, stop
  and ask the owner instead of raising the limit.
- Slow / integration: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
