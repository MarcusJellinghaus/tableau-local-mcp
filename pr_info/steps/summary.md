# Summary — #112: list, analyse, remove and search all four action types

## Problem

A workbook's `<actions>` holds four kinds of element: `action` (filter, highlight, URL),
`nav-action` (go to sheet), `edit-group-action` (change set values) and
`edit-parameter-action` (change parameter). `tableau_list_actions`, `tableau_analyze_visuals`,
`tableau_remove_action` and `tableau_get_field_dependencies` search only `.//action`, so they
miss the last three. The same search also finds actions inside a datasource: they show up in the
listing as "unknown", and removing one fails although its name is in the "Available" list.

`_workbook_actions` (`action_xml.py`) already returns all four kinds from the workbook's own
`<actions>`. `_action_sheets` and `_command_params` already read them. Only `_action_info`
doesn't know their type.

## Design changes

- **New core module `action_describe.py`.** `_COMMAND_TYPES`, `_action_info`, `_link_mappings`
  and `_describe_action` move here from `action_xml.py`, which is at the 600-line CI limit. It
  imports only `action_xml` (of the project's modules) and gets its own import-linter layer between
  `hyper_engine` and `action_xml`.
- **Type from the tag.** `_TAG_TYPES = {"nav-action": "go-to-sheet", "edit-parameter-action":
  "parameter", "edit-group-action": "set"}` is checked first in `_action_info`. `<action>` keeps
  its command/link logic.
- **One `details` list instead of new keys.** `_describe_action` adds
  `"details": list[tuple[str, str]]`. For the three new types it holds one `(label, value)` pair
  per param, except `target`:
  - `target-parameter` → `("Parameter", <caption>)`
  - `target-group` → `("Set", <caption>)`
  - `source-field` → `("Field", <reference as written>)`
  - any other param → `(<name>, <value>)`, so a wrong guess about param names hides nothing.

  An `<action>` gets `[]`, so the filter, highlight and URL replies stay as they are. Both tools
  format `details` with one loop.
- **One caption lookup for parameters and sets.** `_ref_caption(root, ref)` splits `[ds].[name]`,
  finds the datasource by `name`, then its child with that `name`, and returns its `caption`.
  Otherwise it returns the reference as written.
- **Raw target fallback.** When a `nav-action`, `edit-group-action` or `edit-parameter-action` has
  target params but none matches a sheet or dashboard, `targets` holds their raw values instead
  of nothing.
- **The workbook's own actions only.** List, analyse and remove use `_workbook_actions`, so
  datasource actions are left out. The field search uses `root.iter(*_ACTION_TAGS)` and still
  finds them, so a field they use isn't reported as unused.
- **Remove.** It searches `_workbook_actions` (caption, else name, ignoring case) and removes the
  first match. The search inside dashboards goes: the schema has no `<actions>` there.
- **Type names.** In `tableau_list_actions`, `type_map` loses the unreachable `viz` and gains
  `go-to-sheet` → "Go to Sheet", `parameter` → "Change Parameter" and `set` →
  "Change Set Values". `tableau_analyze_visuals` shows the lower-case words.

Unchanged: `tableau_add_action`, the rename and remove paths for sheets and dashboards,
`tests/tool_snapshot.json`, and "not found" as `Error: …` text (#88 converts these later).

## Files

Created:
- `src/tableau_local_mcp/action_describe.py`

Modified:
- `src/tableau_local_mcp/action_xml.py`: describe code moved out
- `src/tableau_local_mcp/tools/actions.py`: list and remove
- `src/tableau_local_mcp/tools/analysis_visuals.py`: `_analyze_actions`, action lines, docstring
- `src/tableau_local_mcp/tools/field_dependencies.py`: action search
- `.importlinter`: new layer
- `docs/architecture/architecture.md`: module line and import rule
- `tests/tools/test_actions.py`: import of `_action_info` (updated by the move)
- `tests/tools/test_action_listing.py`: new tests

## Steps

1. Move the describe code into `action_describe.py` (no change in behaviour).
2. List and analyse all four types.
3. `tableau_remove_action` removes all four types.
4. `tableau_get_field_dependencies` searches all four types.
