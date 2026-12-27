# Step 3: add `tableau_set_field_properties`

Read `pr_info/steps/summary.md` first. Step 2 provides `_rename_field` and `_Renamed`.

The new tool is added next to the five old tools, which stay until step 4. The server has
81 tools after this step.

## LLM prompt

> Implement step 3 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_3.md`:
> add `tableau_set_field_properties` to `tools/field_properties.py` next to the five old
> tools, with its tests, schema cases, the tool count 81 and the regenerated snapshots. Don't
> remove or change the old tools. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/tools/field_properties.py`
- Tests: `tests/tools/test_field_properties.py` (the existing test file of the module), new
  `tests/schema_cases/cases_field_properties.py` (`cases_datasource.py` is at 598 lines), and
  the files listed under TESTS.

## WHAT

```python
_Lower = BeforeValidator(lambda v: v.lower() if isinstance(v, str) else v)

class SetFieldPropertiesInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filepath: WorkbookPath
    field_name: str
    datasource_name: str | None = None
    new_name: str | None = None
    description: str | None = None          # "" removes it
    hidden: bool | None = None
    aggregation: Annotated[Literal["sum", "avg", "min", "max", "count", "countd", "median", "attr", "none"], _Lower] | None = None
    role: Annotated[Literal["dimension", "measure"], _Lower] | None = None
    geo_role: Annotated[Literal["country", "state", "city", "zipcode", "county", "cbsa", "areacode", "latitude", "longitude", "none"], _Lower] | None = None

@mcp.tool(name="tableau_set_field_properties", annotations=tool_labels(read_only=False, destructive=False, idempotent=True))
async def tableau_set_field_properties(params: SetFieldPropertiesInput) -> str: ...
```

Field descriptions short; the tool description says: only the given properties change, at
least one is required; renaming changes only the visible name, so formulas and sheets keep
working, and also updates highlight, filter and URL actions; a field a sheet uses directly
can't be hidden. Probe first that `BeforeValidator` with an optional `Literal` accepts `Sum`
and refuses `mode`, and how the listed schema shows it.

`_target_column` gets the keyword `ignore_case: bool = False`, passed on to
`_editable_column`; the new tool passes `True`, the old tools keep exact case until step 4.
When no column matches, `_target_column` names what the name is instead:

- a set of the datasource (`_find_set` from `field_lookup`): `'X' is a set. This tool changes
  fields, calculated fields, groups and bins; change a set with tableau_modify_set.`
- a parameter (`_find_column_in_ds` on `_parameters_ds(root)`, ignoring case): `'X' is a
  parameter. ... change a parameter with tableau_modify_parameter.`
- otherwise today's `Field 'X' not found.`

## HOW

- The hidden refusal text is the one of today's `tableau_hide_field` (`_sheets_using`, at
  most `_MAX_SHEETS` names); move it into a small helper both tools call, so it isn't
  duplicated.
- The aggregation and geographic maps become module constants both the old and the new tool
  use.

## ALGORITHM

```
if all given property values are None: raise ToolFailure("Give at least one property to change: new_name, description, ...")
tree = _parse_workbook_for_edit; ds, _ = _find_datasource; col = _target_column (ignore case)
parts = []; renamed = _rename_field(...) if new_name is not None  -> part "name 'old' → 'new'"
apply description, hidden (refusal via _sheets_using), aggregation, role (+type), geo_role, each -> one part
_store_workbook once
return _reply(f"Changed field '{label}': {', '.join(parts)}.", _also("updated", [copies, actions]), kept note, untouched note)
```

Part texts: `name 'Tax' → 'VAT'`, `description added|changed|removed|unchanged`,
`hidden no → yes`, `aggregation sum → avg`, `role measure → dimension`,
`geographic role (not set) → state`; `(unchanged)` after the value when old equals new. Old
values are read back through the maps (XML value → lower-case key, unknown values as stored,
missing as `(not set)`; role missing = `dimension`). The description is named by what
happened, not by its text: descriptions can be long, and the reply would repeat the input.

Notes: `Kept 'Tax' in the link of action 'Open': another datasource on its sheets has a field
of that name.` and `Not changed: 'Tax' in dashboard 'Dash', story 'Story 1'.`

## DATA

The reply string; nothing else changes shape.

## TESTS (write first)

Added to `tests/tools/test_field_properties.py`, next to the old-tool tests (it mirrors
`tools/field_properties.py`; no new test file):

- Each property alone, several at once (one reply naming each), a refused one (hide a field a
  sheet uses, together with a rename) leaves the cached workbook unchanged.
- No property given, an unknown input (`hiden=True`), an invalid value (`aggregation="mode"`),
  `Sum` accepted, an empty description removes `<desc>`, a field name in other letter case.
- Rename through the tool: reply names the copies and actions; kept placeholder and untouched
  web page are named in the reply.
- Rename of a field stored only as a raw connection column (`cust_rgn_cd`): the datasource
  gets one `<column>` with the new caption, the raw column is unchanged, a second call finds
  that column again.
- Rename of a group and of a bin through the tool.
- A set name and a parameter name as `field_name`: refused with the set and the parameter
  message above; the cached workbook is unchanged.
- The two-datasource and unknown-field errors of the existing old-tool tests in that file,
  for the new tool.

Other tests:

- `tests/test_mcp_client.py` and `tests/test_server.py`: `EXPECTED_TOOL_COUNT = 81`.
- Schema cases: new `tests/schema_cases/cases_field_properties.py` (registered in
  `all_cases.py`) with one case per property, named `set_field_properties-<what>`, and a
  rename case with an action. `reply_cases_fields.py`: add a rename reply case.
- Snapshots: regenerate `tests/tool_snapshot.json`, `tests/description_snapshot.json`
  (`UPDATE_TOOL_SNAPSHOT=1`) and `tests/reply_snapshot.json` (`UPDATE_REPLY_SNAPSHOT=1`), then
  review the diff (only the new tool and the new cases) and rerun without the variables.
  Raise `AVERAGE_LIMIT` / `LONGEST_LIMIT` in `tests/schema_cases/test_reply_snapshot.py` only
  if the rename reply needs it, to measured size plus 10 %.
- `TOOL_LIST_LIMIT` (`tests/test_mcp_client.py`): the five old tools still count, so 81
  tools may not fit under 88,000. Measure the 81-tool list; if it is over, raise the limit
  to the measured size rounded up to the next 1,000, with a comment that step 4 sets it back
  to 88,000 once the five old tools are removed.
- All tests of the old tools keep passing unchanged.

Slow or integration tests: `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`,
`tests/schema_cases/` (schema, pair and reply snapshot tests).
