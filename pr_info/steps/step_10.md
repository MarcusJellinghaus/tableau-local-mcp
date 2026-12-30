# Step 10 (C3): `tableau_list_fields` with calculated fields

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 5 (`list_fields`)
and this file. Implement step 10 only: tests first, then the code, then make every check
pass. One commit.

Joins `tableau_list_calculated_fields` into `tableau_list_fields`. 67 → 66 tools.

## WHERE

- `src/tableau_local_mcp/tools/workbook.py`: the joined tool; `_calc_details` moves here
  from `calc_fields.py` (as the source of the formula, bin and group lines)
- `src/tableau_local_mcp/tools/calc_fields.py`: `tableau_list_calculated_fields` goes
- `src/tableau_local_mcp/models_common.py`: `DatasourceInput` (`filepath`,
  `datasource_name`); `DatasourceSelector(DatasourceInput)` adds `name` for the other list
  tools until step 20
- Descriptions naming the old tool (`describe_workbook`, `formula_fields._shown_formula`
  docstring, `INSTRUCTIONS`), plus the chores of the summary

## WHAT

```python
class ListFieldsInput(DatasourceInput):
    field_name: str | None = Field(None, description="Show details of the fields whose caption or internal name contains this text")

@mcp.tool(name="tableau_list_fields", annotations=...)  # read-only, as today
async def tableau_list_fields(params: ListFieldsInput) -> str: ...
```

## ALGORITHM

```
fields = _read_fields(ds); calcs = {c.internal: c for c in _read_calcs(root, ds)}
overview: groups by role and data type as today, bins and groups left out of them;
  then "bins: X (bin of F)" and "groups: Y (group of F)" as own groups
details (field_name): today's line + _detail_lines; for a field in calcs add
  "formula: …" (calculated), "bin of F, size S" (bin), "group of F" (group)
```

## DATA

Plain lines through `_fit` / `_fit_groups`, hint `field_name`.

## TESTS

- `tests/tools/test_list_fields_compact.py`, `test_field_details.py`: overview has groups
  `bins` and `groups` with their sources; details of a calculated field show its formula
  (by caption), of a bin its field and size, of a group its field; a search for "Amount"
  shows the plain field and the calculated fields; `name` refused as input.
- Move the cases of `tests/tools/test_calc_fields.py`, `test_calc_fields_compact.py`,
  `test_calc_field_formulas.py` that call `tableau_list_calculated_fields`.
- `tests/test_server.py` `_list_fields` uses `ListFieldsInput`.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
