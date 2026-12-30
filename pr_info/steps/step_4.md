# Step 4 (B2): `tableau_remove_dashboard_item`

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 4
(`remove_dashboard_item`) and this file. Implement step 4 only: tests first, then the
code, then make every check pass. One commit.

Moves the removal of a zone out of `tableau_modify_dashboard` (`remove_zone_id`) into a
tool of its own. 69 → 70 tools.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_items.py`: the new tool, with the removal code
  of `tableau_modify_dashboard` (moved, not copied)
- `tools/dashboards.py`: `tableau_modify_dashboard` loses `remove_zone_id` and its
  branch; its description no longer speaks of zones; label `destructive` stays until step 6
- `field_removal.py`: "Remove a legend with tableau_modify_dashboard and remove_zone_id."
  → "… with tableau_remove_dashboard_item."
- Other texts naming `remove_zone_id`, plus the chores of the summary

## WHAT

```python
class RemoveDashboardItemInput(BaseModel):  # extra="forbid"
    filepath: WorkbookPath
    dashboard_name: str
    item_id: str = Field(..., min_length=1)

@mcp.tool(name="tableau_remove_dashboard_item",
          annotations=tool_labels(read_only=False, destructive=True, idempotent=False))
async def tableau_remove_dashboard_item(params: RemoveDashboardItemInput) -> str: ...
```

The description says: removing a container removes what is inside; when a worksheet's
last zone goes, its legends and filter cards on that dashboard go too; to move a sheet,
add the new place with `tableau_add_dashboard_item` first, then remove the old one.

## ALGORITHM

```
db = _dashboard_named(root, dashboard_name)
target = zone with id item_id among db's own <zones> (not device layouts), else refuse
before = sheets on the board (_sheets_in); inside = zones below target
notes = _remove_zones([target])
lost = before - sheets now; controls = sheet controls (_SHEET_CONTROLS) of lost sheets
notes += _remove_zones(controls)
```

## DATA

Reply `Removed item <id> from '<dashboard>'.` plus "and N items inside it", "Also removed
N legends and M filter cards of '<sheet>', which left the dashboard.", repair notes.

## TESTS

- New `tests/tools/test_dashboard_item_remove.py`: a single item; a container with its
  content and the count; the last zone of a sheet takes its legends and filter cards,
  named in the reply; a container holding that zone does too; a sheet with a second zone
  keeps its controls; an id of a device layout zone refused; unknown id refused;
  `remove_zone_id` as input refused.
- Move the cases of `tests/tools/test_dashboard_controls_cleanup.py`,
  `test_dashboard_container_repairs.py`, `test_dashboards.py` and
  `test_dashboard_failures.py` that use `remove_zone_id`.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
