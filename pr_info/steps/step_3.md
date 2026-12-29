# Step 3: removing a field a legend shows, and the legend field check

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) of issue
#236 with TDD: write the tests first, then the code, then make all checks pass. One commit.
Steps 1 and 2 are done.

## WHERE

- `src/tableau_local_mcp/field_reading.py` (`_ZONES`)
- `src/tableau_local_mcp/field_removal.py` (`_CHANGEABLE`, `_refusal`)
- `src/tableau_local_mcp/checks/structure.py` (`zone_findings`)
- `src/tableau_local_mcp/field_uses.py` is NOT changed (591 lines)

## WHAT

- `_ZONES` gets `"color": "color legend"`, `"size": "size legend"`, `"shape": "shape legend"`.
  `field_uses._place` already reads `_ZONES` and adds ` in the phone layout` for device layouts.
- `_CHANGEABLE`: the dashboard places become
  `("filter card", "parameter control", "text", "color legend", "size legend", "shape legend")`.
  Device-layout and story places stay unchangeable, as for filter cards.
- `_refusal`: when a changeable use's place ends in `legend`, add the sentence
  `Remove a legend with tableau_modify_dashboard and remove_zone_id.` to `notes`. It names no
  field type, so it fits the calculated field, set and parameter remove tools.
- `zone_findings`: `elif kind in {"filter", "paramctrl", "color", "size", "shape"}:`.
  Don't add a check for a leftover legend whose field is still declared (out of scope).

## HOW

No new imports. Update the docstrings that list the changeable places or the checked zone kinds.

## ALGORITHM

```
legend = any(u.place.endswith("legend") for u in changeable)
if legend: notes.append("Remove a legend with tableau_modify_dashboard and remove_zone_id.")
```

## DATA

Refusal, for example:
`Can't remove 'Ratio': first remove it from sheet 'Sheet 1' (color) and dashboard 'D' (color legend). Removing the sheet also works. Remove a legend with tableau_modify_dashboard and remove_zone_id.`

## TESTS

Write first:

- `tests/test_field_removal_refusal.py`: a calculated field on a sheet's colour with its legend on
  a dashboard → the message names `dashboard 'D' (color legend)` and the sentence, and no longer
  says "no tool can change it" for it; the legend only in a phone layout → "no tool can change it",
  as for a filter card there; the legend only in a story → "no tool can change it", as for a
  filter card there; no legend → no sentence
- new `tests/checks/test_check_legends.py`: a legend zone whose `param` names an undeclared field
  gives a `zone` problem `zone N (color): …`; a legend placed by `tableau_add_dashboard_filter`
  gives none; a Measure Names legend gives none
- `tests/tools/test_dashboard_own_height.py`: `_legend` puts a field on the sheet's encoding of
  that kind with `tableau_add_encoding` and returns its `column` as `param`, so the test still
  expects no findings
- run the whole test suite: any other test whose legend zone now gets a finding or whose field-use
  place changes from `other: zone` gets a real `param` or the new place; regenerate
  `tests/reply_snapshot.json` if a reply changes

Slow or integration tests: none.
