# Summary: Changing a parameter brings its copies up to date (#132)

## Problem

A sheet, dashboard, datasource or other element that uses a parameter can hold its own copy
of the parameter's `<column>` in `<datasource-dependencies datasource='Parameters'>`.
`tableau_modify_parameter` changes only the column in the `Parameters` datasource, so every
copy keeps the old value, formula, domain type and range or list.

## Goal

Every successful call of `tableau_modify_parameter` copies four settings of the parameter into
every copy in the workbook:

| Setting | Written only if the copy has … |
|---|---|
| `value` | a `value` attribute |
| the `<calculation>`'s `formula` | a `<calculation>` |
| `param-domain-type` and `<range>` / `<members>` | one of `param-domain-type`, `<range>`, `<members>` |

- All four settings are written on every successful call, not only the ones the call changed,
  so copies left outdated by earlier calls get repaired too.
- The copy's old `<range>` or `<members>` is removed. Each copy gets its own deep copy of the
  parameter's element, appended as the column's last child.
- Everything else in a copy stays: caption, datatype, format, aliases, column-instances.
- Copies inside a story point's `<currentDeltas>` / `<capturedDeltas>` stay unchanged. So do the
  parameter values stored there (`<datasource name='Parameters'><column value=…>`).
- The reply, the tool docstring, the field descriptions and `check_workbook` don't change, so
  `tests/tool_snapshot.json` stays the same.

## Architectural / design changes

- **New shared helper `_dependency_copies` in `xml_helpers.py`.** It returns the copies of one
  field: the `<column>` children with that internal name in every
  `<datasource-dependencies datasource=…>` of the workbook. That covers sheets, dashboards,
  actions, shared views, stories, other datasources and `<datasource-relationships>`, but not
  story-point deltas. It only finds copies; each tool writes its own settings. #116 will reuse
  it for calculated fields.
  - Names are compared with `get()`, never inside an XPath literal: an apostrophe in a name
    would break the XPath string.
  - Matching both the datasource and the internal name keeps a field of the same name in
    another datasource out.
- **`tools/parameters.py`** gets a local `_update_copies(root, param_col)`. It writes the four
  settings from the already changed parameter column into each copy, and runs right before
  `_store_workbook`. A failed call, or one that changes nothing, still stores nothing.
- No new modules and no new imports between layers: `tools` → `xml_helpers` already exists.
  `docs/architecture/architecture.md` names the new helper in the `xml_helpers.py` entry.

## Files created or modified

| File | Change |
|---|---|
| `src/tableau_local_mcp/xml_helpers.py` | add `_dependency_copies` |
| `src/tableau_local_mcp/tools/parameters.py` | add `_update_copies`, call it in `tableau_modify_parameter` |
| `docs/architecture/architecture.md` | name `_dependency_copies` in the `xml_helpers.py` entry |
| `tests/schema_cases/schema_case.py` | add `parameter_copies(twb)`, which adds parameter copies to a workbook text; `BASE_TWB` stays as it is |
| `tests/schema_cases/test_schema_cases.py` | test that `parameter_copies(BASE_TWB)` is schema-valid |
| `tests/test_xml_helpers.py` | test for `_dependency_copies` |
| `tests/tools/test_parameters.py` | tests that the copies follow the parameter |
| `tests/schema_cases/cases_datasource.py` | two `modify_parameter-copies_…` schema cases with `prepare=parameter_copies` |

No files are created; no folders are added.

## Steps

1. Helper `_dependency_copies` plus the update of the copies in `tableau_modify_parameter`, with
   unit tests ([step_1.md](./step_1.md)).
2. Schema cases: the updated copies are valid against the schema ([step_2.md](./step_2.md)).

## Out of scope

- `tableau_remove_parameter` leaves copies behind (#108).
- What Tableau does when it opens a workbook with outdated copies isn't tested.
