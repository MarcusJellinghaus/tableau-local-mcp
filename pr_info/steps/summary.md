# Summary: Tooltip — refuse a bin, date part, set, group or measure without aggregation; same rule with aggregation off (#251)

## Goal

Tableau draws no chart (red pill, empty sheet) for five field kinds on Tooltip: a bin, a date
part, a set, a group and a measure without aggregation. No notation works, also not on a sheet
with aggregation switched off (Analysis > Aggregate Measures). On such a sheet, a text or date
written as `none:` also empties the chart.

- `tableau_add_encoding` refuses the five kinds on Tooltip, whatever prefix or `aggregation` is
  given, and changes nothing. The message says why and names a way that works, with the
  datatype for `tableau_add_calculated_field`.
- Aggregation off is no exception any more: a text or date becomes `attr:` (or `min:` / `max:`),
  an aggregated calculated field `usr:`, exactly as on any other sheet.
- `tableau_check_workbook` reports the five kinds under the new kind `tooltip-unsupported`
  (hint: `tableau_remove_encoding`, which clears the whole Tooltip shelf), and reports a text or
  date as `none:` on sheets with aggregation off too, under `tooltip-dimension`.

## Architectural / design changes

- **One gate on the tool side.** `tooltip_refs._refusal(info)` sorts a resolved field into one of
  the five kinds, or none. `_tooltip_info` calls it first, before its early return for `attr:`,
  and raises `ToolFailure` with the message. `_tooltip_info` runs before `tableau_add_encoding`
  changes the tree, so a refusal leaves the workbook as it was.
- **Fixed fix texts.** The message pattern is `'<field>' is <kind>, and Tableau draws no chart
  with it on Tooltip. <fix>`. The five fixes live in one dict. They use the issue's examples
  with the field's caption, not a function picked per date part; a bin's formula is built
  from its own source field and size. Datatypes are named because `tableau_add_calculated_field` defaults to `real`.
- **No aggregation-off branch.** `_aggregation_off` and the `view` parameter of `_tooltip_info`
  are removed. The check stops skipping sheets with aggregation off.
- **One sorting loop on the check side.** `_tooltip_dimensions` becomes `_tooltip_problems`. For
  each Tooltip field it gives `(kind, message)`: `tooltip-unsupported` for a bin, set, date part,
  measure with derivation `None` or a direct group `[Group]`; `tooltip-dimension` for a non-bin
  dimension with derivation `None`. A group used through a column instance is skipped, because
  `group-form` already reports it. `checks/` can't import `tooltip_refs.py`, so the check keeps
  its own list of the ten date-part derivations.
- **Hint.** `HINTS["tooltip-unsupported"]` points to `tableau_remove_encoding`. The hint tests
  run the hinted tool and expect the finding to be gone, and no other tool takes these fields
  off Tooltip.
- **Unchanged:** `tableau_set_tooltip`, and a field of the five kinds already on Tooltip (the
  check reports it, the tool doesn't repair it).

## Files

Modified:

- `src/tableau_local_mcp/tooltip_refs.py`: `_refusal`, `_REFUSALS`, `_DATE_PARTS`; remove
  `_aggregation_off`; `_tooltip_info(info, ds_name, aggregation)`
- `src/tableau_local_mcp/tools/encodings.py`: the call of `_tooltip_info`, the `Raises` docstring,
  the `aggregation` description
- `src/tableau_local_mcp/checks/references.py`: `_tooltip_problems`, `_is_bin`, `_DATE_PARTS`;
  `tooltip_findings` without the aggregation-off skip
- `src/tableau_local_mcp/checks/report.py`: `HINTS["tooltip-unsupported"]`
- `tests/description_snapshot.json`: `AddEncodingInput.aggregation`
- `tests/tools/test_tooltip_dimensions.py`: aggregation-off tests
- `tests/checks/test_tooltip_check.py`: aggregation-off test, measure case, new-kind cases
- `tests/checks/test_check_hints.py`: `test_tooltip_unsupported`
- `docs/architecture/architecture.md`: the `tooltip_refs.py` and `checks/references.py` passages
- `tests/LLM_TEST_PLAN.md`: LOOK-11 and the coverage row of encodings

Created:

- `tests/tools/test_tooltip_refusals.py`

## Steps

1. `step_1.md`: `tableau_add_encoding` refuses the five kinds on Tooltip
2. `step_2.md`: aggregation off is no exception, in the tool and the check
3. `step_3.md`: the check reports the five kinds as `tooltip-unsupported`
