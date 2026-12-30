# Step 8 (C1): `tableau_add_calculated_field` with table calculations

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 5
(`add_calculated_field`) and this file. Implement step 8 only: tests first, then the
code, then make every check pass. One commit.

Joins `tableau_add_table_calculation` into `tableau_add_calculated_field`. 68 → 67 tools.

## WHERE

- `src/tableau_local_mcp/tools/calc_fields.py`: the joined tool, `_compute_using_refs`,
  `_write_compute_using`
- `src/tableau_local_mcp/tools/field_organization.py`: `tableau_add_table_calculation`
  and its model go
- `src/tableau_local_mcp/formula_text.py`: `_calls_table_calc`
- `tooltip_refs.py` (names `tableau_add_calculated_field` and `datatype`) and other texts
  naming the old tool, plus the chores of the summary

## WHAT

```python
class AddCalculatedFieldInput(BaseModel):  # extra="forbid", str_strip_whitespace
    filepath: WorkbookPath
    datasource_name: str | None = None
    field_name: str = Field(..., min_length=1, max_length=200)
    formula: str = Field(..., min_length=1)
    data_type: Literal["string", "integer", "real", "boolean", "date", "datetime"] = "real"
    compute_using: list[str] | None = None

def _compute_using_refs(ds: etree._Element, ds_caption: str, fields: list[str]) -> list[str]:
    """[ds].[name] refs of the fields, lookup ignoring case; unknown ones refused together."""
def _write_compute_using(calc: etree._Element, refs: list[str]) -> None:
    """Replace the <table-calc> of a <calculation>: one ordering-field or <order>s; [] removes it."""

# formula_text.py
def _calls_table_calc(formula: str) -> bool:
    """A table-calc call (RUNNING_, WINDOW_, RANK, INDEX, …) outside strings and comments."""
```

The description keeps "running total, rank, moving average, percent of total" and the
common function names.

## ALGORITHM

```
_check_formula; ds = _find_datasource; new = _prepare_new_field(...)
refs = _compute_using_refs(ds, caption, compute_using or [])   # before any insert
col: caption, data_type, name; integer/real → measure/quantitative, else dimension/nominal
<calculation class='tableau' formula=…>; if refs: _write_compute_using(calc, refs)
warning when compute_using is given and not _calls_table_calc(formula)
```

## DATA

Reply `Added calculated field '<caption>' (<internal>).` plus warnings, among them
"compute_using has no effect unless the formula, or a field it uses, is a table
calculation."

## TESTS

- New `tests/tools/test_compute_using.py`: one field → `ordering-field`; two → `<order>`s;
  a field name with a comma; unknown field refused, nothing inserted; the warning on a
  row-level formula; a table calc with `data_type='string'` becomes a dimension; a name
  over 200 characters refused for a table calculation.
- `tests/test_formula_text.py`: `_calls_table_calc` true for `RUNNING_SUM(SUM([A]))`, false inside a string or comment.
- Move the cases of `tests/tools/test_table_calc_formulas.py`,
  `test_field_organization*.py` that call `tableau_add_table_calculation`;
  `datatype` → `data_type` in calls of `tableau_add_calculated_field`.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py` (`_add_double`).
