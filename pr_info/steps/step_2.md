# Step 2 – `tableau_remove_worksheet_filter` removes the filter's dashboard zones

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`)
> test-first: write `tests/tools/test_filter_zones.py` and the reply case, see them fail,
> then add the two helpers to `src/tableau_local_mcp/dashboard_xml.py` and call them from
> `tableau_remove_worksheet_filter`. Don't change any tool description. One commit.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py` – two new helpers.
- `src/tableau_local_mcp/tools/filters_worksheet.py` – `tableau_remove_worksheet_filter`.
- `tests/tools/test_filter_zones.py` – **new**.
- `tests/schema_cases/reply_cases_filters.py` – one new `ReplyCase`.
- `tests/reply_snapshot.json` – the new case's line.
- `docs/architecture/architecture.md` – the `dashboard_xml.py` bullet.

## WHAT

```python
# dashboard_xml.py
_MAX_BOARDS = 10  # boards the reply names before "N more"

def _remove_filter_zones(root: etree._Element, ws_name: str, column: str) -> list[str]:
    """Remove the filter zones of ``ws_name`` whose ``param`` is exactly ``column``.

    Every dashboard and story, device layouts and nested containers included.
    Returns one label per removed zone: "dashboard '<name>'" or "story '<name>'".
    """

def _filter_zones_note(labels: list[str]) -> str:
    """The item for _also("removed", ...): "filter card(s) from <boards>"; "" without labels."""
```

## HOW

- `dashboard_xml.py`: extend the existing import
  `from tableau_local_mcp.xml_order import _DASHBOARD_ORDER, _insert_in_order` with
  `_zone_kind` (`dashboard_xml` → `xml_order` is allowed).
- `filters_worksheet.py`: import `_remove_filter_zones`, `_filter_zones_note` from
  `tableau_local_mcp.dashboard_xml` and `_also` from `tableau_local_mcp.replies`.
- In `tableau_remove_worksheet_filter`, call `_remove_filter_zones(root,
  params.worksheet_name, filt.get("column", ""))` right after the existing
  `_remove_filter_box(...)` call, collecting the labels; reply:
  `_reply(f"Removed {_count(removed, 'filter')} from '{ws}'.", _also("removed", [_filter_zones_note(zones)]))`.
- Update the tool docstring's `Returns:` (one line: removed filters, worksheet, and the
  dashboards and stories whose filter cards were removed). The `description=` stays as is.
- Architecture doc: add to the `dashboard_xml.py` bullet "removing a filter's filter zones on
  dashboards and stories (`_remove_filter_zones`) and the reply item naming them
  (`_filter_zones_note`)".

## ALGORITHM

```
_remove_filter_zones:
  labels = []
  for zone in list(root.iter("zone")):
      if zone.name != ws_name or zone.param != column or _zone_kind(zone) != "filter": continue
      board = first <dashboard> ancestor; parent = zone.getparent(); skip if either is None
      kind = "story" if "storyboard" in (board.get("type"), board.get("type-v2")) else "dashboard"
      labels.append(f"{kind} '{board name}'"); parent.remove(zone)
  return labels

_filter_zones_note:
  if not labels: return ""
  boards = list(dict.fromkeys(labels)); shown = boards[:_MAX_BOARDS]
  if len(boards) > _MAX_BOARDS: shown.append(f"{len(boards) - _MAX_BOARDS} more")
  return ("filter card" if len(labels) == 1 else "filter cards") + " from " + ", ".join(shown)
```

## DATA

- `_remove_filter_zones` → `list[str]`, one entry per removed zone, in document order,
  duplicates kept (they decide singular/plural).
- `_filter_zones_note` → e.g. `"filter card from dashboard 'Dash'"`,
  `"filter cards from dashboard 'Dash', story 'Story'"`, `""`.
- Reply examples:
  - `Removed 1 filter from 'Sheet 1'. Also removed: filter card from dashboard 'Dash'.`
  - no zone: `Removed 1 filter from 'Sheet 1'.` (as today)

## TESTS

New file `tests/tools/test_filter_zones.py`. Start from `BASE_TWB`
(`tests/schema_cases/schema_case.py`; dashboard `Dash` with `Sheet 1` and a `Phone` device
layout) via the `write_twb` fixture; run tools with `run_tool`. Add the worksheet filter
with `tableau_add_worksheet_filter` and the dashboard zone with
`tableau_add_dashboard_filter` (`tools/dashboard_layout.py`). For zones the tools can't
place (phone layout, nested container, story, second dashboard), insert
`<zone type-v2='filter' name='Sheet 1' param='<stored column>' …/>` into the cached tree
(`state.context.workbooks[_check_path(str(path))]`) or into the `BASE_TWB` text with the
edits in `tests/removal_samples.py` (`on_phone`, `DASHBOARDS_END`). Read the stored filter's
`column` from the view, never hard-code the caller's input. Cases:

1. Filter on `Dash`, removed: no filter zone with that `param` is left; reply ends with
   `Also removed: filter card from dashboard 'Dash'.`
2. Filter not on any dashboard: reply exactly `Removed 1 filter from 'Sheet 1'.`
3. Two dashboards show the same filter: both zones gone, reply names both once.
4. Two zones for one filter on one dashboard: both gone, `filter cards`, dashboard named once.
5. Remove all filters (no `field_name`) with zones for two filters: all gone.
6. Zone in the phone layout and zone in a nested container: gone.
7. Zone in a story (`type-v2='storyboard'`): gone, reply says `story '<name>'`.
8. Another sheet's filter zone on the same field stays (and that sheet's filter stays).
9. Two filters on one field (`none:` and `yr:` of Order Date), each with a zone: removing
   one by its short form (e.g. `yr:Order Date:ok`) removes only its zone.
10. Zone kind without plain `type-v2` (e.g. `type='filter'`) is found.
11. Calculated field filtered on `Sheet 1` with a filter zone in the phone layout: remove the
    filter, then `tableau_remove_calculated_field` (`tools/calc_fields.py`) succeeds.
12. More than 10 dashboards: reply names 10, then `N more`.

Reply case in `tests/schema_cases/reply_cases_filters.py`:
`remove_worksheet_filter-dashboard_zone` – setup: `_REGION_FILTER_CALL`, then
`tableau_add_dashboard_filter` (`dashboard_name='Dash'`, `worksheet_name='Sheet 1'`,
`field_name='Region'`); call `tableau_remove_worksheet_filter` with
`field_name='Region'`; expect
`Removed 1 filter from 'Sheet 1'. Also removed: filter card from dashboard 'Dash'.`
Regenerate `tests/reply_snapshot.json` with `UPDATE_REPLY_SNAPSHOT` set, review the diff
(only the new line), rerun without it.

Slow / integration tests: none.
