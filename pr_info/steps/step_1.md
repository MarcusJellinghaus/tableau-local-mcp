# Step 1 — Go-to-sheet action

## LLM prompt

> Read `pr_info/steps/summary.md`, `pr_info/steps/step_1.md` and issue #266. Implement step 1
> only, tests first. Keep the project's checks passing.

## WHERE

- `tools/actions.py`, `action_xml.py`, `action_describe.py`, `checks/references.py`
  (all under `src/tableau_local_mcp/`)
- `docs/architecture/architecture.md` (`action_xml`, `action_describe` entries)

## WHAT

- `action_describe.py`: move `_TYPE_NAMES`, `_ACTIVATION_NAMES`, `_CLEARING_NAMES` and
  `_action_line(desc, clearing) -> str` here from `tools/actions.py`, unchanged.
- `action_xml.py`:
  - `_new_action(root, caption, activation, tag="action") -> Element`
  - `_add_params(action, params: list[tuple[str, str]]) -> None` — writes `<params><param …/>`
  - `_target_params` also returns `param[@name='sheet']` of a `nav-action`
- `tools/actions.py`: `action_type` accepts `go-to-sheet`; new input
  `target_sheet_name: str | None`; `_target_sheet(root, name, dashboard) -> str`.

## HOW

- `_new_action`: internal name numbered above every action of all four tags
  (`root.iter(*_ACTION_TAGS)`); inserted by `_ACTIONS_ORDER`.
  - `tag="action"`: as today.
  - other tags: `<activation type='on-select|on-hover'/>` without `auto-clear`; **no**
    `<activation>` for `menu`.
- Manifest: `_add_manifest_entry(root, "NavigationAction")`.
- Client-facing text of `add_action`: the docstring's list of action types and the
  `action_type` field description name `go-to-sheet`. The docstring rule "Every source and
  target must be a worksheet on the dashboard" is limited to what it still holds for: a
  go-to-sheet target is any worksheet, dashboard or story except the source dashboard.
- `_check_unused_inputs`: go-to-sheet needs `target_sheet_name` and refuses
  `target_worksheets`, `field_mappings`, `url`, `highlight_fields`; other types refuse
  `target_sheet_name`.
- One name rule per call (exact, then any case): the dashboard through `_dashboard_named`,
  source/target worksheets and the target sheet through `sheet_lookup._named`. Keep today's
  error texts.
- `action_describe`: skip the `sheet` param in `_action_details` (it is shown as target); a
  non-`action` element without `<activation>` and without an `activation` attribute reads
  `menu`. Update the "not verified" docstring: `sheet` is verified.
- `checks/references.py`: a `sheet` param naming no worksheet or dashboard is an unknown
  sheet; add `sheet` to `_NOT_FIELD_PARAMS`.

## ALGORITHM (`_target_sheet`)

```
boards = root.findall("./dashboards/dashboard")      # stories included
found = _named(boards + worksheets, name)            # a dashboard wins a name clash
if found is None: refuse, list the names
if found is the source dashboard element: refuse
return found.get("name")
```

## DATA

```xml
<nav-action caption='Go' name='[Action1_…]'>
  <activation type='on-select' />
  <source dashboard='Dash' type='sheet' worksheet='Sheet 1' />
  <params><param name='sheet' value='Details' /></params>
</nav-action>
```

Source element through the existing `_add_source`. Reply: `Added action 'Go'.`
Listing: `Go: Go to Sheet, On Select; Sheet 1 → Details`.

## TESTS

- `tests/tools/test_action_go_to_sheet.py`: create (select, hover, menu) for a worksheet,
  dashboard and story target; list; remove; each refused input and the source dashboard as
  target; renaming the target worksheet and dashboard updates `sheet`; removing the target
  worksheet or dashboard removes the action; number is unique after mixed action kinds.
- `tests/test_action_xml.py`: `_new_action` per tag, `_target_params`.
- `tests/checks/test_check_references.py`: dangling `sheet` is reported.
- `tests/schema_cases/cases_dashboards.py`, `reply_cases_dashboards.py` + snapshots.
- Update existing tests that expect no activation on a `nav-action`.
- Slow or integration tests: none.
