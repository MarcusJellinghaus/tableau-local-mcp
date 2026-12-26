# Step 4: `tableau_list_fields`: groups overview, `name` details

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_4.md`). Implement
> step 4 only:
> 1. Add `name` to `DatasourceSelector` and shorten its `datasource_name` description.
> 2. Write the shared test workbook builder and the size-budget test file, then the tests
>    of `tableau_list_fields`.
> 3. Rewrite the reply of `tableau_list_fields` with `_fit_groups` / `_fit` from
>    `reply_stop.py`.
> 4. Update the tests that check today's Markdown, the tool docstring, `README.md` and
>    `tests/tool_snapshot.json`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/models_common.py`
- Modified: `src/tableau_local_mcp/tools/workbook.py`
- Modified: `src/tableau_local_mcp/field_columns.py` (`_datasource_fields`, `_field_labels`;
  module docstring widened to say it also collects a datasource's fields)
- Modified: `tests/test_field_columns.py` (or a new `tests/test_field_columns_labels.py` if
  it would pass 600 lines): `_field_labels` with equal captions
- New: `tests/compact_workbook.py`, `tests/tools/test_reply_sizes.py`,
  `tests/tools/test_list_fields_compact.py`
- Modified: the tests asserting today's list_fields table (`tests/tools/test_workbook.py`,
  `tests/tools/test_sample_fields.py`, `tests/test_mcp_client.py`, and others found by
  searching for `tableau_list_fields` and `Total fields`)
- Modified: `tests/tool_snapshot.json` (regenerate with env var `UPDATE_TOOL_SNAPSHOT=1`,
  review the diff, rerun without it), `README.md` (the `tableau_list_fields` line)

## WHAT

`models_common.py`:
```python
class DatasourceSelector(BaseModel):
    filepath: WorkbookPath
    datasource_name: str | None = Field(default=None, description="Datasource name (auto-selected if only one)")
    name: str | None = Field(default=None, description="Show details of the items whose caption or internal name contains this text")
```

`tools/workbook.py`:
```python
def _format_of(col: etree._Element) -> str: ...      # "" or the format, without the leading '*'
def _is_calculated(col: etree._Element) -> bool: ...
def _field_details(key: str, col: etree._Element, label: str) -> str: ...
```

`field_columns.py` (core, so that step 5's `tools/calc_fields.py` can use both too; tool
modules may not import each other). Not `datasource_info.py`: it sits in the same
import-linter layer as `xml_helpers`, and siblings of a layer may not import each other,
while `field_columns` sits one layer above `xml_helpers` and `formula_text`:
```python
def _datasource_fields(ds: etree._Element) -> dict[str, etree._Element]: ...   # today's collection loop of tableau_list_fields, moved unchanged (_field_candidates, _field_column, _unbracket)
def _field_labels(fields: dict[str, etree._Element]) -> dict[str, str]: ...  # caption, "caption [key]" when captions are equal
```
Remove the `_field_candidates` / `_field_column` imports from `tools/workbook.py` if
nothing else there uses them.

## HOW

- Import `_fit`, `_fit_groups` and `_matches` from `reply_stop`, and
  `_datasource_fields`, `_field_labels` from `field_columns`.
- The docstring says:
  - without `name`: names grouped by role and type, calculated fields in their own groups,
    one number-format line;
  - with `name`: each matching field with its internal name;
  - formulas are in `tableau_list_calculated_fields`.

## ALGORITHM

```
fields = _datasource_fields(ds); labels = _field_labels(fields)
if name: matches = keys where _matches(name, caption, key)
    no match -> "No field in '<ds>' matches '<name>'."
    return _fit([_field_details(...) for matches], head=f"{ds_caption}: {len(matches)} of {n} fields match '{name}'", hint="name")
groups: key "<calculated >?<role>s, <datatype>" -> labels in field order
head = f"{ds_caption}: {n} fields" + ("\nnumber formats: #,##0 (120), 0.0% (3)" when any format)
return _fit_groups(groups, head=head, hint="name")
```

## DATA

Overview:
```
Sales: 243 fields
number formats: #,##0 (12), 0.0% (3)
measures, real (201): Amount, Field Number 0, …
dimensions, string (1): Region
calculated measures, real (40): Profit Ratio, …
```
Details, one line per field:
`Profit Ratio: internal [Calculation_1], calculated measure, real, format 0.0%`.
A field without a format has no `format` part. The internal name is shown as stored
(bracketed).

## TESTS

`tests/compact_workbook.py`: `build_compact_workbook(path: Path, fields: int = 203, calcs: int = 40, sheets: int = 10) -> Path`.
- It writes one datasource "Sales" from an XML string: `Amount`, `Region`, `Order Date`,
  `Field Number <i>`, 40 calculated measures (some with a default format), a bin and a
  group of `Region`, two sets (manual with 12 members, Top N) and two parameters (range,
  list with 12 values).
- It then adds `sheets` worksheets through `tableau_create_worksheet`, rows `Region`,
  cols `Field Number <i>`.
- Later steps extend it only where their tool needs more (filters, tooltips, actions,
  a dashboard, a story).

`tests/tools/test_reply_sizes.py`:
- a table `tool → (callable, input model, extra fields, budget)`;
- one parametrised test asserting `len(reply) <= budget`;
- this step adds the `tableau_list_fields` row: measure the implemented size, set the
  budget to about +10 %.

`tests/tools/test_list_fields_compact.py`:
- the overview names every field of a small workbook and gives the total;
- the details of one field are complete (internal name, role, type, calculated, format);
- `name` narrows: nothing about non-matching fields; several matches show each;
  "Sales" also finds "Sales Band"; no match is a normal reply;
- 2,003 fields: the reply ends after a complete name with `N of 2003 shown, filter by
  name`, is at most `STOP_CHARS` long, and the smallest group comes first;
- equal captions show the internal names; a name with a comma is quoted.

Precondition: `tests/test_mcp_client.py::test_tool_list_size_budget` must pass with the
limit unchanged. If it doesn't pass after the shorter `datasource_name` text, write one
line to `pr_info/.blocked.txt` and stop.

Slow or integration tests: none.
