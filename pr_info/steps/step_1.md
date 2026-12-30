# Step 1: An unsized blank in a column fills the rest without a fixed size

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step only (`pr_info/steps/step_1.md`).
Write the tests first, then the change. One commit: tests and implementation, with all checks passing.

## WHERE

- `src/tableau_local_mcp/dashboard_sizing.py`, function `_plan`
- Tests: new `tests/test_dashboard_sizing_blank.py`; change `tests/test_dashboard_sizing_add.py`

## WHAT

`_plan(direction, children, length, exact, refuse=True) -> Plan` keeps its signature. The only
change is how `kept` is chosen in the `else:` branch (there are free children):

## ALGORITHM

```
sheets = [i for i in free if children[i].has_sheet]
if sheets:
    kept = sheets[-1]
elif content:  # content is non-empty only in a column (_is_content)
    blanks = [i for i in free if children[i].kind == "blank"]
    kept = blanks[-1] if blanks else None
if kept is None and not exact:
    notes.append(<the existing "fixed at their share" note>)
```

Everything else stays: the other free children are fixed at `share`, and `extents[kept]` gets
the rest. `fit` becomes true, but a blank holds no sheet, so `_sheets_in` gives no fit to set.
Check that `_set_child_size` and `_build_children` add no empty note in that case.

`dashboard_sizing.py` has 578 lines. Keep the change to a few lines and stay at or below 600.

## DATA

`Plan.kept_free` is the blank's index, and `Plan.fixed[blank]` is `None`, so `_write_sizes` clears
`is-fixed` / `fixed-size` on it.

Removing such a blank: the blank is now a free child (`_is_free`), so `_remove_zones` repairs
its container. In a column [Sheet 1 at 300 px, legend, blank], removing the blank leaves no free
child, and `_repair_container` clears Sheet 1's `is-fixed` / `fixed-size`: Sheet 1 fills the
rest of the column. This is the #177 rule and needs no code change; the test below pins it.

## TESTS

`tests/test_dashboard_sizing_blank.py`:
- `_plan` directly: in a `vert` column, [color-legend, filter, blank] puts the blank in
  `kept_free` with `fixed` all `None` and no "fixed at their share" note. The same holds with
  the blank above the legends, between them, and below one filter card.
- Two blanks: only the last one is kept; the other stays fixed at its share.
- `horz` row with a legend and a blank: unchanged (the blank is fixed, as before).
- A column with a free worksheet: the worksheet stays the kept child.
- Through `tableau_build_layout_tree` (use the `run_tool` / `write_twb` fixtures and `BASE_TWB`
  as in `tests/tools/test_encoding_legends.py`): first give Sheet 1 a color encoding with
  `tableau_add_encoding` (`BASE_TWB` has none). Then a column with Sheet 1 at `size: '300px'`,
  a color legend of Sheet 1 and a `blank` writes no `is-fixed` on the blank or the legend.
- Same board, then `tableau_modify_dashboard` with `remove_zone_id` of the blank: Sheet 1's zone
  has no `is-fixed` / `fixed-size` left, and the legend stays.

`tests/test_dashboard_sizing_add.py`: the case `text_only_column_blank` now expects
`[None, None, None]`.

Slow or integration tests: none.
