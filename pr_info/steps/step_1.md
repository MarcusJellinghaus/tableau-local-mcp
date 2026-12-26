# Step 1 — Move the describe code into `action_describe.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step
> (`pr_info/steps/step_1.md`). This is a pure move: no change in behaviour, no new tests.
> One commit.

## WHERE

- New: `src/tableau_local_mcp/action_describe.py`
- `src/tableau_local_mcp/action_xml.py`
- `src/tableau_local_mcp/tools/actions.py`, `src/tableau_local_mcp/tools/analysis_visuals.py`,
  `tests/tools/test_actions.py` (imports only)
- `.importlinter`
- `docs/architecture/architecture.md`

## WHAT

Move these symbols unchanged from `action_xml.py` to `action_describe.py` with the
`move_symbol` refactoring tool, which updates the imports project-wide:

- `_COMMAND_TYPES`
- `_action_info(action: etree._Element) -> tuple[str, str]`
- `_link_mappings(action: etree._Element) -> list[tuple[str, str]]`
- `_describe_action(root: etree._Element, action: etree._Element) -> dict[str, Any]`

Precondition: all four are top-level symbols in `action_xml.py`, and no remaining
`action_xml.py` code uses them. If that doesn't hold, write one line to
`pr_info/.blocked.txt` and stop.

## HOW

- `action_describe.py` has a module docstring ("What a workbook action does, for the listing
  tools.") and imports `_action_sheets` from `tableau_local_mcp.action_xml`.
- Remove the imports `action_xml.py` no longer uses (`Any`, for example). It still needs
  `unquote` for `_link_dashboard`.
- `tools/actions.py` and `tools/analysis_visuals.py` import `_describe_action` from
  `tableau_local_mcp.action_describe`; `tests/tools/test_actions.py` imports `_action_info` from
  there.
- `.importlinter`: add a layer `action_describe` between `hyper_engine` and
  `workbook_io | dashboard_xml | action_xml | worksheet_xml`.
- `docs/architecture/architecture.md`:
  - After the `action_xml.py` bullet add: `` - `action_describe.py`: what an action does (type,
    activation, sheets, URL, field mappings), for the listing tools ``
  - In the import rules add `` `action_describe` → `action_xml` ``.

## ALGORITHM

None (move only).

## DATA

Unchanged.

## TESTS

- No new tests. All existing tests pass unchanged, in particular `tests/tools/test_actions.py`,
  `tests/tools/test_action_listing.py` and `tests/tools/test_analysis_visuals.py`.
- Slow or integration tests: none.
