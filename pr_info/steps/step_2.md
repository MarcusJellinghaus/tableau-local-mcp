# Step 2 — Change-parameter action

## LLM prompt

> Read `pr_info/steps/summary.md`, `pr_info/steps/step_2.md` and issue #266. Implement step 2
> only, tests first. It builds on step 1. Keep the project's checks passing.

## WHERE

- New: `src/tableau_local_mcp/parameter_action.py`
- `tools/actions.py`, `action_describe.py`
- `.importlinter` (same layer as `field_removal`), `docs/architecture/architecture.md`

## WHAT

- `parameter_action.py`:
  - `_ParameterSource` (frozen dataclass): `source_field`, `target_parameter`, `agg_type`,
    `clear_value: str | None`
  - `_parameter_source(root, sources: list[str], parameter_name: str, field_name: str,
    aggregation: str | None) -> _ParameterSource` — all checks, changes nothing
  - `_write_parameter_action(action, spec) -> None`
- `tools/actions.py`: `action_type` accepts `change-parameter`; new inputs `parameter_name`,
  `field_name`, `aggregation` (all `str | None`).

## HOW

- `_check_unused_inputs`: change-parameter needs `parameter_name` and `field_name`, refuses
  `target_worksheets`, `target_sheet_name`, `field_mappings`, `url`, `highlight_fields`;
  other types refuse the three new inputs.
- Reuse `_parameter_column`, `_side_datasource`, `_resolve_sheet_field`,
  `field_uses._measure_values`, `field_reading._chains`, `_new_action(...,
  tag="edit-parameter-action")`, `_add_source`, `_add_params`.
- Manifest: `ParameterAction`, `ParameterActionClearSelection`.
- Client-facing text of `add_action`: the docstring's list of action types and the
  `action_type` field description name `change-parameter`. The docstring rule on sources and
  targets stays true: this type has sources on the dashboard and no target sheet.
- Sets are refused, as `_mapping_pairs` does.
- `action_describe`: add detail `Aggregation <word>` from `agg-type`, in the tool's words
  (`attr`→`none`, `average`→`avg`, `count-d`→`countd`). Docstring: `source-field` and
  `target-parameter` are verified.
- `tools/actions.py` must stay ≤600 lines. If it doesn't, move `_mapping_pairs` and
  `_highlight_captions` into a new core module `action_fields.py`.

## ALGORITHM

```
info = resolve field_name in the sources' datasource
per source sheet: refs on rows, cols, pane encodings + _measure_values
    keep those whose column-instance (or direct name) is info's column
    if info["explicit"]: keep only info["qualified_ref"]
refuse, naming sheets: any sheet with none; not exactly one ref common to all
refuse date part
refuse a given aggregation other than none on an aggregated calculated field
agg = given word, else from the instance's derivation
check result kind of (agg, column datatype) against the parameter's datatype
```

## DATA

- Word → `agg-type`: `sum`, `avg`→`average`, `min`, `max`, `count`, `countd`→`count-d`,
  `median`, `none`→`attr`. Unknown word → refused.
- Derivation → default: Sum, Avg, Min, Max, Count, CountD, Median as above; None, User,
  Attribute and date truncations (`…-Trunc`) → `attr`; Year, Quarter, Month, Week, Day → refused.
- Kinds: integer/real = number, string = text, boolean, date/datetime = date. Result:
  count/countd → number; sum/avg/median need a number column; min/max/attr keep the column's
  kind. Result kind must equal the parameter's.
- `source_field` = the sheet's ref, e.g. `[federated.x].[sum:Amount:qk]`;
  `target_parameter` = `[Parameters].<column name>`.
- `clear-option type='do-nothing'`: value `s:LROOT:` for text, `r:::1` for number, no value
  attribute for boolean and date.
- Element order and notation: the issue's XML.

## TESTS

- `tests/tools/test_action_parameter.py`: create, list, remove; aggregation left out and
  given; Measure Values source; every refusal (unknown parameter or field, set, date part,
  field missing on one sheet or only in a filter, differing forms, type mismatch incl. text
  field into number parameter without count, `sum` on an aggregated calculated field with a
  number parameter, each unused/missing input) leaves the workbook
  unchanged; field rename keeps the action valid; `remove_parameter` and removing a used
  calculated field are refused.
- `tests/schema_cases/cases_dashboards.py`, `reply_cases_dashboards.py` + snapshots.
- Slow or integration tests: none.
