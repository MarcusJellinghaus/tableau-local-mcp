# Step 6: `tableau_create_dashboard` `vertical` and `horizontal` through the builder

## LLM prompt

Read `pr_info/steps/summary.md` and issue #177 ("Decisions" 1, 3 and 9, "Constraints"), then
implement this step (`pr_info/steps/step_6.md`) only. Write the tests first, then the code.
`custom` stays as it is. One commit.

## WHERE

- `src/tableau_local_mcp/dashboard_build.py`: the internal `title` node
- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_create_dashboard`
- Tests: `tests/tools/test_dashboards.py`, `tests/tools/test_dashboard_zones.py`
  (`test_zone_id_of_the_create_reply_works_in_other_tools`), new cases in
  `tests/tools/test_dashboard_container_sizes.py`
- Snapshots and cases: `tests/schema_cases/cases_dashboards.py` (`create_dashboard-horizontal`,
  `create_dashboard-vertical`), `tests/schema_cases/reply_cases_dashboards.py`
  (`create_dashboard-zone_lines`), `tests/reply_snapshot.json`; tests elsewhere that rely on
  zone ids made by `tableau_create_dashboard` with several sheets

## WHAT

```python
def _create_tree(layout: str, sheets: list[str], show_title: bool) -> dict[str, Any]
```

`_build_layout(..., allow_title=True)` accepts `{"type": "title"}`: a zone with
`type-v2='title'` and no size attributes; it counts as content in a column.

## HOW

- `tableau_create_dashboard` writes size, `<zones>` and the `layout-basic` root zone (id 2) as
  today, then `built = _build_layout(root, dash, _create_tree(...), root_zone, allow_title=True)`
  instead of the hand-placed flow, title and sheet zones.
- The dashboard window is created after the zones (as today); `_apply_fits(root, name,
  built.fits)` runs after the window and its viewpoints exist.
- Reply notes: `built.notes`, the fit note, the title note and the edge notes.
- The tool without worksheets (title only) and `custom` keep their code.

## ALGORITHM (`_create_tree`)

```
leaves = [{"type": "worksheet", "name": n} for n in sheets]
flow = "vert" if layout == "vertical" else "horz"
if not show_title: return {"type": flow, "children": leaves}
if flow == "vert": return {"type": "vert", "children": [{"type": "title"}, *leaves]}
return {"type": "vert", "children": [{"type": "title"}, {"type": "horz", "children": leaves}]}
```

## DATA

`vertical` + title + two sheets → `vert[title, vert even[S1, S2]]`; one sheet →
`vert[title, S1]` with `fit-height` on S1; `horizontal` + title → `vert[title, horz even[…]]`.

## TESTS

- `tests/tools/test_dashboard_container_sizes.py`: the three structures above, attributes and
  fits in the file; without title an even container; schema-valid
- `tests/tools/test_dashboards.py`: position expectations of `vertical` / `horizontal`
- `test_zone_id_of_the_create_reply_works_in_other_tools`: new ids
- Regenerate the reply snapshot (`UPDATE_REPLY_SNAPSHOT=1`), review the diff

Slow or integration tests: `tests/schema_cases/` (create dashboard cases).
