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
- A datasource action with a tag other than `action`: after `_ds_action`, insert into the same
  datasource `<actions>` (`_insert_in_order(ds_actions, "edit-parameter-action",
  _ACTIONS_ORDER)`) an `edit-parameter-action` caption "DsParam", `name="[Action8_DS]"`, with
  `<activation type="on-select"/>` and `<params><param name="source-field"
  value="[federated.sales].[none:Amount:qk]"/></params>`. The search for `Amount` lists
  `- **DsParam**`. Today's `.//action` misses this tag, so the test fails before the change and
  shows that `root.iter(*_ACTION_TAGS)` covers datasource actions of every type.
- Only presence is asserted, never absence: the search matches parts of words (#100).

Slow or integration tests: none.
