# Step 15: `tableau_list_actions`: one line per action

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_15.md`). Implement
> step 15 only:
> 1. Write the tests.
> 2. Rewrite `tableau_list_actions` to one line per action that keeps everything shown
>    today, with the stopping point without a hint.
> 3. Update the old Markdown tests, the docstring and `README.md`, and add a row to
>    `tests/tools/test_reply_sizes.py`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/actions.py` (502 lines; must stay below 600)
- Modified: `tests/tools/test_sheet_lists_compact.py`
- Modified: `tests/tools/test_actions.py`, `tests/tools/test_action_listing.py`,
  `tests/tools/test_action_refs.py` and others asserting `# Actions in`, `**Type:**` or
  `**Total actions:**`; `tests/tools/test_reply_sizes.py`; `README.md`

## WHAT

```python
def _action_line(desc: dict[str, Any], clearing: str) -> str: ...
```
`desc` is `_describe_action(root, action)`, unchanged; `type_map`, `act_map` and the
clearing map stay.

## HOW

Import `_fit` and `_quoted` from `reply_stop`. The action caption stays the identifier
for `tableau_remove_action`. Every name joined into a list (sources, targets, the field
names of the mappings) goes through `_quoted`, so a name holding a comma stands in
quotes.

## ALGORITHM

```
actions = _workbook_actions(root); none -> "No actions found in this workbook."
parts per action: type, activation; sources → targets; "<label> <value>" per detail;
    "fields a → b, c → d"; "url <url>"; "clearing <text>"   (empty parts left out, joined with "; ")
return _fit([f"{name}: {parts}" ...], head=f"{len(actions)} actions")
```

## DATA

`Filter Sales: Filter, On Select; Sheet 1 → Sheet 2, Sheet 3; fields Region → Region;
clearing Keep selection`. An action without a name is shown as `Action <i>`, as today.
A target sheet named `Sales, net` reads `Sheet 1 → "Sales, net", Sheet 3`.

## TESTS

In `tests/tools/test_sheet_lists_compact.py`:
- one line per action, with everything shown today (type, activation, sources, targets,
  details, field mappings, URL, clearing);
- the action caption shown before the `:` is accepted by `tableau_remove_action`: passing
  it removes that action;
- a source or target sheet whose name holds a comma (`Sales, net`) is shown in double
  quotes;
- above the stopping point (many actions): `N of M shown` with no hint.

Add the `tableau_list_actions` row to `tests/tools/test_reply_sizes.py`.

Slow or integration tests: none.
