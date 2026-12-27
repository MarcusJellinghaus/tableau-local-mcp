# Step 7 — Manual sort order and reference line label text in the sheet details

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 7 only: tests first,
then the code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/worksheet_view.py` — `_analyze_worksheet` (two keys),
  `_detail_block` (file at 533 lines: keep it small)
- `src/tableau_local_mcp/describe/markdown_sheets.py` — `_analysis_lines`
- `src/tableau_local_mcp/tools/describe_workbook.py` — docstring only
- `docs/architecture/architecture.md` — `worksheet_view.py` sentence
- New `tests/tools/test_sheet_settings.py`; `tests/describe/test_describe_markdown_sheets.py`
- `tests/description_snapshot.json` (regenerated)

## WHAT

In `_analyze_worksheet`:

```python
# sort dict
"order": [_bare_key(b.text or "") for b in sort.iterfind("dictionary/bucket")]
         if sort.tag == "manual-sort" else [],
# reference line dict
"label": rl.get("label", ""),
```

`_bare_key` comes from `value_keys` (a lower layer `worksheet_view` may import); it strips
one outer pair of `"` or `#`. No new helper.

## ALGORITHM

```
tool _detail_block:
  non-manual sorts -> today's "sorts: …" line (direction words)
  each manual sort -> _wrap(f"manual sort {short(column)}", order)   # no direction word
  reference line   -> ', label "<text>"' when label is set, else ', label <label-type>'
command _analysis_lines:
  manual sort      -> _wrap(f"- sort {ref(column)}", order)
  reference line   -> same label rule
```

## HOW

`_wrap` comes from `reply_stop`, so a long order is wrapped under `LINE_CHARS`. The
overview of the workbook is unchanged.

## DATA

Tool: `manual sort Region (4): West, East, North, South`,
`reference lines: 1 on sum:Amount:qk, label "Target", value 100`.
Command: `- sort Region (4): West, East, North, South`.

## TESTS

- `tests/tools/test_sheet_settings.py`: `tableau_add_sort` manual → `tableau_describe_workbook`
  with `name` shows the order without "ascending"/"descending"; a natural sort still shows
  its direction; `tableau_add_reference_line` with `label_text` → label text shown; a
  sheet without them → details as today; a long manual order wraps.
- `tests/describe/test_describe_markdown_sheets.py`: the same for the command.
- Regenerate `tests/description_snapshot.json`, tool list under `TOOL_LIST_LIMIT`. The
  1,544-character budget is shared across epic #195; if the added words don't fit, stop
  and ask the owner instead of raising the limit.
- Slow / integration: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
