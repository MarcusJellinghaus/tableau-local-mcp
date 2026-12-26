# Step 20: parameters

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 20 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/parameters.py` (`tableau_add_parameter`,
  `tableau_modify_parameter`)
- Tests: `tests/schema_cases/cases_datasource.py`, `tests/tools/test_parameters.py` (new)

## WHAT

- `domain_type='all'` is written as `param-domain-type='any'` (input value unchanged).
- The new column goes in with `_insert_in_ds_order(params_ds, "column")`, so it precedes
  `<folders-common>` / `<folders-parameters>`.
- `tableau_modify_parameter`:
  - `new_allowed_values` on a range parameter: remove `<range>`, write `<members>`, set
    `param-domain-type='list'`.
  - `new_min` / `new_max` / `new_step` on a list parameter: remove `<members>`, write
    `<range>`, set `param-domain-type='range'`.
  - Both kinds in one call → `Error: Give either list values or range bounds, not both.`

## HOW

- `_DOMAIN = {"range": "range", "list": "list", "all": "any"}`.
- `domain_type` description: `'all'` for any value.

## ALGORITHM (modify)

```
if allowed and (min or max or step): return error
if min/max/step: drop col.find("members"); rng = col.find("range") or SubElement(col, "range"); set …; domain "range"
if allowed: drop col.find("range"); replace members; domain "list"
```

## DATA

Replies as today.

## Size

`parameters.py` (518 lines) is at risk (summary, "600-line limit"). If the step would push it
past 600, `tableau_modify_parameter` with its input model and private helpers moves to a new
`tools/parameters_modify.py` (registered in `server.py`), and the step says so.

## TESTS

- Cases: add with `domain_type='all'` (xpath `@param-domain-type='any'`); add when the
  Parameters datasource has `<folders-common>` (`prepare`); modify range → list; modify
  list → range (setup: a list parameter); modify value.
- `test_parameters.py`: after range → list the column holds no `<range>` (the schema doesn't
  check this) and vice versa; both kinds at once → `Error`.
- `tests/test_round_trips.py` case `parameter` still passes.
- Slow / integration tests: none.
