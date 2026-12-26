# Step 4: `tableau_remove_calculated_field` refuses a field in use

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 4 only. TDD: write the
tests first, then the tool change. One commit for the step.

## WHERE

- `src/tableau_local_mcp/tools/calc_fields.py`: `tableau_remove_calculated_field`
- New: `tests/tools/test_calc_field_remove.py`
- New: `tests/schema_cases/cases_removal.py`; register it in
  `tests/schema_cases/test_schema_cases.py` (`cases_datasource.py` is at 598 lines)
- `tests/test_mcp_client.py` `TOOL_LIST_LIMIT` and `tests/tool_snapshot.json`: only if their
  tests fail

## WHAT

The lookup stays as it is: caption ignoring case, direct columns with a calculation, so bins
and groups stay removable. `ds.remove(col)` becomes `note = _remove_unused(root, ds, col)`.

## HOW

- `from tableau_local_mcp.field_removal import _remove_unused`
- Docstring: one added sentence, e.g. `A field still in use is not removed; the error says
  where it is used.`
- Reply: today's text, plus the note line when it isn't empty.

## ALGORITHM

```
tree = _parse_workbook_for_edit(...); ds = _find_datasource(...)
col = the matching direct calculated column (unchanged checks)
note = _remove_unused(tree.getroot(), ds, col)    # raises before anything is stored
_store_workbook(params.filepath, tree)
return reply + note
```

## DATA

Reply unchanged apart from the optional note line. A refusal is the `ToolFailure` text of
step 2.

## TESTS

- `tests/tools/test_calc_field_remove.py` (via the `run_tool` fixture from `tests/conftest.py`):
  - "Double" on the Rows of sheet "U": refused; the cached workbook is unchanged
  - "Net" on sheet "P", in bin "NetBin" and in a datasource filter: all three in the error
  - a group and a bin in use: refused
  - an unused field is removed with its copies
  - a field in a folder: removed, the reply carries the folder line
- `tests/schema_cases/cases_removal.py`: one case that removes an unused calculated field
  with a default sort, a format and a folder entry; the schema accepts the result
- `tests/test_sample_workbook.py::test_add_then_remove_is_identical` still passes unchanged
- Slow or integration tests: none
