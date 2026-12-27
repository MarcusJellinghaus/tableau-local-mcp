# Step 9 — Folders visible in the field list

Row 5; decision 9.

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 9 only, test first: add the
tests to `tests/tools/test_field_organization.py`, then the code. Commit once all checks
pass.

## WHERE

`src/tableau_local_mcp/tools/field_organization.py`: `tableau_organize_folders`, plus a
small helper in the same module.

## WHAT

```python
def _show_folders(ds: etree._Element) -> bool:
    """Make the field list show folders, not tables; True when it showed tables before."""
```

## HOW

- Called after the folder items are written, before `_store_workbook`.
- A missing `<layout>` is created through `_insert_in_ds_order(ds, "layout")` (`layout` is
  in the datasource order) with `dim-ordering='alphabetic'`,
  `measure-ordering='alphabetic'`, `show-structure='false'`.
- The reply gets the note `"The field list is no longer grouped by table."` when
  `_show_folders` returns True.
- Docstring `Returns:` names the note.

## ALGORITHM

```
layout = ds.find("layout")
if layout is None: layout = _insert_in_ds_order(ds, "layout"); set dim-ordering and measure-ordering to "alphabetic"
changed = layout.get("show-structure") != "false"
layout.set("show-structure", "false"); return changed
```

## DATA

`bool`; the attribute order follows lxml's insertion order, which the writer keeps.

## TESTS

- `tests/tools/test_field_organization.py`:
  - a datasource with `show-structure='true'` → `'false'` and the note
  - without `<layout>` → a new one with the three attributes, at its schema place
  - already `'false'` → no note
- `tests/schema_cases/test_reply_snapshot.py`: the `tableau_organize_folders` line gets
  the note.
- Slow or integration tests: `tests/schema_cases/`.
