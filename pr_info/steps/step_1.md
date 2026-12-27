# Step 1: find a field's column in the extract

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only.
> Write the tests first, then the code. Create `src/tableau_local_mcp/extract_values.py` with
> `_extract_column` and `ExtractColumn` as described below, add the module to `.importlinter` and
> `docs/architecture/architecture.md`, and make all project checks pass. One commit.

## WHERE

- New: `src/tableau_local_mcp/extract_values.py`
- New: `tests/test_extract_values.py`
- Change: `.importlinter`: the line `hyper_engine | worksheet_view` becomes
  `hyper_engine | worksheet_view | extract_values`
- Change: `docs/architecture/architecture.md`: one bullet for `extract_values.py` in the core
  module list (finding a field's extract column; the values queries follow in step 2), and
  `extract_values` → `formula_fields`, `formula_text` and `workbook_io` in the import paragraph

## WHAT

```python
@dataclass(frozen=True)
class ExtractColumn:
    """A field's column in the extract."""
    label: str          # the field's caption, shown in the reply
    table: TableName    # e.g. TableName("Extract", "Extract")
    column: str         # the extract column, e.g. "Region"

def _extract_columns(ds: etree._Element, entry: str) -> dict[str, tuple[TableName, str]]:
    """Internal name -> (table, extract column), from the metadata records of the ds's hyper connection for `entry`."""

def _extract_column(
    root: etree._Element, entry: str, field: str, table_name: str | None
) -> ExtractColumn:
    """The extract column `field` names; raises ToolFailure with the refusal otherwise."""
```

## HOW

- Imports: `_known_fields`, `_PARAMETERS` from `formula_fields`; `_unbracket`, `_split_chain`
  from `formula_text`; `TableName` from `tableauhyperapi`; `ToolFailure` from
  `mcp_coder_utils.tool_wrapper`.
- `_extract_columns`: for each `extract/connection[@class='hyper']` (and a top-level
  `connection[@class='hyper']`) of `ds` whose `dbname`, backslashes as `/`, equals `entry`:
  map each `metadata-records/metadata-record[@class='column']` `local-name` to
  (`table`, `remote-name`). The table comes from the `relation` (any depth, `.iter("relation")`)
  whose `name` is the unbracketed `parent-name`: its `table` attribute `[a].[b]` →
  `TableName(a, b)`. No such relation → `TableName("Extract", <parent-name unbracketed>)`.
- Step 3 calls `_extract_column` from the tool; nothing else calls it.

## ALGORITHM

```
hits = []                                            # (ds, _Field, (table, column) | None)
for ds in root.findall("./datasources/datasource"):
    columns = _extract_columns(ds, entry)
    if not columns and ds.get("name") != _PARAMETERS: continue
    for f in _known_fields(ds):
        col = columns.get(f.name)
        if field in (f.caption, f.name, _unbracket(f.name)) or (col and col[1] == field):
            if table_name is None or col is None or col[0].name.unescaped == table_name:
                hits.append((ds, f, col))
found = {col for _, _, col in hits if col}
1 → ExtractColumn(caption, *col); >1 → same-name refusal listing the extract columns
a Parameters hit → parameter refusal; any other hit → not-stored refusal; none → unknown, list captions
```

## DATA

Refusal messages (each a `ToolFailure`, no `Error:` prefix):

- not stored: `'<field>' is a calculated field, bin, group or set: its values aren't stored in the
  extract. See tableau_list_calculated_fields.`
- parameter: `'<field>' is a parameter, not a field of the extract. See tableau_list_parameters.`
- unknown: `No field '<field>' in extract '<entry>'. Available: <captions of the mapped fields>`
- same name: `'<field>' names several columns of the extract; use one of: <"table"."column" list>`
  (decision 16: these columns are also accepted by `field`)

## TESTS

`tests/test_extract_values.py`, XML only (`etree.fromstring`, plus the `.twb` read from the
sample `tests/sample_workbooks/basic/demo.twbx` with `zipfile`):

- sample: `Region`, `[Region]` → `"Extract"."Extract"`, column `Region`; the federated
  connection's records (parent `[demo.csv]`) are not used
- a renamed field: a column with `caption='Item'` for `[Product]` → found by `Item`, label `Item`,
  column `Product`; and by the extract column `Product`
- a field whose `local-name` differs from its `remote-name` (e.g. `[ID (People)]` → `ID`)
- an extract with two tables (relations in a `collection`): each field finds its own table;
  `table_name` narrows a name both tables have
- `dbname` with backslashes matches the entry
- refusals: calculated field, set (`<group>`), parameter, unknown field (lists the available
  captions), same caption in two datasources of the same extract (lists the columns)

Slow or integration tests: none.
