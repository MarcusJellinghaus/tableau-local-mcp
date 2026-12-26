# Step 4 — `tableau_get_field_dependencies` searches all four action types

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step
> (`pr_info/steps/step_4.md`). Write the tests first and see them fail, then implement.
> Steps 1 to 3 are done; reuse the `four_actions` fixture and the datasource action helper from
> step 2. One commit.

## WHERE

- `src/tableau_local_mcp/tools/field_dependencies.py`
- `tests/tools/test_action_listing.py`

## WHAT

In `tableau_get_field_dependencies`, the action loop becomes
`for action in root.iter(*_ACTION_TAGS):`, with `_ACTION_TAGS` imported from
`tableau_local_mcp.action_xml`.

## HOW

- `root.iter` on purpose, not `_workbook_actions`: actions inside a datasource still count, so
  that a field they use isn't reported as unused. Say so in a short comment.
- Docstring: "dashboard actions" becomes "actions (filter, highlight, URL, go-to-sheet,
  parameter and set actions, also those of a datasource)".

## ALGORITHM

None; the loop body is unchanged.

## DATA

Reply unchanged: the action's caption under `## Referenced in Actions`.

## TESTS

`tests/tools/test_action_listing.py`:

- On `four_actions`, `tableau_get_field_dependencies` for `Region` lists `- **SetP**` under
  `## Referenced in Actions`.
- With the datasource action of step 2 added (`_ds_action`, whose param names
  `[federated.sales].[none:Amount:qk]`), the search for `Amount` lists `- **DsAct**`.
- Only presence is asserted, never absence: the search matches parts of words (#100).

Slow or integration tests: none.
