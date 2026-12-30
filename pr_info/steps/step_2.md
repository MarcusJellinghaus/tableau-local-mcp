# Step 2: Aggregation off is no exception, in the tool and the check

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) of
> issue #251. Step 1 is done. Change the tests first, then the code, then run the project's
> checks. Make exactly one commit for this step.

## WHERE

- `src/tableau_local_mcp/tooltip_refs.py`
- `src/tableau_local_mcp/tools/encodings.py`
- `src/tableau_local_mcp/checks/references.py`
- `tests/tools/test_tooltip_dimensions.py`
- `tests/checks/test_tooltip_check.py`
- `docs/architecture/architecture.md`

## WHAT

- `tooltip_refs.py`: remove `_aggregation_off`. New signature
  `_tooltip_info(info: dict[str, Any], ds_name: str, aggregation: str | None) -> tuple[dict[str, Any], list[str]]`.
  Drop `or _aggregation_off(view)` from the condition. In the docstrings of the module and
  `_tooltip_info`, drop every mention of aggregation switched off.
- `encodings.py`: `info, tip_notes = _tooltip_info(info, ds_name, agg)`.
- `checks/references.py`, `tooltip_findings`: drop the skip of sheets whose
  `table/view/aggregation` is `false` / `0`, and that sentence of the docstring.

## HOW

No new imports. `view` stays in `tableau_add_encoding`, which uses it elsewhere.

## ALGORITHM

```
_tooltip_info: refusal (step 1) -> typed attr -> not a dimension or not none: keep
             -> aggregated formula: usr -> min/max: as asked -> else attr
tooltip_findings: every worksheet, no aggregation test
```

## DATA

Unchanged return values. On a sheet with aggregation off, the tool writes what it writes on
any other sheet, and its `none:` on Tooltip and in the custom tooltip text is replaced as there.

## TESTS

`tests/tools/test_tooltip_dimensions.py`:

- Give `_aggregation_off(value, base=BASE_TWB)` a `base` parameter.
- `test_aggregation_off_keeps_none` becomes `test_aggregation_off_writes_aggregated`,
  parametrized over `value` (`false`, `0`) and three cases:
  - `Region` gives `attr:Region:nk` with the ATTR note
  - `Order Date` gives `attr:Order Date:ok`
  - `Band` on `_aggregation_off(value, base=_WITH_CALC_DIMENSION)` gives `usr:Calculation_9:nk`
- `test_aggregation_off_replaces_nothing` becomes `test_aggregation_off_replaces_none`: reply
  `Replaced tooltip attr:Region:nk on 'Sheet 2'. {_ATTR_NOTE}`, columns `[_ATTR_REGION]`, runs
  `[f"<{_ATTR_REGION}>"]`.
- Module docstring: drop "and sheets with aggregation switched off".

`tests/checks/test_tooltip_check.py`:

- `test_sheet_with_aggregation_off_is_not_reported` becomes
  `test_sheet_with_aggregation_off_is_reported`: the same finding text as
  `test_dimension_on_tooltip_is_reported`.

Slow or integration tests: none.

## Docs

`architecture.md`:

- In the `tooltip_refs.py` passage, drop "a sheet with aggregation switched off keeps `none:`".
- In the `tooltip_findings` passage, drop "sheets with aggregation switched off are skipped".
