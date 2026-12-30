# Step 5 (B3): `tableau_modify_dashboard_item`

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 4
(`modify_dashboard_item`) and this file. Implement step 5 only: tests first, then the
code, then make every check pass. One commit.

`tableau_set_dashboard_layout` becomes `tableau_modify_dashboard_item`, with the inputs
`item_id` and `item_name`. No join. 70 tools.

## WHERE

- Move the tool from `src/tableau_local_mcp/tools/dashboard_layout.py` into
  `tools/dashboard_items.py`; `dashboard_layout.py` keeps only
  `tableau_set_dashboard_size` until step 6
- `dashboard_xml.py`: the "container is full" hint ("make a child smaller with …") and
  the docstring of `_ignored_note` name the new tool; `tools/describe_workbook.py`
  description too
- Texts naming `tableau_set_dashboard_layout`, `zone_id`, `zone_name`, plus the chores of
  the summary. Tests and texts must not mix this tool with `tableau_build_layout_tree`
  (later `modify_dashboard_layout`), which replaces the whole layout.

## WHAT

```python
class ModifyDashboardItemInput(BaseModel):  # extra="forbid"
    filepath: WorkbookPath
    dashboard_name: str
    item_id: str | None = None
    item_name: str | None = None      # not both
    x: int | None = None; y: int | None = None; w: int | None = None; h: int | None = None

@mcp.tool(name="tableau_modify_dashboard_item",
          annotations=tool_labels(read_only=False, destructive=False, idempotent=True))
async def tableau_modify_dashboard_item(params: ModifyDashboardItemInput) -> str: ...
```

Body: today's code, with `_dashboard_named` for the dashboard. The description says it
moves and resizes one item; it changes no text, link or colour of an item, and the whole
layout is replaced with `tableau_build_layout_tree`.

## ALGORITHM

Unchanged from `tableau_set_dashboard_layout`.

## DATA

Reply `Changed item <id> on '<dashboard>'.` plus today's notes; the not-found message
lists `id=… name=…` as today.

## TESTS

- Rename calls in `tests/tools/test_dashboard_layout.py`, `test_dashboard_bounds.py`,
  `test_dashboard_container_sizes.py` and others that call the old tool; inputs
  `item_id`/`item_name`.
- Add to `tests/tools/test_dashboard_items.py`: case-insensitive dashboard name; wrong
  dashboard name lists the dashboards; `zone_id` as input refused.
- Slow/integration: `tests/test_mcp_client.py`.
