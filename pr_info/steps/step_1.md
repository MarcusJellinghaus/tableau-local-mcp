# Step 1: Show hierarchies

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_1.md`. Implement only this step,
> tests first. Keep the change minimal and leave all project checks passing.

## WHERE

- New `src/tableau_local_mcp/hierarchy_xml.py`; add it to `.importlinter` in the
  `field_lookup` layer.
- `describe/field_parts.py`, `describe/markdown.py`, `tools/workbook.py`
- `README.md`, `docs/architecture/architecture.md`

First look for a hierarchy saved by Tableau under `tests/sample_workbooks/` (a scratch probe
on the `.twb` inside the `.twbx`). If there is one, follow its form, also for the folder
entry; otherwise follow the schema (`DrillPath-G`).

## WHAT

```python
# hierarchy_xml.py
def _hierarchies(ds: etree._Element) -> list[etree._Element]: ...      # <drill-path>, file order
def _hierarchy_fields(path: etree._Element) -> list[str]: ...          # stored names, in order
def _hierarchy_of(ds: etree._Element, stored: str) -> etree._Element | None: ...
def _hierarchy_text(path: etree._Element, labels: dict[str, str]) -> str: ...  # "Geo (Region > Product)"

# describe/field_parts.py
def _folders(ds: etree._Element, item_type: str) -> dict[str, str]: ...  # one type only
def _hierarchies_with_folders(ds) -> list[tuple[str, list[str], str]]: ...  # all; folder "" if none
```

`_hierarchies_with_folders` replaces `_hierarchies_in_folders`.

## HOW

- `_detail_lines` adds `hierarchy: Geo (Region > Product)` after the folder line.
- `list_fields` overview: one entry `hierarchies (N): Geo (Region > Product), …` in the head,
  written with `reply_stop._wrap`.
- `describe` writes `- Geo: hierarchy of Region, Product[, folder X]` for every hierarchy,
  by name.
- `labels` maps the field key (name without brackets) to `FieldInfo.label`.

## ALGORITHM

```
_folders(ds, item_type):
    for folder, item in folders-common:
        if item.type == item_type: result[unbracket(item.name)] = folder.name
fields use _folders(ds, "field"); hierarchies use _folders(ds, "drillpath")
```

## DATA

Hierarchy fields are the bracketed stored names as the XML holds them.

## TESTS

- `tests/test_hierarchy_xml.py` (new): the four functions.
- `tests/describe/test_describe_datasources.py`, `test_describe_markdown.py`: a hierarchy
  outside a folder is shown; a field and a hierarchy of the same name, one of them in a
  folder, don't share it.
- `tests/tools/test_field_details.py`: path line and overview line.
- Slow or integration tests: none.
