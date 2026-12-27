# Step 5 — Refuse to hide a field a sheet uses

Row 1; decision 3.

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 5 only, test first: add the
hide tests to `tests/tools/test_hidden_fields.py`, then the code. Change the existing tests
that hide a field Sheet 1 uses so they hide an unused field. Commit once all checks pass.

## WHERE

- `src/tableau_local_mcp/tools/field_properties.py`: `tableau_hide_field` and its
  description

## WHAT

```python
def _sheets_using(root: etree._Element, col: etree._Element) -> list[str]:
    """Return the sheets that use a field directly, each once, in file order."""
```

## HOW

- Import `_find_uses` from `field_uses` (a tool module may import it).
- The datasource is `next(col.iterancestors("datasource"))`. `_editable_column` has
  already inserted a column for a field stored only in the connection, so `_find_uses`
  finds it.
- Checked only when `params.hidden` is True, before the attribute is set.
- Own wording, not the "Can't remove" of the removal tools.
- New description: `"Hide or unhide a field in the data pane. A field that a sheet uses directly can't be hidden, and a hidden field can't be put on a sheet."`

## ALGORITHM

```
uses = _find_uses(root, ds, col)
names = unique u.name for u in uses if u.direct and u.role == "use" and u.kind == "sheet"
if names: raise ToolFailure(message)
```

Measure Values uses are sheet uses with `direct=True`, so they count. Uses through
calculations, groups or sets have `direct=False` and don't block.

## DATA

Message: `"'<field>' stays visible: <sheet list> use it directly, and Tableau empties a sheet whose field is hidden. Take it off these sheets first."`
The sheet list is quoted names, at most 10, then "and N more".

## TESTS

- `tests/tools/test_hidden_fields.py`: refusal naming the sheets for a field on a shelf, in
  a filter, a sort, an encoding, and through Measure Values (don't assert the Measure
  Values wording on a sorted sheet, #200). Allowed: a field used only by a calculation, a
  group or a set; an unused field; `hidden=false` on a used field.
- Change to hide an unused field:
  - `hide_field-hide` and `hide_field-unhide` (`tests/schema_cases/cases_datasource.py`)
  - their lines in `tests/schema_cases/test_reply_snapshot.py`
  - the setups of `save_workbook-backup` and `save_workbook-no_backup`
    (`tests/schema_cases/reply_cases_fields.py:119` and `:134`): they hide `Region`, which
    Sheet 1 of the base workbook uses on Rows and colour (`tests/schema_cases/schema_case.py:62`,
    `:66`); they must hide a field no sheet uses
  - `build_field_parts_sample` in `tests/describe_samples.py` (used by
    `tests/describe/test_describe_datasources.py` and `tests/describe/test_describe_markdown.py`)
  - `test_idempotent_hint_matches_a_double_call` (`tests/test_tool_labels.py`)
  - `tests/tools/test_sample_field_lookups.py`, `tests/tools/test_sample_fields.py`
- `tests/description_snapshot.json`: the new description.
- Slow or integration tests: `tests/schema_cases/`, `tests/test_tool_snapshot.py`,
  `tests/test_tool_labels.py`, `tests/test_mcp_client.py` (`TOOL_LIST_LIMIT`).
