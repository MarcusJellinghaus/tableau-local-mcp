# Step 2: Refuse a legend or filter card whose worksheet isn't on the dashboard

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step only (`pr_info/steps/step_2.md`).
Write the tests first, then the change. One commit: tests and implementation, with all checks
passing. Leave tool and field descriptions alone; step 5 changes them.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`: new `_SHEET_CONTROLS`, new `_refuse_off_board`
- `src/tableau_local_mcp/tools/dashboard_objects.py`: `tableau_add_dashboard_filter`
- `src/tableau_local_mcp/dashboard_build.py`: `_build_layout`
- Tests: new `tests/tools/test_dashboard_controls_on_board.py`; change
  `tests/tools/test_dashboard_legend.py` and `tests/tools/test_encoding_legends.py`

## WHAT

```python
# dashboard_xml.py
_SHEET_CONTROLS = ("filter", "color-legend", "size-legend", "shape-legend")

def _refuse_off_board(db: etree._Element, sheet: str) -> None:
    """Refuse a legend or filter card of a sheet without a zone among the board's own zones.

    Hidden worksheet zones count; device layouts don't. Stories are boards too.

    Raises:
        ToolFailure: "Worksheet '<sheet>' isn't on '<board>'; place it on the dashboard first."
    """
```

## HOW

- `_refuse_off_board`: `zones = db.find("zones")`; the sheets are `_sheets_in(zones)` (already
  imported from `dashboard_sizing`), or none when `zones` is None.
- `tableau_add_dashboard_filter`: in the worksheet branch, after `attrs` is built (legend or
  filter), call `_refuse_off_board(db, sheet)`. The encoding or filter error comes first; the
  parameter branch is unchanged.
- `_build_layout`: after `_build_zone(...)`, check each new control zone:
  ```
  for zone in ctx.zones.iter("zone"):
      if _zone_kind(zone) in _SHEET_CONTROLS:
          _refuse_off_board(db, zone.get("name", ""))
  ```
  `db.find("zones")` is the new layout: `tableau_build_layout_tree` removes the old zones first.
  This also covers sheets placed later in the tree and in nested containers.

`dashboard_xml.py` has 560 lines; stay at or below 600.

## DATA

No new return values. The refusal is a `ToolFailure` that names the worksheet.

## TESTS

`tests/tools/test_dashboard_controls_on_board.py` (fixtures `run_tool`, `write_twb`, `BASE_TWB`;
in `BASE_TWB`, 'Dash' shows Sheet 1 and not Sheet 2. Check this first; if it doesn't hold, use
the sheet that isn't on 'Dash'):
- Add tool: a color legend of Sheet 2 (give it a color encoding with `tableau_add_encoding`
  first; `BASE_TWB` has none on Sheet 2) is refused with a message naming 'Sheet 2' and "place
  it on the dashboard first"; a filter card of Sheet 2 (give it a worksheet filter first) is
  refused the same way.
- Add tool: Sheet 2 without a color encoding gives the encoding error, not the off-board refusal.
- Add tool: a hidden zone of Sheet 2 on 'Dash' counts (give Sheet 2 a color encoding with
  `tableau_add_encoding` first). The legend is accepted.
- Add tool: an orphan legend already in the file doesn't block a legend of Sheet 1. The setup
  writes the orphan legend zone straight into the XML (for example with `_replace_once` on
  `BASE_TWB`): the tools refuse it once this step is in.
- Add tool on a story: on a storyboard without a worksheet zone for Sheet 2, a color legend
  (give Sheet 2 a color encoding with `tableau_add_encoding` first) and a filter card of
  Sheet 2 are both refused with the same message as on a dashboard.
- Tree: a legend of Sheet 1 before the Sheet 1 node, and one in a nested container, are
  accepted.
- Tree: a color-legend node of Sheet 2 (give it a color encoding first) in a tree without a
  Sheet 2 node is refused with the off-board message.
- Tree: a filter node of Sheet 2 (give it a worksheet filter on that field first, so the filter
  check passes) in a tree without a Sheet 2 node is refused with the off-board message.
- Tree: a filter node on a field the sheet doesn't filter on gives the filter error first.

Change the existing tests:
- `tests/tools/test_dashboard_legend.py`: `test_sheet_not_on_the_dashboard_is_accepted` becomes
  a refusal test (rename it, for example `test_sheet_not_on_the_dashboard_is_refused`).
- `tests/tools/test_encoding_legends.py`: in `test_another_sheets_legend_on_the_same_field_stays`,
  place Sheet 2 on 'Dash' first.
- Any other test that now fails because it places a legend or card without its sheet: put the
  sheet on the dashboard in its setup, and keep what the test checks.

Slow or integration tests: none.
