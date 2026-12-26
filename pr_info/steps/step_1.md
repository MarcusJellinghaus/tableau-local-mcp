# Step 1: `action_xml.py` and one builder for filter and highlight actions

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement Step 1 only. Tests first (they must fail
before the change), then the code, then all project checks pass. One commit.

## Goal

`tableau_add_action` writes schema-valid filter and highlight actions, checks every input before it
changes the tree, and starts every error reply with `Error`. Shared code moves into the new core
module `action_xml.py`. URL actions keep today's `<command>` form until Step 2; field mappings are
an error on highlight and keep today's `field-captions` behaviour on filter until Step 3.

## WHERE

- Create `src/tableau_local_mcp/action_xml.py`.
- `src/tableau_local_mcp/xml_helpers.py`: add `_ACTIONS_ORDER`; move `_COMMAND_TYPES` and
  `_action_info` (unchanged) to `action_xml.py`.
- `src/tableau_local_mcp/tools/actions.py`: `tableau_add_action`, `tableau_remove_action` (not-found
  reply gets the `Error` prefix), imports.
- `src/tableau_local_mcp/tools/analysis_visuals.py`: import `_action_info` from `action_xml`.
- `.importlinter`: layer line becomes `workbook_io | dashboard_xml | action_xml`.
- `docs/architecture/architecture.md`: bullet for `action_xml.py`; import rule `action_xml` →
  `xml_helpers`.
- `tests/tools/conftest.py`: fixture `action_workbook`.
- `tests/tools/test_actions.py`: new tests.

## WHAT

In `xml_helpers.py`:

```python
# Child order of <actions>, from ActionList-ActionList-CT in twb_2026.3.0.xsd
_ACTIONS_ORDER = ["action", "datasources", "datasource-dependencies",
                  "nav-action", "edit-group-action", "edit-parameter-action"]
```

In `action_xml.py`:

```python
_ACTION_TAGS = ("action", "nav-action", "edit-group-action", "edit-parameter-action")
_ACTIVATION_TYPES = {"on-select": "on-select", "on-hover": "on-hover", "on-menu": "explicit"}

def _workbook_actions(root: etree._Element) -> list[etree._Element]:
    """Children of the workbook's own <actions> with a tag in _ACTION_TAGS."""

def _dashboard_sheets(root: etree._Element, db: etree._Element) -> list[str]:
    """Worksheet names on the dashboard: zones under db.find("zones") (never devicelayouts)
    with a name, without type-v2, whose name is an existing worksheet; dashboard order, no duplicates."""

def _join_exclude(names: list[str]) -> str:
    """Comma-join names for the exclude param. Raises ValueError for a name containing a comma."""

def _new_action(root: etree._Element, caption: str, activation: str) -> etree._Element:
    """Create <actions> (via _WORKBOOK_ORDER) when missing and a new <action> in it (via
    _ACTIONS_ORDER) with caption, name [ActionN_GUID] and <activation auto-clear type>.
    `activation` is the tool input; it is written through _ACTIVATION_TYPES."""

def _add_source(action: etree._Element, dashboard: str,
                dashboard_sheets: list[str], chosen: list[str]) -> None:
    """Append one <source dashboard type="sheet">: worksheet=chosen[0] for one sheet,
    else one <exclude-sheet name> per dashboard sheet not in chosen."""

def _add_command(action: etree._Element, command: str, dashboard: str,
                 exclude: str, field_captions: list[str] | None = None) -> None:
    """Append <command command=…> with params exclude (if not empty), field-captions
    (if given) or special-fields=all, then target=dashboard."""
```

`tableau_add_action` catches `ValueError` (from `_join_exclude`) before its generic handler and
returns `f"Error: {e}"`.

## HOW

- `actions.py` imports `_dashboard_sheets`, `_join_exclude`, `_new_action`, `_add_source`,
  `_add_command`, `_workbook_actions` (and `_action_info` for listing) from `action_xml`.
- The action-number scan and GUID move into `_new_action` unchanged.
- Remove the three copied branches; the input models and `tool_snapshot.json` stay unchanged.
- Update the `tableau_add_action` docstring XML: `<activation type="on-select|on-hover|explicit">`,
  one `<source>` with `worksheet` or `<exclude-sheet>`, command params as written.

## ALGORITHM (`tableau_add_action`)

```
reject non-empty unused inputs (url on filter/highlight, field_mappings on highlight or URL,
  target_worksheets on URL); require
  target_worksheets for filter/highlight                              -> "Error: …"
find dashboard case-insensitively among ./dashboards/dashboard        -> "Error: Dashboard … not found"
map sources/targets case-insensitively to worksheet names, dedupe (dict.fromkeys)
each must exist and be in _dashboard_sheets(root, db)                -> "Error: …"
caption already used by a _workbook_actions(root) action             -> "Error: …"
exclude = _join_exclude(sorted(set(sheets) - set(targets)))           (ValueError -> "Error: …")
action = _new_action(...); _add_source(...); _add_command(action, tsc:tsl-filter|tsc:brush, ...)
```

The URL branch keeps today's XML in this step, but gets the same checks first
(`target_worksheets` non-empty → error; `field_mappings` non-empty → error, as for highlight, so
mappings are never counted in a URL reply; missing `url` → error before the tree changes).

## DATA

- Success reply unchanged in form; `Activation` shows the input value (`on-menu`).
- Error texts all begin with `Error`, e.g. `Error: Source worksheet 'X' is not on dashboard 'Dash'.`

## TESTS

`tests/tools/conftest.py`: fixture `action_workbook(sheet_workbook)` — a 26.3 workbook with
worksheets `Sheet 1`, `Sheet 2`, `Sheet 3` (via `tableau_create_worksheet`) on dashboard `Dash`, and
`Sheet 4` not on it.

`tests/tools/test_actions.py` (each test also asserts `schema_errors(path) == []` where it writes):

- workbook without `<actions>`: the new `<actions>` comes before `<worksheets>`.
- `<actions>` holding a hand-written `<nav-action>`: the new `<action>` comes before it.
- filter with sources `Sheet 1`, `Sheet 2`: one `<source>` without `worksheet`, one
  `<exclude-sheet name="Sheet 3"/>`.
- highlight with several sources: same form (not the whole dashboard).
- `activation="on-menu"` → `<activation type="explicit">`.
- source not a target is in `exclude`: sources `Sheet 1`, targets `Sheet 2` → exclude
  `Sheet 1,Sheet 3`.
- a filter-card zone (`type-v2="filter"`) and a named container zone, both named `Sheet 4`, are not
  in `exclude`.
- source or target worksheet not on the dashboard → `Error`, cached tree unchanged.
- `url` on filter/highlight, `field_mappings` on highlight, `target_worksheets` on URL → `Error`;
  empty list or mapping is no error.
- URL action with `field_mappings={"Region": "Region"}` → reply starts with `Error`, cached tree
  unchanged (fails before the change: today the action is written and the mappings counted).
- duplicate sources (`["Sheet 1", "sheet 1"]`) → single-sheet form.
- sheet name with a comma that would go into `exclude` → `Error`.
- unknown dashboard, unknown worksheet, missing targets, duplicate name: reply starts with `Error`.
- `tableau_remove_action` with an unknown name: reply starts with `Error`.

Existing tests in `test_actions.py` and `tests/test_failed_calls.py` (`action_url`) keep passing.

Slow or integration tests: none.
