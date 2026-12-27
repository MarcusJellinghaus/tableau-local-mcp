# Step 3: the options of `tableau_describe_hyper_table`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) only.
> Write the tests first, then the code. Add `field`, `page` and `search` to `HyperTableInput`,
> wire them to `_extract_column` and `_values_reply` from `extract_values.py`, extend the tool
> description, regenerate both snapshots, measure the tool list, and make all project checks
> pass. One commit.

## WHERE

- Change: `src/tableau_local_mcp/tools/hyper.py`
- New: `tests/tools/test_hyper_values.py`
- Regenerate: `tests/tool_snapshot.json`, `tests/description_snapshot.json`
  (`UPDATE_TOOL_SNAPSHOT=1`, review the diff, rerun without it)
- Change only if needed: `TOOL_LIST_LIMIT` in `tests/test_mcp_client.py`

## WHAT

```python
class HyperTableInput(BaseModel):
    ...                                     # existing fields unchanged
    field: str | None = Field(default=None, description=...)
    page: int = Field(default=1, ge=1, description=...)
    search: str | None = Field(default=None, min_length=1, description=...)

    @model_validator(mode="after")
    def _options_need_field(self) -> "HyperTableInput": ...

def _pick_table(conn: Connection, schema: str, table_name: str | None) -> TableName:
    """The existing table choice of the describe tool, moved out unchanged."""
```

Parameter texts, short (the tool list has about 720 characters left):

- `field`: "Show this field's values instead of the columns: caption, internal name or extract
  column; for a .hyper the column."
- `page`: "Page of 20 values; needs field."
- `search`: "Only values containing this text, ignoring case; text fields; needs field."

Description addition (no word "SQL"; `test_describe_hyper_table_does_not_mention_sql`):
"With field: for a text or yes/no field its values, 20 at a time, most rows first; for a date or
number field the smallest and largest; with the number of different values. Values are the
stored ones, not aliases, from the whole extract: datasource and sheet filters are not applied.
For dashboard design, not for data analysis: no sums or other conditions."

## HOW

- `model_validator` (pydantic, already used with `field_validator` in other tools): `page > 1`
  or a `search` without `field` → `ValueError("page and search need field: ...")`. `page=1` is
  always accepted. `str_strip_whitespace` runs before `min_length`, so a search of only spaces is
  refused; check that with a scratch probe.
- Branch at the top of the tool's `with` block, after `_resolve_hyper_path` (so a `.twb` and a
  `.twbx` without an extract keep their existing messages):
  - `.twbx` (`entry` set): `root = _parse_workbook(params.filepath).getroot()`,
    `col = _extract_column(root, entry, params.field, params.table_name)`.
  - plain `.hyper`: `table = _pick_table(...)`; `field` must be a column of that table, else
    `ToolFailure` listing the columns; label and column are `field`.
  - `return _values_reply(conn, label, table, column, params.page, params.search)`.
- Without `field` the tool runs as today, through `_pick_table`.
- Keep `tools/hyper.py` under 600 lines.

## ALGORITHM

```
hyper_path, entry = _resolve_hyper_path(filepath, extract_name)
open Hyper connection
if field is None: existing reply (table from _pick_table)
if entry: col = _extract_column(workbook root, entry, field, table_name)
else:     table = _pick_table(...); check field in its columns; col = (field, table, field)
return _values_reply(conn, col.label, col.table, col.column, page, search)
```

## DATA

The reply is `_values_reply`'s text (summary, "Reply formats"). Errors: the existing ones, the
refusals of `_extract_column` and `_values_reply`, and the validation error naming `field`.

## TESTS

`tests/tools/test_hyper_values.py` (through `run_tool`, the `sample` fixture of
`tests/tools/conftest.py`, `make_twbx`, and a local helper for `.hyper` files with text columns):

- sample `demo.twbx`: `Region` lists its values with `values 1-N of N`; `Order Date` and
  `Amount` give a range; the field by internal name `[Region]` and by extract column
- a renamed field: `sample(("name='[Product]' role", "caption='Item' name='[Product]' role"))`,
  field `Item` → label `Item`, values of `Product`
- an extract with several tables in a `.twbx`: `field` finds its table without `table_name`
- a plain `.hyper`: `field` is a column; an unknown column lists the columns; several tables
  without `table_name` keep the existing refusal
- an unknown field lists the available fields
- a `.twb` and a `.twbx` without an extract: the existing messages, unchanged
- `page=2` or `search` without `field` → refused, message names `field`; `page=1` without
  `field` → the usual reply; a search of only spaces refused
- a calculated field added with `tableau_add_calculated_field` and not saved → the not-stored
  refusal
- without `field`, the reply is unchanged (existing tests in `test_hyper.py`,
  `test_hyper_compact.py`, `test_hyper_extracts.py` and `test_reply_sizes.py` keep passing)
- `test_mcp_client.py`: `test_describe_hyper_table_does_not_mention_sql` and
  `test_tool_list_size_budget` pass; raise `TOOL_LIST_LIMIT` only if the measurement is above it

Slow or integration tests: none.
