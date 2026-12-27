# Step 3: pair tests

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) only.
Create `tests/schema_cases/test_pair_cases.py` with the pair lists `SUCCEEDS` and `REFUSED` as
`Case` objects and one parametrised test that runs each pair and asserts that the checker finds
nothing in the workbook in memory. No production code changes. Finish with one commit: tests and
checks passing.

## WHERE

- `tests/schema_cases/test_pair_cases.py` (new)
- `docs/architecture/architecture.md` (one sentence added to the rule changed in step 1)

## WHAT

```python
"""Pairs of changing calls with a reason: the workbook has no checker finding afterwards.

A pair is a Case: setup holds the earlier calls, the case's call is the last one. The list
it is in says whether the last call succeeds or is refused.
"""

SUCCEEDS: list[Case] = [...]  # 5 pairs
REFUSED: list[Case] = [...]   # 5 pairs, the last call raises ToolFailure

@pytest.mark.parametrize(
    ("case", "refused"),
    [*(pytest.param(c, False, id=c.id) for c in SUCCEEDS),
     *(pytest.param(c, True, id=c.id) for c in REFUSED)],
)
def test_pair_leaves_no_findings(case: Case, refused: bool, tmp_path: Path) -> None: ...
```

Imports: `ToolFailure` from `mcp_coder_utils.tool_wrapper`; `Case`, `run_call`, `start_case`
from `schema_cases.schema_case`; `_FILTER_ACTION`, `_SHEET_2_ON_DASH` from
`schema_cases.cases_dashboards`; `check_root` from `tableau_local_mcp.checks.run`; `state`;
`_check_path`; the tool modules `actions, calc_fields, dashboard_layout, dashboards, encodings,
filters_worksheet, parameters, sets, worksheets_create, worksheets_manage`.

## The pairs

All start from `BASE_TWB` (no `prepare`). Calls as `(tool, model, args)`; the last call is the
case's own `tool`, `model`, `args`.

SUCCEEDS:
1. `filter-card-remove_filter`: setup worksheet filter (Sheet 1, Region, values `["East"]`),
   `tableau_add_dashboard_filter` (Dash, Sheet 1, Region); last `tableau_remove_worksheet_filter`
   (Sheet 1, Region). `xpath="/workbook[not(//zone[@type-v2='filter'])]"`: the checker can't see
   a filter zone without its filter.
2. `rename_worksheet-remove_worksheet`: setup `tableau_rename_worksheet` Sheet 1 -> "Main"; last
   `tableau_remove_worksheet` "Main" (it is on Dash).
3. `rename_worksheet-remove_worksheet-action`: as 2, setup starts with `_SHEET_2_ON_DASH`,
   `_FILTER_ACTION` (source Sheet 1).
4. `rename_dashboard-remove_dashboard`: setup `tableau_rename_dashboard` Dash -> "Board"; last
   `tableau_remove_dashboard` "Board".
5. `rename_dashboard-remove_dashboard-action`: as 4, setup starts with `_SHEET_2_ON_DASH`,
   `_FILTER_ACTION`.

No plain "add, then remove" pair: the existing `CASES` (`remove_action-*`,
`remove_worksheet_filter-*`, `remove_sort-*`) already run an add in their setup and the remove as
their call, and step 1 makes the checker judge them.

REFUSED:
1. `create_worksheet-create_dashboard_same_name`: setup `tableau_create_worksheet`
   `{"worksheet_name": "Overview", "rows": ["Region"]}`; last `tableau_create_dashboard`
   `{"dashboard_name": "overview"}`.
2. `create_dashboard-create_worksheet_same_name`: setup `tableau_create_dashboard`
   `{"dashboard_name": "Overview"}`; last `tableau_create_worksheet`
   `{"worksheet_name": "Overview", "rows": ["Region"]}`.
3. `calculated_field-on_color-remove`: setup `tableau_add_calculated_field`
   `{"field_name": "Double", "formula": "[Amount] * 2"}`, `tableau_add_encoding`
   `{"worksheet_name": "Sheet 2", "encoding_type": "color", "field_name": "Double"}`; last
   `tableau_remove_calculated_field` `{"field_name": "Double"}`.
4. `parameter-in_formula-remove`: setup `tableau_add_parameter`
   `{"param_name": "Limit", "datatype": "integer", "current_value": "5"}` (becomes
   `[Parameter 2]`), `tableau_add_calculated_field`
   `{"field_name": "Scaled", "formula": "[Amount] * [Parameters].[Parameter 2]"}`; last
   `tableau_remove_parameter` `{"param_name": "Limit"}`.
5. `set-in_formula-remove`: setup `tableau_add_set`
   `{"set_name": "S", "field_name": "Region", "members": ["East"]}`,
   `tableau_add_calculated_field`
   `{"field_name": "In S", "formula": "IF [S] THEN 1 ELSE 0 END"}`; last `tableau_remove_set`
   `{"set_name": "S"}`. A set is used only through a formula: `tableau_add_encoding` and
   `tableau_modify_worksheet` refuse a set.

Give a module-level name to a call that two pairs share; keep the rest inline.

## HOW

`start_case` writes `BASE_TWB` and runs the setup (each setup call must succeed; a failure
raises). `run_call` runs the last call.

## ALGORITHM

```
path = tmp_path / "pair.twb"; filepath = start_case(case, path)
if refused: with pytest.raises(ToolFailure): run_call(case.tool, case.model, {**filepath, **case.args})
else: run_call(case.tool, case.model, {**filepath, **case.args})
tree = state.context.workbooks[_check_path(str(path))]
assert [f.text for f in check_root(tree.getroot())] == []
if case.xpath: assert tree.xpath(case.xpath), case.xpath
```

## DATA

`check_root` -> `list[Finding]`; an empty list covers problems and warnings. `BASE_TWB` itself
has no findings, so no before/after comparison is needed.

## Docs

`docs/architecture/architecture.md`, the rule changed in step 1: add that sequences of calls
with a reason are in `tests/schema_cases/test_pair_cases.py`, not in `CASES`.

## TESTS

- New: `tests/schema_cases/test_pair_cases.py` (10 parametrised runs).
- Slow or integration tests: none.
- Precondition: every pair passes (measured on `main` 2f262b3). If a setup call fails or a last
  call does not end as its list states, fix the pair's arguments; if the workbook has a finding
  after a correct pair, write one line to `pr_info/.blocked.txt` naming the pair id and the
  finding, and stop.
