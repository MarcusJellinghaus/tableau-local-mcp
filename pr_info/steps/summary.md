# Summary: one tool for the properties of a field, with renaming (#215)

## Goal

`tableau_set_field_properties` replaces five tools and also renames a field:

| Removed tool | Becomes input |
|---|---|
| `tableau_set_field_description` | `description` (`""` removes it) |
| `tableau_hide_field` | `hidden` |
| `tableau_set_default_aggregation` | `aggregation` |
| `tableau_convert_field_role` | `role` |
| `tableau_set_geo_role` | `geo_role` |
| (new) | `new_name` |

Only the given properties change. At least one is required, unknown inputs are refused
(`extra="forbid"`). The tool count goes from 80 to 76.

Renaming changes only the caption. The internal name stays, so formulas, shelves, filters,
sorts, folders, titles and tooltips keep working. The caption is also written where Tableau
stores it: the field's `<column>`, every copy of it (`_dependency_copies`), `field-captions` of
highlight and filter actions, and the placeholders of URL actions.

## Design decisions (KISS)

- **One new core module, `field_rename.py`.** It holds the placeholder pattern and the rename.
  The rename walks the actions itself; it does not go through the scan of `field_uses.py`.
- **One placeholder pattern for both readers.** `_placeholder_re(name)` covers `<X>`, `<[X]>`,
  `<FUNC(X)>`, `<FUNC([X])>`, each also percent-encoded. The rename calls it with the escaped
  old name; `_link_captions(text)` calls it with "any name" and is what the scan of
  `field_uses.py` uses. This is how the scan learns the function form, and `field_uses.py`
  (599 lines) loses its own regex instead of growing.
- **Encoded placeholders get an encoded name.** The new name is percent-encoded when the
  placeholder's `<` is written as `%3C`.
- **`field-captions` by one regex substitution**, anchored at commas or the ends of the list,
  optionally inside `FUNC(...)`. An old name holding a comma works without a special case.
- **No separate check phase.** Tools change a deep copy and store it once at the end, so any
  refusal raised before `_store_workbook` leaves the workbook unchanged.
- **Allowed values in the model.** `aggregation`, `role` and `geo_role` are `Literal` types of
  lower-case values; a `BeforeValidator` lower-cases the input first, so `Sum` keeps working as
  today. The old error branches go; only the maps to the XML values stay.
- **Field lookup** through `_editable_column(..., ignore_case=True)`, as the folder and format
  tools already do.
- **Name check:** `_check_new_field_name` gets `own=`: the field itself (and any entry with its
  stored name) is skipped, and the hint is then always "Use a different name."
- **Caption always written**, also when it equals the internal name: no branch for "back to the
  internal name".
- **Actions that change:** workbook actions whose source sheets list the field's datasource in
  their view, plus the actions inside that datasource. An action whose source names no
  worksheet or dashboard counts all worksheets as its source sheets. When another datasource
  on those source sheets has a field shown with the old name (its caption, or its internal
  name when it has no caption), `field-captions` keeps the old entry and gets the new one
  added, and a URL placeholder stays (the reply names the action).
- **Sets and parameters** can't be renamed or changed by the tool; the error names
  `tableau_modify_set` or `tableau_modify_parameter`.
- **Names with `,` `<` `>` `[` `]`** are refused only when an action that must change holds the
  old name.
- **Only reported, never changed:** the old name in a web page object's URL (named by
  dashboard) and in values saved per story point (named by story).

## Reply

```
Changed field 'Tax': name 'Tax' → 'VAT', hidden no → yes. Also updated: 2 sheet copies, actions 'Mark', 'Open'.
```

Each given property as old → new (`(unchanged)` when equal; the description only as `added`,
`changed`, `removed` or `unchanged`, never its text — a change from the issue's "old → new for
each property", because a description can be long and the reply would repeat the input), then the side effects through `_also`,
then a note per kept placeholder and one for web page objects and story points.

## Architecture changes

- New core module `field_rename.py` in the layer of `field_reading` (`.importlinter`:
  `field_reading | field_rename`). It imports `action_xml`, `formula_fields`, `xml_helpers` and
  `formula_text`; `field_uses` imports its `_link_captions`.
- `formula_fields._check_new_field_name` gains the keyword `own`.
- `field_uses._PLACEHOLDER_RE` goes; the scan reads links through `field_rename._link_captions`
  and finds placeholders with a function, and the URL of an action inside a datasource.
- `tools/field_properties.py` holds one tool instead of five; `_sheets_using` stays.
  `_target_column` names a set or a parameter when the name is one.
- Messages that named `tableau_hide_field` now name `tableau_set_field_properties`:
  `field_lookup._check_sheet_fields`, `checks/report.py` `HINTS["hidden-field"]`.

## Files

Created:

- `src/tableau_local_mcp/field_rename.py`
- `tests/test_field_rename.py`
- `tests/schema_cases/cases_field_properties.py` (`cases_datasource.py` is at 598 lines)

Modified:

- `.importlinter`
- `src/tableau_local_mcp/field_uses.py`
- `src/tableau_local_mcp/formula_fields.py`
- `src/tableau_local_mcp/tools/field_properties.py`
- `src/tableau_local_mcp/field_lookup.py`
- `src/tableau_local_mcp/checks/report.py`
- `tests/test_field_uses_scan.py`, `tests/test_formula_fields.py` (only if room; else in
  `tests/test_field_rename.py`)
- `tests/test_mcp_client.py`, `tests/test_server.py`, `tests/test_xml_helpers.py`,
  `tests/test_tool_failures.py`, `tests/describe_samples.py`
- `tests/tools/test_field_properties.py`, `tests/tools/test_sample_fields.py`,
  `tests/tools/test_sample_field_lookups.py`, `tests/tools/test_hidden_fields.py`,
  `tests/tools/test_measure_prefixes.py`
- `tests/checks/test_check_hints.py`, `tests/checks/test_check_field_forms.py`
- `tests/schema_cases/cases_datasource.py`, `tests/schema_cases/all_cases.py`,
  `tests/schema_cases/reply_cases_fields.py`, `tests/schema_cases/test_reply_snapshot.py`
  (limits only if the new replies need it), `tests/test_mcp_client.py` `TOOL_LIST_LIMIT`
  (raised in step 3 only if 81 tools don't fit, back to 88,000 in step 4)
- `tests/tool_snapshot.json`, `tests/description_snapshot.json`, `tests/reply_snapshot.json`
- `README.md`, `docs/architecture/architecture.md`, `tests/LLM_TEST_PLAN.md`

## Steps

1. `field_rename.py` with the placeholder pattern and `_link_captions`; the scan uses them.
2. The rename in `field_rename.py`, and `own=` in `_check_new_field_name`.
3. `tableau_set_field_properties` is added next to the five old tools, with its tests, schema
   cases and snapshots (81 tools).
4. The five old tools are removed, with every test, message, count, schema case and snapshot
   that has to change with it (76 tools).
5. Docs: README, architecture, LLM test plan.

## Left for the user before the merge

The "Still open: look in Tableau" list of the issue, and a run of the LLM test cases for
fields with the new tool.
