# Step 3 — `tableau_remove_action` removes all four action types

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step
> (`pr_info/steps/step_3.md`). Write the tests first and see them fail, then implement.
> Steps 1 and 2 are done; reuse the `four_actions` fixture from step 2. One commit.

## WHERE

- `src/tableau_local_mcp/tools/actions.py` (`tableau_remove_action`)
- `tests/tools/test_action_listing.py`

## WHAT

`tableau_remove_action(params: RemoveActionInput) -> str` keeps its signature and replies. Only
its search changes.

## HOW

- Search `_workbook_actions(root)` (already imported in `actions.py`) instead of the loop over
  `[root] + root.findall(".//dashboard")`. The schema has no `<actions>` in a dashboard.
- The "Available" list comes from `_workbook_actions(root)` too, not `.//action`.
- Docstring: "Remove one of the workbook's actions (filter, highlight, URL, go-to-sheet,
  change-parameter or change-set-values) by its name, ignoring case. When several share the
  name, the first one is removed. Actions of a datasource are not touched. Call
  tableau_save_workbook afterwards to persist."

## ALGORITHM

```
actions = _workbook_actions(root)
for action in actions:
    caption = action.get("caption", action.get("name", ""))
    if caption.lower() == params.action_name.lower():
        action.getparent().remove(action); _store_workbook(...); return success
available = [a.get("caption", a.get("name", "?")) for a in actions]
return "Error: Action '…' not found. Available: …"   (wording unchanged)
```

## DATA

Replies unchanged: `Successfully removed action '<caption>'. …`, or
`Error: Action '<name>' not found. Available: <names or (none)>`.

## TESTS

`tests/tools/test_action_listing.py`:

- Parametrised over "Filt", "Go", "SetP" and "SetS" on `four_actions`: the reply starts with
  "Successfully removed"; the action is no longer in the workbook's `<actions>`, the other three
  are; `schema_errors(path) == []`.
- Removing a name that doesn't exist lists the four names after "Available:".
- With the datasource action of step 2 added (`_ds_action`): removing "DsAct" returns the "not found" error,
  "DsAct" is not after "Available:", and the datasource's `<action>` is still there.

Slow or integration tests: none.
