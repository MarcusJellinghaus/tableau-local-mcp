# Step 4: The check reports a legend or filter card whose sheet isn't on the dashboard

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step only (`pr_info/steps/step_4.md`).
Write the tests first, then the change. One commit: tests and implementation, with all checks
passing.

## WHERE

- `src/tableau_local_mcp/checks/structure.py`, function `zone_findings`
- Tests: new `tests/checks/test_check_off_board.py`

## WHAT

`zone_findings(root, fields) -> list[Finding]` keeps its signature. For the dashboard's own
`<zones>` only, it adds one message per off-board control, with `Finding("problem", "zone", owner, message)`.
Kind `zone` has no hint in `checks/report.HINTS`, so the advice goes into the message.
`checks/` still imports nothing else from the package.

## ALGORITHM

```
on_board = {z.get("name") for z in own_zones.iter("zone")
            if z.get("name") and z.get("type-v2") in (None, "visual")}   # hidden zones count
for zone in own zones:
    if kind in {"filter", "color", "size", "shape"} and name in sheets and name not in on_board:
        messages.append(f"{at} ({kind}): sheet {name!r} isn't on the dashboard, so Tableau"
                        " doesn't show it; place the sheet on the dashboard or remove the zone")
```

The test is separate from the field check (not part of its `elif`), so one zone can report
both. An unknown sheet stays reported by the existing message only. Device layouts are skipped.

## DATA

A list of `Finding`s as before, with the new messages in zone order.

## TESTS

`tests/checks/test_check_off_board.py` (build the XML from `BASE_TWB`, as
`tests/checks/test_check_legends.py` does):
- A color legend and a filter card of Sheet 2, which isn't on 'Dash', give one problem each,
  owner `dashboard 'Dash'`, starting with `zone <id> (color): ` and `zone <id> (filter): `.
- A legend of Sheet 1, which is on 'Dash', gives no finding.
- A hidden zone of Sheet 2 counts: no finding.
- An off-board legend in the board's `devicelayouts` gives no finding.

If existing check tests or sample expectations (`tests/check_samples.py`) fail because a sample
holds such a zone, update their expected findings.

Slow or integration tests: none.
