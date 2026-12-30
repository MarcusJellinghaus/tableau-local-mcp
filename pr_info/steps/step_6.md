# Step 6 (B4): `tableau_modify_dashboard`

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 3 and this file.
Implement step 6 only: tests first, then the code, then make every check pass. One commit.

Joins `tableau_rename_dashboard` and `tableau_set_dashboard_size` into
`tableau_modify_dashboard`, which keeps `title`. 70 → 68 tools.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py`: the joined tool; `tableau_rename_dashboard`
  goes; the size code of `tableau_set_dashboard_size` moves here as `_apply_size`
- Delete `src/tableau_local_mcp/tools/dashboard_layout.py` (now empty of tools); remove
  it from the imports of `server.py`
- `checks/report.py`: hint `"dashboard-size"` → `tableau_modify_dashboard`
- Texts naming the two old tools or `new_width`/`new_height`, plus the chores of the summary

## WHAT

```python
class ModifyDashboardInput(BaseModel):  # extra="forbid"; 11 inputs
    filepath: WorkbookPath
    dashboard_name: str
    new_name: str | None = None
    title: str | None = None           # "" or spaces only: delete the own title
    size_type: str | None = None       # fixed, automatic, range
    width: int | None = None; height: int | None = None
    min_width: int | None = None; max_width: int | None = None
    min_height: int | None = None; max_height: int | None = None

@mcp.tool(name="tableau_modify_dashboard",
          annotations=tool_labels(read_only=False, destructive=False, idempotent=True))
async def tableau_modify_dashboard(params: ModifyDashboardInput) -> str: ...

def _size_type(params: ModifyDashboardInput) -> str | None: ...
def _apply_size(db: etree._Element, params: ModifyDashboardInput, kind: str) -> str: ...
```

## ALGORITHM

```
refuse no input (an input counts only when its value is not None: explicit null = left out)
db = _dashboard_named(root, dashboard_name); before = _tree_hash(tree)
kind = size_type or ("fixed" if width/height else "range" if any min/max else None)
refuse misfits: width/height with automatic or range; min/max with fixed or automatic
range: bounds = old bounds if sizing-mode is range else {}; bounds |= given;
  minimum pair and maximum pair complete, min <= max, at least one bound → write
title: blank → _remove_layout_title(db); text → _set_layout_title + _TITLE_NOT_SHOWN note
rename last: _check_sheet_name(own=db), thumbnails, window, _rename_dashboard_refs
equal hash → "No change: …"
```

## DATA

Reply `Modified dashboard '<name>'.` (after rename `'<old>' → '<new>'`) plus `Size
fixed W×H.` / `Size automatic.` / `Size range.`, `_resize_note`, the title note and the
`_also("updated", …)` items of the rename.

## TESTS

- New `tests/tools/test_modify_dashboard.py`: rename with size and title in one call
  (rename last); rename to the same name with a title still sets the title; equal call
  → `No change`; `size_type` inferred from `width` and from `min_width`+`min_height`;
  range keeps the old bounds left out and stays a pair; `automatic` with `width`
  refused; `fixed` with `min_width` refused; blank title deletes the own title; case-
  insensitive name and the list on a wrong name; `old_name`, `new_width` refused; an
  input sent as explicit null is accepted next to a real change (`title` with
  `size_type: null, width: null` keeps the size) and a call of nulls only is refused.
- Move the cases of `tests/tools/test_dashboard_range_size.py`, `test_dashboards.py`,
  `test_sheet_names_dashboards.py`, `test_dashboard_title.py`,
  `test_dashboard_failures.py` that call the old tools.
- `tests/test_tool_labels.py`: `modify_dashboard` idempotent, not destructive.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
