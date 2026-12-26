# Step 7: `tableau_list_parameters`: own input, one line per parameter

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_7.md`). Implement
> step 7 only:
> 1. Give `tableau_list_parameters` its own input model with `name`, and write the tests.
> 2. Rewrite its reply: one line per parameter, and for `name` all values and the
>    internal name.
> 3. Update the old Markdown tests, the docstring, `README.md` and
>    `tests/tool_snapshot.json`, and add a row to `tests/tools/test_reply_sizes.py`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/parameters.py` (514 lines; must stay below 600)
- New: `tests/tools/test_parameters_compact.py`
- Modified: `tests/tools/test_parameters.py` and other tests asserting `# Workbook
  Parameters` or `**Allowed Values:**`; `tests/tool_snapshot.json` (regenerate with
  `UPDATE_TOOL_SNAPSHOT=1`); `tests/tools/test_reply_sizes.py`; `README.md`

## WHAT

```python
class ListParametersInput(BaseModel):
    """Input for listing a workbook's parameters."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath                       # no path validator of its own
    name: str | None = Field(default=None, description=<same text as DatasourceSelector.name>)

def _parameter_line(col: etree._Element) -> str: ...
def _parameter_details(col: etree._Element) -> str: ...
```

`ReadWorkbookInput` stays for `tableau_read_workbook_structure`. Remove the
`ReadWorkbookInput` import from `parameters.py` if nothing else there uses it.

## HOW

- `tableau_list_parameters(params: ListParametersInput)`.
- `_fit`, `_wrap` and `_matches` come from `reply_stop`.
- The parameter caption stays the identifier for the other parameter tools.

## ALGORITHM

```
params_ds missing -> _NO_PARAMETERS; no columns -> today's message
cols = params_ds.findall("column")
if name: matches by _matches(name, caption, internal name); no match -> normal reply
    return _fit([_parameter_details(c) for matches], head=..., hint="name")
return _fit([_parameter_line(c) for cols], head=f"{len(cols)} parameters", hint="name")
```

## DATA

- range: `Discount: real, 0.2, range 0 to 1 step 0.1`;
- list: `Region Choice: string, "East", list of 12 values`;
- all values: `Label: string, "x"`.

Details: `Discount: internal [Parameter 1], real, current 0.2, domain range, range 0 to 1,
step 0.1`; for a list, then `_wrap("values", all member values)`.

## TESTS

`tests/tools/test_parameters_compact.py`:
- the overview names every parameter;
- the details show all 12 values and the internal name;
- `name` narrowing, several matches, no match;
- the caption shown is accepted by `tableau_modify_parameter`;
- above the stopping point: ends after a complete line, `filter by name`;
- `tableau_read_workbook_structure` still refuses `name` (`extra="forbid"` on
  `ReadWorkbookInput`).

Add the `tableau_list_parameters` row to `tests/tools/test_reply_sizes.py`. The tool-list
size test must still pass with the limit unchanged; if it doesn't, write one line to
`pr_info/.blocked.txt` and stop.

Slow or integration tests: none.
