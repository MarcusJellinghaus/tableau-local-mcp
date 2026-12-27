# Step 8 — Axis title and fixed range in the sheet details

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 8 only: tests first,
then the code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/describe/sheets.py` — new `_sheet_settings` (with the axis part)
- `src/tableau_local_mcp/tools/describe_workbook.py` — `_details`, docstring
- `src/tableau_local_mcp/describe/markdown_sheets.py` — `_worksheet_section`
- `docs/architecture/architecture.md` — `describe/sheets.py` sentence
- `tests/describe/test_describe_sheets.py`, `tests/tools/test_sheet_settings.py`,
  `tests/describe/test_describe_markdown_sheets.py`
- `tests/description_snapshot.json` (regenerated)

## WHAT

```python
def _sheet_settings(
    ws: etree._Element, ref: Callable[[str], str]
) -> list[tuple[str, str]]:
    """The settings of a sheet that can only be written elsewhere, as (label, value).

    Returns:
        One pair per axis with a title or fixed range; [] for a sheet without a table
        or without such settings.
    """
```

No `root` parameter in this step: the axis part doesn't need it. Step 9 adds it for the
legend cards in the windows.

## ALGORITHM (axis part)

```
table = ws.find("table"); None -> []
parts: dict[field or "", list[str]] in file order
for rule in table.iterfind("style/style-rule[@element='axis']"):
    format attr='title' -> 'title "<v>"', or "title hidden" when v == ""
    encoding attr='space': fixed -> "range <min> to <max>", fixedmin -> "from <min>",
                           fixedmax -> "up to <max>", any other range-type -> skip
pairs: ("axes", …) for "" (all axes), (f"axis {ref(field)}", ", ".join(parts)) per field
```

## HOW

- Tool `_details`: after `_detail_block`, add
  `f"{label}: {value}"` for each pair, with `ref = lambda c: _short_ref(own, c, measures)`;
  before the shared-filters line. Skip for a sheet without a view.
- Command `_worksheet_section`: after `_analysis_lines`, add `f"- {label}: {value}"` with
  its existing `ref`.
- Docstring of `tableau_describe_workbook`: name axis titles and fixed ranges in the
  details.

## DATA

Tool: `axis sum:Amount:qk: title "Revenue", range 0.0 to 1000.0`, `axes: title hidden`.
Command: `- axis SUM(Amount): title "Revenue", range 0.0 to 1000.0`.

## TESTS

- `tests/describe/test_describe_sheets.py`: `_sheet_settings` on XML with a field title,
  an all-axes empty title, `fixed`, `fixedmin`, `fixedmax`, and a dual-axis
  `encoding attr='space' fold='true'` without range → not listed.
- `tests/tools/test_sheet_settings.py`: `tableau_set_axis` title and range → read back with
  `tableau_describe_workbook` `name`; a sheet without axis settings → details as today.
- `tests/describe/test_describe_markdown_sheets.py`: the command shows the same.
- Regenerate `tests/description_snapshot.json`, tool list under `TOOL_LIST_LIMIT`. The
  1,544-character budget is shared across epic #195; if the added words don't fit, stop
  and ask the owner instead of raising the limit.
- Slow / integration: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
