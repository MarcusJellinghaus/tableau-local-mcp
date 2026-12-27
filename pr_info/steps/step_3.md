# Step 3: replies and the workbook description show `even` and `fixed 200px`

## LLM prompt

Read `pr_info/steps/summary.md` and issue #177 ("Decisions" 10), then implement this step
(`pr_info/steps/step_3.md`) only. Write the tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/dashboard_layout_xml.py`: `Zone`, `_read_dashboard`, `_zone_line`
- `src/tableau_local_mcp/describe/markdown_sheets.py`: `_zone_text`
- Tests: `tests/test_dashboard_layout_xml.py`, `tests/describe/test_describe_markdown_sheets.py`

## WHAT

```python
@dataclass(frozen=True)
class Zone:
    ...                 # existing fields
    even: bool = False  # layout-strategy-id='distribute-evenly'
    fixed: str = ""     # fixed-size in pixels; "" when not fixed or inside an even container
```

## HOW

- `_read_dashboard.walk(parent, depth, parent_even)`: `even` from the zone's own
  `layout-strategy-id`; `fixed` = `fixed-size` when `is-fixed` is `true` or `1`, the value is
  digits and the parent is not even.
- `_zone_line` and `_zone_text`: after `w×h`, `even` for an even zone and `fixed <n>px` for a
  fixed one, before `hidden`.
- Docstrings of both formatters name the two new words.

## ALGORITHM

```
parts = (..., f"{w}×{h}", "even" if zone.even else "", f"fixed {zone.fixed}px" if zone.fixed else "",
         "hidden" if zone.hidden else "")
```

## DATA

Zone line: `3 horz 0,0 100000×100000 even`, `4 worksheet Sales 0,0 16667×100000 fixed 200px`.
Description item: `  - worksheet Sales 0,0 16667×100000 fixed 200px`.

## TESTS

- `tests/test_dashboard_layout_xml.py`: even container line; fixed child line; `is-fixed='1'`
  read; no `fixed` inside an even container; `is-fixed='false'` shows nothing
- `tests/describe/test_describe_markdown_sheets.py`: the same two words in the description
- Reply and description snapshots: regenerate only if a sample already carries these attributes
  (`UPDATE_REPLY_SNAPSHOT=1`), review the diff

Slow or integration tests: none.
