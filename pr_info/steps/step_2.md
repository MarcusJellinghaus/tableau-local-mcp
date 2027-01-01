# Step 2: `modify_hierarchy`, refusals and clean-up

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_2.md`. Step 1 is done. Implement
> only this step, tests first. Keep the change minimal and leave all project checks passing.

## WHERE

- `hierarchy_xml.py`, `tools/field_organization.py`, `tools/field_properties.py`,
  `field_removal.py`
- Docs: `README.md` (tool list, count 67), `architecture.md`, `docs/workbook-structure.md`
  (new row "Hierarchy"; "What has no tool yet": `**Hierarchy, story:**` becomes
  `**Story:**`), `tests/LLM_TEST_PLAN.md` (case FLD-08 "make a hierarchy Region > Product so
  that viewers can drill down", coverage table)

## WHAT

```python
# hierarchy_xml.py
def _find_hierarchy(ds, name: str) -> etree._Element | None: ...   # exact, else ignoring case
def _new_hierarchy(ds, name: str) -> etree._Element: ...           # drill-paths via _insert_in_ds_order
def _set_hierarchy_fields(path, stored: list[str]) -> None: ...    # <field> before <desc>
def _remove_hierarchy(ds, path) -> None: ...                       # path, drillpath folder item, empty drill-paths

# tools/field_organization.py
class ModifyHierarchyInput(ToolInput):
    file_path: WorkbookPath
    data_source_name: str | None
    hierarchy_name: str            # min_length=1
    field_names: list[str]         # "[] removes the hierarchy"
async def modify_hierarchy(params: ModifyHierarchyInput) -> str
```

## HOW

- `@mcp.tool(annotations=tool_labels(read_only=False, destructive=True, idempotent=True, …))`
- Existing `desc`, `server-id`, `layered` and the name of an existing hierarchy stay.
- The hierarchy's own folder entry stays when its list changes. `show-structure` is not touched.
- `modify_folder`: refuse a field for which `_hierarchy_of` finds a hierarchy; name it and
  `modify_hierarchy`.
- `modify_field`: the same refusal for `role='measure'`.

## ALGORITHM

```
resolve each name (_find_column_in_ds, ignore_case); dedupe, keep order
refuse: set (_find_set), parameter (_parameters_ds), unknown, role measure
[]: find or refuse (list existing) → _remove_hierarchy; reply
path = _find_hierarchy or _new_hierarchy
for field: take out of other hierarchies (remove emptied ones) and of folder items type field
_set_hierarchy_fields(path, names); store; reply names every move and removed hierarchy
```

Field removal (`_remove_with_copies`): remember the `<drill-path>` parents of removed fields,
then `_remove_hierarchy` on those left without a field. `_organiser_note` says that the
hierarchy had no other field and was removed.

Also check in a test: `_CLEANUP` matches every `.//folder-item`, so removing field `Region`
may delete the folder entry of a hierarchy named `Region` (analytical). If it does, skip
items of `type='drillpath'` there.

## DATA

Reply through `_reply`: `Set hierarchy 'Geo'.` / `Removed hierarchy 'Geo'.` plus notes
`Moved from folder 'X': …`, `Moved from hierarchy 'Y': …`. Inputs are not repeated.

## TESTS

- `tests/tools/test_hierarchies.py` (new): create, reorder, remove; dates, calculated fields,
  groups and bins accepted; each refusal; names ignoring case; move from a folder and from
  another hierarchy (also its last field); the two new refusals; rename of a field in a
  hierarchy keeps it; remove one of several and the last field; field and hierarchy of the
  same name.
- `tests/test_hierarchy_xml.py`: the new functions.
- Schema, reply and `test_failed_calls.py` cases; `test_project_dir.py` `EXTRA_ARGS` if
  needed; `EXPECTED_TOOL_COUNT = 67` in `test_mcp_client.py` and `test_server.py`; snapshots.
- Slow or integration tests: none.
