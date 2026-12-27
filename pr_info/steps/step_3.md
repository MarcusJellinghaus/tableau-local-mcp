# Step 3: template, tree building and package bytes

## LLM prompt

Read `pr_info/steps/summary.md`, issue #144 (decisions 5, 6, 7, 11, 12) and this file.
Implement step 3 only, test first: add the template and the functions that build the workbook
tree and the package bytes to `src/tableau_local_mcp/tools/workbook_create.py`. Still no tool and
no registration. Run the project's checks, then make one commit.

To see the template's source, read `demo.twb` from `tests/sample_workbooks/basic/demo.twbx`
with a scratch probe (`.scratch/test_probe_144_template.py` that unzips it and fails with the
text; delete it afterwards). Copy the structure into `src/`; nothing in `src/` reads the sample.

## WHERE

- `src/tableau_local_mcp/tools/workbook_create.py`
- `tests/tools/test_workbook_create.py`

## WHAT

```python
_TEMPLATE: str  # the fixed parts of demo.twb, see below

def _new_id() -> str
def _build_workbook(
    caption: str, package_name: str, header: list[str], types: list[str], separator: str
) -> etree._ElementTree
def _package_bytes(twb_name: str, twb: bytes, csv_entry: str, csv_data: bytes) -> bytes
```

`_TEMPLATE` is `demo.twb` with the same declaration, build comment, root attributes
(`version` and `original-version` `18.1`, the sample's `source-build` and `source-platform`),
manifest entries and preferences, and:

- the datasource with its federated connection, one `named-connection` holding the `textscan`
  connection (`directory='Data'`, `password=''`, `server=''`), the `<relation>` with an empty
  `<columns character-set='UTF-8' header='yes' locale='en'>`, `<metadata-records>` holding only
  the capability record, `aliases`, the table column (`datatype='table'`), `layout`,
  `semantic-values`, `date-options`, and `<object-graph>` with one object whose
  `<properties context=''>` is empty;
- no `<extract>`, no `<properties context='extract'>`, no `<thumbnails>`, no field `<column>`
  (decision 11: roles are not written);
- one worksheet `Sheet 1` with an empty view (no shelves, dependencies, encodings or
  highlight) and its window with the sample's cards. Take the smallest form that
  `check_workbook` accepts, e.g. `<view><datasources /><aggregation value='true' /></view>`,
  `<panes>` with one pane (`breakdown`, `mark class='Automatic'`), empty `<rows />` and
  `<cols />`. If no such form passes `check_workbook`, write one line to `pr_info/.blocked.txt`
  and stop.

Attribute values that change per workbook are set by `_build_workbook`, not written into the
template string.

## ALGORITHM

```
tree = etree.parse(BytesIO(_TEMPLATE.encode("utf-8")), xml_parser())   # bytes: it has a declaration
ds_name, conn_name = "federated." + _new_id(), "textscan." + _new_id()
object_id = f"{package_name}_{uuid4().hex.upper()}"; stem = package_name.removesuffix(".csv")
set caption/name on datasource and named-connection, filename on the textscan connection,
    relation connection/name/table=f"[{stem}#csv]", columns separator, capability parent-name and field-delimiter,
    table column caption/name, object caption/id, every <simple-id> uuid = "{" + str(uuid4()).upper() + "}"
for ordinal, (name, datatype) in enumerate(zip(header, types)):
    add <column datatype name ordinal> to relation/columns; add the column metadata record
copy.deepcopy(relation) into the object's <properties context=''>
```

The column metadata record follows the sample's connection records: `remote-name`,
`remote-type` (date `133`, string `129`, real `5`), `local-name` (`_escape_name(name)` from
`formula_text`, so `]` becomes `]]`), `parent-name` `[<package_name>]`, `remote-alias`,
`ordinal`, `local-type`, `aggregation` (as the sample per type: `Sum` for real, `Count` for
string, the sample's value for date), `contains-null` `true`, for string the
`<collation flag='0' name='LEN_RGB' />`, and `object-id` `[<object_id>]`. One table
`{datatype: (remote-type, aggregation)}` holds the per-type values.

`_new_id`: 28 characters from `string.digits + string.ascii_lowercase` with `secrets.choice`,
the form of the sample's ids.

`_package_bytes`: an in-memory `ZipFile` (`ZIP_DEFLATED`) with `twb_name` first, then
`csv_entry`; returns the archive bytes. The `.twb` bytes come from
`twb_writer.workbook_bytes(tree, b"")` (Tableau's style, LF line endings).

## DATA

- `_build_workbook(...)` → a new tree; nothing is written to disk.
- `_package_bytes("sales.twb", twb, "Data/sales.csv", data)` → ZIP bytes with exactly these
  two entries.

## TESTS

`tests/tools/test_workbook_create.py`, each test writes the package to `tmp_path` and uses
`from workbook_check import check_workbook`:

- a built package with `Order Date` (date), `Region` (string), `Amount` (real):
  `check_workbook(path) == []`; `tableau_list_fields` shows Region and Order Date as
  dimensions, Amount as a measure, with their types; `tableau_read_workbook_structure` names the
  datasource and `textscan sales.csv`
- the special names `Größe €`, `Size [cm]`, `a,b`, `R&D 'x' "y"` pass `check_workbook` and come
  back unchanged from `tableau_list_fields`
- separator `;` is written in `<columns separator>` and in the capability `field-delimiter`
- two builds have different datasource, connection, object and uuid values
- the tree holds no `extract`, `thumbnails` or `properties[@context='extract']`
- the package holds exactly `<stem>.twb` and `Data/<package_name>`; the CSV entry equals the
  given bytes

Slow or integration tests: none.
