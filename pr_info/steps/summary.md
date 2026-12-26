# Summary: dashboard action tools write valid, complete actions (#77)

Issue #77 (part of #50). The action tools must write actions that pass Tableau's XSDs (26.1 to 26.3,
`src/tableau_local_mcp/schemas/`) and do what the tool reports, or return `Error …`. Renaming or
removing a worksheet or dashboard must keep every action reference consistent.

The issue text (Decisions, Constraints, Tests) is the specification; this plan only orders the work.

## Design in one paragraph

One new core module, `action_xml.py`, holds everything about action XML: building a new action,
reading what an action refers to, and changing those references. The tools only check their inputs
and format replies. Three small ideas carry most of the work:

1. **One builder** in `tableau_add_action` replaces the three copied branches (filter, highlight,
   URL). All checks run first; the XML is written once, at the end.
2. **One reader** (`_action_sheets`, `_describe_action`) tells which sheets an action uses as source
   and target. The listing tools format its result, and removing a worksheet uses one rule: an
   action left with no existing source sheet or no existing target sheet is removed.
3. **One list of the places an action names a sheet or dashboard** (`_name_refs` plus the `exclude`
   param and the `tsl:` link). Rename and remove of worksheets and dashboards walk that list.

## Architectural / design changes

- New core module `src/tableau_local_mcp/action_xml.py`, imported by `tools/actions.py`,
  `tools/analysis_visuals.py`, `tools/dashboards.py` and `tools/worksheets_manage.py`.
  - `_COMMAND_TYPES` and `_action_info` move here from `xml_helpers.py`.
  - The "sheets of a dashboard" helper lives here (not in `dashboard_xml.py`), so `action_xml`
    imports only `xml_helpers` and shares the existing layer: `workbook_io | dashboard_xml | action_xml`.
- `xml_helpers.py` gains `_ACTIONS_ORDER` (child order of `<actions>`), next to `_WORKBOOK_ORDER`.
- `.importlinter` (exhaustive layers contract) and `docs/architecture/architecture.md` list the new
  module and its import rule (`action_xml` → `xml_helpers`).
- Written forms (schema-valid; meaning marked "Tableau knowledge" in the issue):
  - one `<source>`: `worksheet="S"` for one sheet, else the dashboard plus
    `<exclude-sheet name="…"/>` for each dashboard sheet not chosen;
  - menu activation: input `on-menu` stays (the tool snapshot is unchanged), written as `explicit`;
  - `exclude` param = dashboard sheets minus targets (sources that are not targets are excluded);
  - URL action: `<link caption expression="https://…"/>`, no `<command>`;
  - field mappings: one `<link>` before `<command>` with
    `expression="tsl:<dashboard %-encoded>?<target ref %-encoded>~s0=<<source ref>~na>"`, pairs joined
    with `&`.
- Shared `<link>` attributes for both uses: `caption` = action name, `delimiter=","`,
  `escape="\"`, `include-null="true"`, `multi-select="true"`, `url-escape="true"`.
- Percent-encoding uses `urllib.parse.quote(text, safe="")` / `unquote`; no custom code.
- New code searches workbook actions via `./actions` only, never `.//action` (datasources have
  their own `<actions>`). The listing tools keep their current iteration; only what they show changes.

## Files

Created:

- `src/tableau_local_mcp/action_xml.py`
- `tests/tools/test_action_listing.py`
- `tests/tools/test_action_refs.py`

Modified:

- `src/tableau_local_mcp/xml_helpers.py`: `_ACTIONS_ORDER` added; `_COMMAND_TYPES`, `_action_info` moved out
- `src/tableau_local_mcp/tools/actions.py`: add (builder, checks, mappings), remove (error prefix), list
- `src/tableau_local_mcp/tools/analysis_visuals.py`: actions section, error prefixes
- `src/tableau_local_mcp/tools/dashboards.py`: rename and remove dashboard
- `src/tableau_local_mcp/tools/worksheets_manage.py`: rename and remove worksheet
- `src/tableau_local_mcp/tools/field_dependencies.py`: percent-decode action attributes
- `.importlinter`, `docs/architecture/architecture.md`
- `tests/tools/conftest.py`: shared `action_workbook` fixture
- `tests/tools/test_actions.py`, `tests/tools/test_field_dependencies.py`

Not changed: `tests/tool_snapshot.json` (input models and annotations stay as they are).

## Steps

1. `action_xml.py` and the action builder for filter and highlight (structure, checks, error prefixes).
2. URL actions as `<link>`; `_action_info` reads both forms.
3. Field mappings for filter actions.
4. `tableau_get_field_dependencies` percent-decodes action attributes.
5. Listing: `_describe_action` for `tableau_list_actions` and `tableau_analyze_visuals`.
6. Dashboard rename and remove follow actions.
7. Worksheet rename and remove follow actions.

## Shared test conventions

- Every test that writes an action validates with the `schema_errors` fixture (26.x workbook) and
  also checks attribute values: the schema accepts `<link>` on a highlight and types `expression`
  as plain text.
- `tests/tools/test_dashboard_layout.py` is full; new tests go into the files listed above.
- Hand-written `nav-action`, `edit-group-action`, `edit-parameter-action` elements are inserted into
  the cached tree (`state.context.workbooks[_check_path(str(path))]`).
