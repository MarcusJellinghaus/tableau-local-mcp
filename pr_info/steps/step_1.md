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
  `extract_values` → `formula_fields` and `formula_text` in the import paragraph

## WHAT

```python
@dataclass(frozen=True)
class ExtractColumn:
    """A field's column in the extract."""
    label: str          # the field's caption, shown in the reply
    table: TableName    # e.g. TableName("Extract", "Extract")
    column: str         # the extract column, e.g. "Region"

def _extract_columns(ds: etree._Element, entry: str) -> dict[str, tuple[TableName | None, str]]:
    """Internal name -> (table, extract column), from the metadata records of the ds's hyper connection for `entry`; table None when no relation names it."""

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
  `TableName(a, b)`. No such relation → table `None`; no guessed table name. `_extract_column`
  refuses only when the field it resolves to has table `None` (no-table refusal under DATA), so
  one record without a relation doesn't break the other fields.
- `field` matches a caption, an internal name (bracketed or not) or a bare extract column, the
  form the same-name refusal lists; `table_name` narrows by the table's unescaped name.
- Step 3 calls `_extract_column` from the tool; nothing else calls it.

## ALGORITHM

```
mapped = {ds: _extract_columns(ds, entry) for ds in root.findall("./datasources/datasource")}
no datasource with non-empty columns → no-datasource refusal
hits = []                                            # (ds, _Field, (table, column) | None)
for ds, columns in mapped.items():
    if not columns and ds.get("name") != _PARAMETERS: continue
    for f in _known_fields(ds):
        col = columns.get(f.name)
        if field in (f.caption, f.name, _unbracket(f.name)) or (col and col[1] == field):
            if (table_name is None or col is None or col[0] is None
                    or col[0].name.unescaped == table_name):
                hits.append((ds, f, col))
found = {col for _, _, col in hits if col}
1 → table None: no-table refusal; else ExtractColumn(caption, *col)
>1 → same-name refusal listing the bare extract columns (tables named for a column in several)
a Parameters hit → parameter refusal; any other hit → not-stored refusal; none → unknown, list captions
```

## DATA

Refusal messages (each a `ToolFailure`, no `Error:` prefix):

- not stored: `'<field>' is a calculated field, bin, group or set: its values aren't stored in the
  extract. See tableau_list_calculated_fields.`
- parameter: `'<field>' is a parameter, not a field of the extract. See tableau_list_parameters.`
- unknown: `No field '<field>' in extract '<entry>'. Available: <captions of the mapped fields>`
- same name: `'<field>' names several columns of the extract; pass one of them as field:
  <bare column names>` (decision 16: exactly the form `field` accepts). A column name that is in
  several tables is written `<column> (tables <t1>, <t2>)`, and the message ends
  `; for those, pass table_name too`.
- no table: `'<field>': the extract doesn't say which table holds its column '<column>'.`
- no datasource: `No datasource of the workbook uses extract '<entry>'; its fields can't be
  found.` Raised when no datasource has a hyper connection whose `dbname` matches `entry`,
  before any field matching, so the unknown-field message never shows an empty list.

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
- the not-stored refusal, parametrized over its four cases with the same message: calculated
  field, bin (`calculation class='bin'`), group (`calculation class='categorical-bin'`) and set
  (`<group>`)
- refusals: parameter, unknown field (lists the available captions), same caption in two
  datasources of the same extract (lists the columns)
- no datasource's hyper connection `dbname` matches the entry: the no-datasource refusal, not
  the unknown-field one
- the same-name refusal round trip: take each column listed in the message and pass it back as
  `field` (with `table_name` for a column the message lists in several tables); each resolves
  to its own `ExtractColumn`
- a metadata record whose `parent-name` matches no `<relation>`: that field gets the no-table
  refusal, and another field of the same datasource still resolves

Slow or integration tests: none.
