# Step 3: Parameter, set and custom SQL readers in `describe/datasources.py`

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 3 only. Like step 2, split
the reading of `tableau_list_parameters`, `tableau_list_sets` and `tableau_list_custom_sql`
from their formatting. No tool reply changes. Tests first. One commit. If
`describe/datasources.py` would pass 600 lines, put these readers into a new
`describe/datasource_parts.py` instead.

## WHERE

- Change `src/tableau_local_mcp/describe/datasources.py`.
- Change `src/tableau_local_mcp/tools/parameters.py`, `src/tableau_local_mcp/tools/sets.py`,
  `src/tableau_local_mcp/tools/custom_sql.py`.

## WHAT

```python
@dataclass(frozen=True)
class ParameterInfo:
    caption: str            # caption, else internal name
    internal: str
    datatype: str
    value: str | None       # None when the column has no value attribute
    domain: str             # param-domain-type, "" when missing
    range_min: str          # "" when missing
    range_max: str
    step: str               # granularity, "" when missing
    values: list[str]       # list values in file order

@dataclass(frozen=True)
class SetInfo:
    caption: str
    internal: str
    form: str               # "manual", "top", "bottom", "bin", or the groupfilter function
    members: list[str] | None   # manual sets only, else None
    mixed: bool             # a manual set that also holds ranges
    count: str              # top/bottom N
    field: str              # top/bottom: level; bin: expression (stored references)
    by_field: str           # top/bottom: ranking expression
    size: str               # bin size

@dataclass(frozen=True)
class CustomSql:
    name: str               # relation name, "unnamed" when missing
    label: str              # connection label via _connection_label, "" with one connection
    sql: str

@dataclass(frozen=True)
class InitialSql:
    label: str
    text: str               # only the tool shows it, and only with show_initial_sql

def _read_parameters(params_ds: etree._Element) -> list[ParameterInfo]: ...
def _read_sets(ds: etree._Element) -> list[SetInfo]: ...
def _read_custom_sql(ds: etree._Element) -> tuple[list[CustomSql], list[InitialSql]]: ...
```

Move the reading parts: `_range_text`'s inputs, `_step`, `_list_values` (`tools/parameters.py`);
`_manual_values` and the branches of `_set_line` (`tools/sets.py`); the query and Initial SQL
collection of `_datasource_section` (`tools/custom_sql.py`). Formatting stays in the tools:
`_parameter_line`, `_parameter_details`, `_set_line`, `_set_details`, the section lines.

## HOW

- `tools/parameters.py` keeps finding the Parameters datasource as today
  (`.//datasource[@name='Parameters']`) and passes it to `_read_parameters`; the tool formats
  `ParameterInfo` into the same lines as today.
- `tools/sets.py` formats `SetInfo` into the same lines as today; `form == "manual"` covers
  the forms `members`, `single` and `mixed` of `_set_form`.
- `tools/custom_sql.py` formats `CustomSql` and `InitialSql` exactly as today. Connection
  labels come only through `datasource_info._connection_label`.

## ALGORITHM

```
_read_sets(ds):
    for s in _sets(ds):
        if _set_form(s) in ("members","single","mixed"): manual with members
        elif groupfilter function "end": top/bottom, count, level, ranking (old attrs as fallback)
        elif "bucket": bin, expression, size
        else: form = function or "no definition"
```

## DATA

Document order everywhere, as the tools use today. The command sorts later (D11).

## TESTS

- `tests/describe/test_describe_datasources.py`: `_read_parameters` (range with step, list in
  file order, no value), `_read_sets` (manual, mixed, top N, bin, older attribute form),
  `_read_custom_sql` (two connections get labels, a repeated query once, Initial SQL text read,
  a caption holding a password is hidden in the label).
- Existing parameter, set and custom SQL tool tests pass unchanged.
- Slow or integration tests: none.
