# Step 7: renaming and removing a worksheet updates its actions

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement Step 7 only. Steps 1–6 are done.
Tests first (they must fail before the change), then the code, then all project checks pass.
One commit.

## Goal

- `tableau_rename_worksheet` updates every action reference to the worksheet in all four action
  types: source `worksheet`, `<exclude-sheet>`, items of the `exclude` param, the `target` param
  (skipping `tsc:tsl-navigate`) and old `<target>` elements. Renaming to a name with a comma that
  would have to go into an `exclude` param is an error, checked before the tree changes. The
  not-found reply starts with `Error`.
- `tableau_remove_worksheet` drops the name from `<exclude-sheet>` and `exclude`, then removes every
  action left with no source sheet or no target sheet, and counts it in the existing action count.

## WHERE

- `src/tableau_local_mcp/action_xml.py`: `_check_sheet_rename`, `_rename_sheet_refs`,
  `_remove_sheet_refs`.
- `src/tableau_local_mcp/tools/worksheets_manage.py`: both tools call the helpers.
- `tests/tools/test_action_refs.py`.

## WHAT

```python
def _check_sheet_rename(root: etree._Element, old: str, new: str) -> None:
    """Raise ValueError when new contains a comma and old is an item of any exclude param."""

def _rename_sheet_refs(root: etree._Element, old: str, new: str) -> int:
    """Rename the worksheet in all _workbook_actions(root); return the number of changed references."""

def _remove_sheet_refs(root: etree._Element, name: str,
                       before: dict[etree._Element, tuple[list[str] | None, list[str] | None]]
                       ) -> int:
    """Drop the removed worksheet from exclude-sheet and exclude, then remove actions whose source
    or target sheets were non-empty in `before` and are empty now; return how many were removed."""
```

## HOW

- `tableau_rename_worksheet`: call `_check_sheet_rename` before `target_ws.set("name", …)`
  (`ValueError` → `f"Error: {e}"`); replace its `.//action` loop with
  `ref_count += _rename_sheet_refs(root, old_name, new_name)`; not-found reply → `Error: …`.
- `tableau_remove_worksheet`: before step "1. Remove the worksheet element itself", take
  `before = {a: _action_sheets(root, a) for a in _workbook_actions(root)}`; replace step
  "5. Clean up actions" with `action_count = _remove_sheet_refs(root, params.worksheet_name, before)`.
  It runs after the worksheet element and its zones are removed, so `_action_sheets` (Step 5) no
  longer sees the sheet.
- Removing the last item of `exclude` removes the param.

## ALGORITHM (`_remove_sheet_refs`)

The caller computes `before = {a: _action_sheets(root, a) for a in _workbook_actions(root)}`
before it removes the worksheet element and its zones, and passes it in. The dict is keyed by the
element itself, not `id()`: it keeps the lxml proxies alive, so the same node yields the same key.

```
for action in _workbook_actions(root):
    remove <exclude-sheet name=name> children of the source
    exclude param (_exclude_items): items without name -> _join_exclude(items), or remove the param
      if none are left
    old_src, old_tgt = before[action]; sources, targets = _action_sheets(root, action)
    if (old_src and sources == []) or (old_tgt and targets == []): remove the action; n += 1
return n
```

Only an action that referenced the removed sheet (a side non-empty before the removal and empty
after) is removed; an action whose side was already empty is left alone. A `nav-action` whose
`target` param names an existing dashboard has that dashboard as its target (`_action_sheets`,
Step 5), so its target side stays non-empty while the dashboard exists, even when the dashboard
has no worksheet zones or loses its last worksheet; only a missing target sheet or dashboard
removes it. `None` means the side isn't expressed in sheets
(URL actions have no targets, edit-parameter actions no target param) and never removes an action.
The rule covers: the source worksheet was the removed sheet, the `target` param named it, a
dashboard source whose other sheets are all in `exclude-sheet`, and an `exclude` that covers all
remaining sheets.

`exclude` items are read and rewritten where `_exclude_items` (Step 5) finds them: `command/param`
for `<action>`, `params/param` for `nav-action`, `edit-group-action` and `edit-parameter-action`.
Rename (`_rename_sheet_refs`) and `_check_sheet_rename` use the same places.

## DATA

Helpers return `int`; reply formats unchanged apart from the counts.

## TESTS

`tests/tools/test_action_refs.py` (parametrized over the four action types where the case applies):

- rename: source `worksheet`, `<exclude-sheet>`, `exclude` item, `target` param of `<action>` and
  `nav-action` follow the new name; `schema_errors == []`; listing shows the new name as source,
  not as a new source.
- rename to `A,B` while the sheet is in an `exclude` param → `Error`, cached tree unchanged; the
  same rename without such an `exclude` succeeds.
- rename of an unknown worksheet: reply starts with `Error`.
- old-form `tsc:tsl-navigate` with `target=new`: renaming a worksheet `new` leaves it unchanged.
- remove: action with that source worksheet removed (all four types); `nav-action` whose `target`
  param names it removed; `<exclude-sheet>` and `exclude` item dropped from surviving actions;
  dashboard source whose other sheets are all excluded removed; `exclude` covering all remaining
  sheets removed; URL action from another sheet survives; reply count includes all removed
  actions; `schema_errors == []`.
- remove an unrelated worksheet: a hand-written `nav-action` from `Sheet 1` whose `target` param
  names a dashboard with no worksheet zones survives and is not counted.
- remove the only worksheet of dashboard `D2`: a hand-written `nav-action` from `Sheet 1` whose
  `target` param names `D2` survives, and the reply does not count it as a removed action.
- rename and remove of `exclude` items for `nav-action`, `edit-group-action` and
  `edit-parameter-action` work in `params/param`, not only in `command/param`.

Existing tests (e.g. `tests/test_name_lookups.py`, `tests/tools/test_filters_worksheet.py`) keep
passing.

Slow or integration tests: none.
