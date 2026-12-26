# Step 6: renaming and removing a dashboard updates its actions

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement Step 6 only. Steps 1–5 are done.
Tests first (they must fail before the change), then the code, then all project checks pass.
One commit.

## Goal

- `tableau_rename_dashboard` updates every action reference to the dashboard: the source of all four
  action types, the `target` param (skipping `tsc:tsl-navigate`, whose value `new` could be a
  dashboard name), and the dashboard part of a `tsl:` link expression.
- `tableau_remove_dashboard` removes every action that uses the dashboard in any of these places and
  reports the number, as `tableau_remove_worksheet` does.

## WHERE

- `src/tableau_local_mcp/action_xml.py`: `_name_refs`, `_link_dashboard`,
  `_rename_dashboard_refs`, `_remove_dashboard_actions`.
- `src/tableau_local_mcp/tools/dashboards.py`: both tools call the helpers.
- Create `tests/tools/test_action_refs.py`.

## WHAT

```python
def _name_refs(action: etree._Element, kind: str) -> list[tuple[etree._Element, str]]:
    """(element, attribute) pairs holding one name of `kind` ("worksheet" or "dashboard"):
    source@worksheet and exclude-sheet@name (worksheet), source@dashboard (dashboard),
    <target>@worksheet/@dashboard by kind, and value of every _target_params(action) (both kinds)."""

def _link_dashboard(action: etree._Element) -> str | None:
    """Decoded dashboard name between "tsl:" and "?" of the action's link, else None."""

def _rename_dashboard_refs(root: etree._Element, old: str, new: str) -> int:
    """Rename old to new in all _workbook_actions(root); return the number of changed references."""

def _remove_dashboard_actions(root: etree._Element, name: str) -> int:
    """Remove each _workbook_actions(root) action that names the dashboard; return how many."""
```

## HOW

- `tableau_rename_dashboard`: replace its `.//action` loop with
  `updated += _rename_dashboard_refs(root, params.old_name, params.new_name)`.
- `tableau_remove_dashboard`: after removing the dashboard and its window,
  `count = _remove_dashboard_actions(root, name)`; the reply adds `**Removed N action(s).**` when
  N > 0.
- A link is renamed as `"tsl:" + quote(new, safe="") + expr[expr.index("?"):]`.
- `_target_params` (Step 5) does the `tsc:tsl-navigate` skip, so both helpers get it.

## ALGORITHM

```
rename: for action in _workbook_actions(root):
    for elem, attr in _name_refs(action, "dashboard"): if elem.get(attr) == old: elem.set(attr, new); n += 1
    if _link_dashboard(action) == old: rewrite the link expression; n += 1
remove: for action in _workbook_actions(root):
    if any(elem.get(attr) == name for elem, attr in _name_refs(action, "dashboard")) or _link_dashboard(action) == name:
        action.getparent().remove(action); n += 1
```

## DATA

Both helpers return an `int`. An empty `<actions/>` left behind is valid and stays.

## TESTS

Create `tests/tools/test_action_refs.py` (`action_workbook` fixture; hand-written actions are inserted
into the cached tree). Parametrize over `action`, `nav-action`, `edit-group-action`,
`edit-parameter-action` where the case applies:

- rename: source `dashboard` follows; `target` param of `<action>` and `nav-action` follows;
  `tsl:` link of a field-mapping action follows (`My Dash` → `tsl:My%20Dash?`), rest of the
  expression unchanged; `schema_errors == []`.
- rename to `new` or from a dashboard named `new`: an old-form `tsc:tsl-navigate` action's
  `target=new` stays unchanged.
- remove: an action whose source is the dashboard is removed (all four types); an action whose only
  reference is the `target` param is removed; the reply reports the count; a navigate action with
  `target=new` survives removing a dashboard named `new`; `schema_errors == []`.
- actions inside a datasource's own `<actions>` are untouched.

Existing tests in `tests/tools/test_dashboards.py` keep passing.

Slow or integration tests: none.
