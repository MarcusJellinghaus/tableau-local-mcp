# Step 1: `tableau_modify_calculated_field` — find the field, datatype, new formula

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) of issue
#116. Write the tests first, then the code. Copies (step 2) and the self-reference check
(step 3) are not part of this step. One commit with tests, code and the bookkeeping below.

## WHERE

- `src/tableau_local_mcp/formula_fields.py`: add `_is_calculated_field`
- `src/tableau_local_mcp/tools/calc_fields.py`: add `ModifyCalculatedFieldInput`,
  `_find_calculated_field`, `tableau_modify_calculated_field` (after the add tool, before the
  remove tool)
- Bookkeeping that a newly registered tool needs, or the suite fails:
  - `tests/test_server.py`, `tests/test_mcp_client.py`: `EXPECTED_TOOL_COUNT = 81`
  - `tests/tool_snapshot.json`: regenerate with env var `UPDATE_TOOL_SNAPSHOT=1`
    (`run_pytest_check(extra_args=["tests/test_tool_snapshot.py"], env_vars={...})`), review the
    diff (only the new tool added), rerun without the variable
  - `tests/test_failed_calls.py`: a `pytest.param` in `CASES` with setup `[]`, args
    `{"datasource_name": "Sales", "field_name": "Region", "new_formula": "1"}` (Region is a
    plain column of `RICH_TWB`), `expected=None`, id `modify_calc_not_calculated`
  - `tests/test_project_dir.py`: `EXTRA_ARGS["tableau_modify_calculated_field"] =
    {"new_formula": "1"}` (the formula check runs before the path check)
  - `tests/schema_cases/cases_datasource.py`: one `Case` beside
    `remove_calculated_field-profit_ratio`, which shows that `Profit Ratio` is a calculated
    field of the base workbook: `"modify_calculated_field-profit_ratio"`,
    `{"field_name": "Profit Ratio", "new_formula": "[Amount] * 2"}`, xpath
    `{_SALES}/column[@caption='Profit Ratio']/calculation[@formula='[Amount] * 2']`. The file
    has 588 lines; keep the case within the 600-line limit.

## WHAT

```python
# formula_fields.py
def _is_calculated_field(ds: etree._Element, elem: etree._Element) -> bool:
    """A direct <column> of ds whose <calculation> has class='tableau'."""

# tools/calc_fields.py
class ModifyCalculatedFieldInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(default=None, description=...)  # as AddCalculatedFieldInput
    field_name: str = Field(..., description="Caption or internal name of the calculated field", min_length=1)
    new_formula: str = Field(..., description=..., min_length=1)
    new_datatype: Literal["string", "integer", "real", "boolean", "date", "datetime"] | None = Field(
        default=None, description="If omitted, the type stays. Only integer <-> real can change.")

def _find_calculated_field(ds: etree._Element, field_name: str, ds_caption: str) -> _Field: ...

@mcp.tool(name="tableau_modify_calculated_field", annotations=ToolAnnotations(
    title="Change a Calculated Field's Formula", readOnlyHint=False, destructiveHint=False,
    idempotentHint=True, openWorldHint=False))
async def tableau_modify_calculated_field(params: ModifyCalculatedFieldInput) -> str: ...
```

## HOW

- Imports in `calc_fields.py` from `formula_fields`: `_Field`, `_is_calculated_field`,
  `_known_fields`, `_match`, `_resolve_formula`, `_shown_formula`; from `formula_text`:
  `_escape_name`, `_is_name_chain`. `typing.Literal`.
- The docstring (sent to clients without `Args:`/`Returns:`/`Raises:`) says: only the formula
  and, if given, the datatype change; internal name, caption and all other settings stay; the
  formula is checked like in the add tool (references by caption or internal name); a change
  of the aggregation level is not detected; aliases, filter values and colours naming old
  results aren't adjusted; extract values aren't touched; new fields referenced in the formula
  may be missing from a sheet's dependencies; call `tableau_save_workbook` afterwards. This
  matches the "Known limits" list in `summary.md`.

## ALGORITHM

