# Step 3: `tableau_set_field_properties` replaces the five field property tools

Read `pr_info/steps/summary.md` first. Step 2 provides `_rename_field` and `_Renamed`.

Removing a tool breaks every test, count and snapshot that names it, so they all change in
this one step.

## LLM prompt

> Implement step 3 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_3.md`:
> replace the five tools in `tools/field_properties.py` by `tableau_set_field_properties`,
> update the messages that name `tableau_hide_field`, and adapt every test, count, schema case
> and snapshot that names the old tools. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/tools/field_properties.py`
- `src/tableau_local_mcp/field_lookup.py` (`_check_sheet_fields` message)
- `src/tableau_local_mcp/checks/report.py` (`HINTS["hidden-field"]`)
- Tests: new `tests/tools/test_set_field_properties.py`, new
  `tests/schema_cases/cases_field_properties.py`, and the files listed under TESTS.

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

Removed: the five tools and their input models. Kept: `_target_column` (now
`_editable_column(..., ignore_case=True)`), `_sheets_using`, `_MAX_SHEETS`, the aggregation
and geographic maps.

## HOW

- Messages: `_check_sheet_fields` → `Unhide it first with tableau_set_field_properties
  (hidden=false).`; `HINTS["hidden-field"]` → `tableau_set_field_properties with hidden=false`.
- The hidden refusal text stays as today (`_sheets_using`, at most `_MAX_SHEETS` names).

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
missing as `(not set)`; role missing = `dimension`).

Notes: `Kept 'Tax' in the link of action 'Open': another datasource on its sheets has a field
of that name.` and `Not changed: 'Tax' in dashboard 'Dash', story 'Story 1'.`

## DATA

The reply string; nothing else changes shape.

## TESTS (write first)

New `tests/tools/test_set_field_properties.py`:

- Each property alone, several at once (one reply naming each), a refused one (hide a field a
  sheet uses, together with a rename) leaves the cached workbook unchanged.
- No property given, an unknown input (`hiden=True`), an invalid value (`aggregation="mode"`),
  `Sum` accepted, an empty description removes `<desc>`, a field name in other letter case.
- Rename through the tool: reply names the copies and actions; kept placeholder and untouched
  web page are named in the reply.
- The two-datasource and unknown-field errors of today's `test_field_properties.py`.

Adapt (replace old tool calls by the new tool, same checks):

- `tests/tools/test_field_properties.py` (or fold into the new file and delete it),
  `tests/tools/test_sample_fields.py`, `tests/tools/test_sample_field_lookups.py`,
  `tests/tools/test_hidden_fields.py` (message text), `tests/tools/test_measure_prefixes.py`
- `tests/test_mcp_client.py` (`EXPECTED_TOOL_COUNT = 76`, the `description` property check now
  on `tableau_set_field_properties`), `tests/test_server.py` (`EXPECTED_TOOL_COUNT = 76`),
  `tests/test_xml_helpers.py`, `tests/test_tool_failures.py`, `tests/describe_samples.py`
- `tests/checks/test_check_hints.py`, `tests/checks/test_check_field_forms.py`
- Schema cases: move the hide, description, aggregation, role and geo role cases out of
  `tests/schema_cases/cases_datasource.py` into the new `cases_field_properties.py` (registered
  in `all_cases.py`), named `set_field_properties-<what>`; add a rename case with an action.
  `reply_cases_fields.py`: the role reply and the two save cases use the new tool; add a
  rename reply case.
- Snapshots: regenerate `tests/tool_snapshot.json`, `tests/description_snapshot.json`
  (`UPDATE_TOOL_SNAPSHOT=1`) and `tests/reply_snapshot.json` (`UPDATE_REPLY_SNAPSHOT=1`), then
  review the diff and rerun without the variables. Raise `AVERAGE_LIMIT` / `LONGEST_LIMIT` in
  `tests/schema_cases/test_reply_snapshot.py` only if the rename reply needs it, to measured
  size plus 10 %.
- The tool list stays under `TOOL_LIST_LIMIT` (`tests/test_mcp_client.py`).

Slow or integration tests: `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`,
`tests/schema_cases/` (schema, pair and reply snapshot tests).
