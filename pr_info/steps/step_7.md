# Step 7: Command: hidden flag, description, aliases, folder and group members of fields

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 7 only. Add the new field
readers of issue #126 D5 and D13 (no tool reads these today) and show them in the command
only (D6). The MCP tools don't change. Tests first. One commit. If
`describe/datasources.py` would pass 600 lines, put the new readers into
`describe/field_parts.py`.

## WHERE

- Change `src/tableau_local_mcp/describe/datasources.py` (or new `describe/field_parts.py`).
- Change `src/tableau_local_mcp/describe/markdown.py`.
- Change `tests/describe_samples.py` (the prepared workbook with the new parts).

## WHAT

```python
@dataclass(frozen=True)
class FieldParts:
    hidden: bool                       # hidden='true' or '1'
    description: str                   # run text of <desc>, one line; "" when none
    aliases: list[tuple[str, str]]     # (value, alias), sorted by value
    folder: str                        # "" when in no folder

def _field_parts(ds: etree._Element, fields: list[FieldInfo]) -> dict[str, FieldParts]: ...
def _folders(ds: etree._Element) -> dict[str, str]: ...      # item name -> folder name
def _group_members(col: etree._Element) -> list[tuple[str, list[str]]]: ...
def _hierarchies_in_folders(ds) -> list[tuple[str, list[str], str]]: ...  # name, fields, folder
def _parameter_aliases(col: etree._Element) -> list[tuple[str, str]]: ...
```

## HOW

- Read only the top-level datasource's own columns (`_own_columns`), never the copies in
  `<datasource-dependencies>`.
- Aliases: `column/aliases/alias` (`key`, `value`), the key bare through
  `value_keys._bare_key`; an empty `<aliases/>` gives none; the datasource's own
  `<aliases enabled=…>` is not read. Parameters: their `<aliases>` and the `alias` attribute
  of list `<member>`s (check both forms in `schemas/tableau/twb_2026.3.0.xsd`).
- Description: the reader in `describe/datasources.py` returns only
  `_runs_text(col.find("desc"))`; the Markdown writer in `describe/markdown.py` applies
  `_readable_text` (step 6) when it writes the line, so `datasources.py` never imports
  `markdown.py` (no import cycle; reading stays apart from writing). Fields only, not sets,
  parameters or hierarchies (D13).
- Folders: `folders-common/folder/folder-item` with `type` `field` or `drillpath`; a field's
  folder goes on its own field line (D11); hierarchies (`drill-paths/drill-path`) in a folder
  get a line in `### Fields`.
- Group members: a `categorical-bin` calculation's `<bin value>` with its `<value>` children,
  bare values; a bin without values is listed with no members.
- Order (D11): aliases, groups and group members sorted by value.

Output (excerpt):

```
### Fields
- Region: dimension, string, hidden, folder Geography
  - description: "Sales region of the order"
  - alias East → Eastern
- Places: hierarchy of Country, Region, folder Geography

#### Region Group
- string, group of Region
- East+
  - East
  - North
- Other
```

## ALGORITHM

```
_folders(ds):
    result = {}
    for folder in ds.iterfind("folders-common/folder"):
        for item in folder.iterfind("folder-item"):   # type field or drillpath
            result[item.get("name","")] = folder.get("name","")
    return result
```

## DATA

As in WHAT; every list sorted by value for stable output.

## TESTS

- `tests/describe_samples.py`: a prepared workbook from a copy of `demo.twbx` with a hidden
  field, a description, aliases, a folder holding a field and a hierarchy, a group, through
  the server's tools where one exists (`tableau_hide_field`, `tableau_set_field_description`,
  `tableau_add_alias`, `tableau_organize_folders`, `tableau_add_group`),
  else by XML edits; plus the XSD variants our tools never write: `hidden='1'`, a description
  of several runs, an empty `<aliases/>`, a `drillpath` folder item, a group bin without
  values, parameter value aliases.
- `tests/describe/test_describe_datasources.py`: each reader on these variants.
- `tests/describe/test_describe_markdown.py`:
  - each new part appears, and the output changes when the part changes (one case per part);
  - aliases, groups and group members stored in unsorted file order (by XML edit) are
    listed sorted by value (D11);
  - calling `tableau_organize_folders` again with the fields in another order leaves the
    output unchanged;
  - a copy in `<datasource-dependencies>` with another caption or description is not read.
- Slow or integration tests: none.
