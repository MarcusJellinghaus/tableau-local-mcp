# Summary: #93 — field lookup for fields stored only in the connection; duplicated window stays maximized

## Problem in one line

Tableau keeps untouched CSV fields only as raw `<column>` elements inside `<connection>` (name without
brackets, `datatype`, `ordinal`; no `role`, no `type`). `_resolve_field_full` uses such a column but
treats it as dimension / nominal (`[none:Amount:nk]` instead of `[sum:Amount:qk]`);
`_find_column_in_ds` skips it ("not found"). `tableau_duplicate_worksheet` copies `maximized='true'`.

## Design changes

1. **One rule for role and type of a raw column** — new helper `_field_column(raw)` in
   `xml_helpers.py` builds a new, detached, complete `<column>` from a column without a role:

   | `datatype` | `role` | `type` |
   |---|---|---|
   | `real`, `integer` | measure | quantitative |
   | `date`, `datetime` | dimension | ordinal |
   | anything else | dimension | nominal |

   Name in brackets with `]` written as `]]` (`Size [cm]` → `[Size [cm]]]`), the raw `datatype`, no
   `ordinal`. The raw column itself is never changed.

2. **One search order for both shared lookups** — new helper `_field_candidates(ds)`:
   columns with a role (direct `<column>` children first, then nested own columns), then all columns
   without a role. Copies in `<datasource-dependencies>` stay excluded (`_own_columns`). This gives
   "direct columns first" in `_resolve_field_full` and "role first, then raw" in `_find_column_in_ds`
   with the same code.

3. **Both lookups return the new column for a raw match** — `_resolve_field_full` and
   `_find_column_in_ds` loop over `_field_candidates`, match a column without a role by its raw name
   as it stands (no `strip("[]")`), and return `_field_column(col)` in its place. Everything
   downstream (prefix / suffix, axis role check, `aggregation='avg'`, group / bin / set / folder names,
   datatype checks) then works unchanged, because it reads role, type and bracketed name from the
   returned column.

4. **Dependency columns** — `_add_dependencies` (`worksheet_xml.py`) appends a deep copy of the
   found column and uses its `name` unchanged. `_dependency_column` and its raw branch are deleted:
   the role/type rule exists once, in `_field_column`.

5. **Field property tools stay at "not found"** (#95 owns them) — new helper `_find_own_column`
   in `xml_helpers.py` wraps `_find_column_in_ds` and returns the column only when it is part of the
   workbook tree (`getparent() is not None`). The seven tools `tableau_hide_field`,
   `tableau_set_field_description`, `tableau_set_default_aggregation`, `tableau_convert_field_role`,
   `tableau_set_geo_role`, `tableau_add_alias`, `tableau_format_field` use it. #95 later changes only
   this helper.

6. **Duplicate** — the copied window loses its `maximized` attribute.

No new modules, no new dependencies, no change to import rules.

## Files

Modified:

- `src/tableau_local_mcp/xml_helpers.py` — `_field_column`, `_field_candidates`, `_find_own_column`;
  `_resolve_field_full` and `_find_column_in_ds` use them; blank-name guard in `_find_column_in_ds`
- `src/tableau_local_mcp/worksheet_xml.py` — `_add_dependencies` simplified, `_dependency_column` removed
- `src/tableau_local_mcp/tools/field_properties.py` — five tools use `_find_own_column`
- `src/tableau_local_mcp/tools/field_organization.py` — `tableau_add_alias` uses `_find_own_column`
- `src/tableau_local_mcp/tools/formatting.py` — `tableau_format_field` uses `_find_own_column`
- `src/tableau_local_mcp/tools/worksheets_create.py` — duplicate drops `maximized`
- `docs/architecture/architecture.md` — `xml_helpers.py` bullet names the new helpers
- `tests/test_xml_helpers.py` — unit tests for the helpers and the search order
- `tests/test_worksheet_xml.py` — raw-column dependency test adjusted

Created:

- `tests/tools/test_sample_fields.py` — all cases on a copy of `tests/sample_workbooks/basic/demo.twbx`

## Steps

1. `step_1.md` — `_field_column`, `_field_candidates`, `_resolve_field_full`, `_add_dependencies`:
   right references and dependency columns.
2. `step_2.md` — `_find_column_in_ds` on the shared order, `_find_own_column` for the seven #95 tools:
   no more "not found" for lookup-only tools.
3. `step_3.md` — duplicated worksheet window not maximized.

## Known limits (accepted by the issue, not to be fixed here)

- An integer used as a dimension (an ID) becomes `[sum:…:qk]`; workaround `none:<name>:ok`.
- Name and datatype come from the raw column, not `<metadata-records>`; joined tables sharing a column
  name look like one field.
- The reference text for names with `]` (`[sum:Size [cm:qk]`) and plain-name input with `]` stay
  with #106; tests use the explicit form `sum:Size [cm]:qk`.
- Error hints for mistyped fields still list only direct columns.
- `tableau_list_fields` and the seven property tools: #95.