```
_find_calculated_field:
  calcs = [f for f in _known_fields(ds) if _is_calculated_field(ds, f.elem)]
  refs  = [_escape_name(field_name)] + ([field_name] if _is_name_chain(field_name) else [])
  for ref in refs: hits = _match(calcs, ref); 1 hit -> return; >1 -> ToolFailure listing h.name
  if any(_match(_known_fields(ds), ref) for ref in refs): ToolFailure "isn't a calculated field"
  ToolFailure "unknown field"

tool:
  _check_formula(new_formula); tree = _parse_workbook_for_edit; ds, ds_caption = _find_datasource
  field = _find_calculated_field(...); col = field.elem; calc = col.find("calculation")
  current = col.get("datatype", ""); new = params.new_datatype
  if new not in (None, current) and {current, new} != {"integer", "real"}: ToolFailure (see DATA)
  old_shown = _shown_formula(root, ds, calc.get("formula", ""))
  resolved, warnings = _resolve_formula(root, ds, new_formula)
  calc.set("formula", resolved); if new: col.set("datatype", new)
  _store_workbook; return reply
```

## DATA

- `_find_calculated_field` returns the `_Field` (its `elem` is the `<column>`).
- Error texts (no `Error:` prefix):
  - several: `"'{field_name}' matches several calculated fields in datasource '{ds_caption}':
    [a], [b]. Use the internal name."`
  - not calculated: `"'{field_name}' in datasource '{ds_caption}' isn't a calculated field;
    only a calculated field's formula can be changed."`
  - unknown: `"Unknown field '{field_name}' in datasource '{ds_caption}'."`
  - datatype: `"'{caption}' is {current}; only a change between integer and real is possible.
    To make it {new}: if the field isn't used, remove it and add it again; if it is used, add a
    new field and swap it in."`
- Reply:
  ```
  Changed calculated field '{caption}' in datasource '{ds_caption}':

  - **Internal:** `[Calculation_1]`
  - **Old formula:** `[Amount] / 1.19`
  - **New formula:** `[Amount] / 1.07`        (via _shown_formula on the resolved text)
  - **Type:** real                            (or "real → integer" when it changes)
  - **Warning:** ...                          (one line per _resolve_formula warning)

  **Important:** Call `tableau_save_workbook` to persist this change to disk.
  ```

## TESTS

New `tests/tools/test_calc_field_modify.py` (fixtures `sample`, `run_tool` from the conftests;
build fields with XML replacements as `tests/llm_test_setups.py` and
`tests/tools/test_calc_field_formulas.py` do). Each error case asserts the cached workbook is
unchanged (`etree.tostring` before/after) and the message has no `Error:` prefix.

- A field `Net Amount` (`[Amount] / 1.19`) used on a sheet, in another formula and in a
  filter: new formula `[Amount] / 1.07` → same internal name, new formula stored, reply holds
  old and new formula; after save `check_workbook(path, SAMPLE) == []`.
- The same with a Tableau-style internal name (`[Calculation_0000000000000000001]`).
- `field_name` by caption, by internal name with brackets, ignoring case.
- A calculated field sharing its caption with a raw field and with a set: the calculated
  field is changed.
- Two calculated fields with the same caption: error listing both internal names.
- Description, default format and `hidden` are kept (the column's other attributes and
  children are unchanged except `formula`).
- A table calculation keeps its `<table-calc>`.
- References in the new formula by caption are written by internal name; an unknown field or
  an unclosed bracket in the formula: error, workbook unchanged.
- Unknown field; a raw field; a bin; a group: error, workbook unchanged.
- `integer` → `real` and `real` → `integer` change the column's datatype, role and type stay;
  the current datatype is accepted; `real` → `string` is refused; without `new_datatype` the
  reply shows the stored type.
- Same formula as before: success.
- A new formula that references a field of a datasource that lists no physical fields: the
  reply contains the `**Warning:**` line from `_resolve_formula`.

Bookkeeping tests touched: `tests/test_server.py`, `tests/test_mcp_client.py`,
`tests/test_tool_snapshot.py` (snapshot), `tests/test_failed_calls.py`,
`tests/test_project_dir.py`, `tests/schema_cases/test_schema_cases.py`.

Slow or integration tests: none (`tests/test_mcp_client.py` runs in the normal suite).
