# Step 1 — Hidden titles stay hidden when a sheet is placed later

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only.
Write the tests first, see them fail, then implement. One commit: tests + implementation, all
project checks passing.

## WHERE

- `src/tableau_local_mcp/worksheet_xml.py` — new `_apply_hidden_titles`
- `src/tableau_local_mcp/tools/dashboards.py` — call it in `tableau_create_dashboard` and in the
  `add_worksheet` branch of `tableau_modify_dashboard`
- `src/tableau_local_mcp/tools/dashboard_tree.py` — call it in `tableau_build_layout_tree`
- `docs/architecture/architecture.md` — the `worksheet_xml.py` line adds "title hiding"
- `tests/tools/test_titles_and_texts.py` — new

## WHAT

```python
def _apply_hidden_titles(root: etree._Element, zones: Iterable[etree._Element]) -> None:
    """Set show-title='false' on the zones that show a sheet whose title is hidden."""
```

Docstring says: a title counts as hidden when the sheet's worksheet window exists, has a
`<cards>` element and no title card in it, which is how `_hide_title` stores it and the only
state `_show_title` can undo; a window without `<cards>` does not count as hidden. Only zones
of the sheet itself
(`_zone_kind(zone) == "worksheet"`) change; filter cards and legends keep their setting.

## HOW

- `dashboards.py` and `dashboard_tree.py` import `_apply_hidden_titles` from
  `tableau_local_mcp.worksheet_xml` (tools → core module: allowed by `.importlinter`).
- `tableau_create_dashboard`: after the zone hierarchy is built, before `_edge_notes`:
  `_apply_hidden_titles(root, zones.iter("zone"))`.
- `tableau_modify_dashboard`, `add_worksheet` branch: after `_add_zone(...)`:
  `_apply_hidden_titles(root, [zone])` — only the new zone, existing zones keep their setting.
- `tableau_build_layout_tree`: after `_build_zone(...)`:
  `_apply_hidden_titles(root, zones.iter("zone"))`.
- `dashboards.py` must stay ≤ 600 lines. If it goes over, replace the two local `import uuid`
  blocks in `tableau_create_dashboard` by `_new_uuid()` from `worksheet_xml`.

## ALGORITHM

```
for zone in zones:
    name = zone.get("name")
    if not name or _zone_kind(zone) != "worksheet": continue
    win = first ./windows/window with get("class") == "worksheet" and get("name") == name
    cards = win.find("cards") if win is not None else None
    if cards is not None and no card in cards.iter("card") has type "title":
        zone.set("show-title", "false")
```

## DATA

No return value; the zones are changed in place. Replies of the three tools are unchanged.

## TESTS

New file `tests/tools/test_titles_and_texts.py` (module docstring: hidden titles and given texts
of the title, dashboard and layout tools). Use the fixtures `dashboard_workbook`,
`sheet_workbook`, `run_tool`, `schema_errors`. Hide with `tableau_set_worksheet_title`
(`title_text=""`, `hide_title=True`), which works before and after step 2.

- `tableau_create_dashboard` with hidden Sheet 1, parametrized over `vertical`, `horizontal`,
  `custom`: the new dashboard's Sheet 1 zone has `show-title="false"`; schema-valid.
- A sheet whose title is shown: the new zone has no `show-title`.
- `tableau_modify_dashboard` `add_worksheet="Sheet 1"` on D after hiding, with the existing
  Sheet 1 zone's `show-title` removed by hand first: the new zone (id from the reply) has
  `show-title="false"`, the existing zone still has none.
- `tableau_build_layout_tree` with a worksheet node and a filter node of hidden Sheet 1 (add a
  Region worksheet filter first): sheet zone `show-title="false"`, filter zone has no `show-title`.
- `tableau_duplicate_worksheet` of hidden Sheet 1 → "Copy", placed by `tableau_create_dashboard`:
  the Copy zone has `show-title="false"`.
- A sheet named `Bob's` created, hidden and placed: its zone has `show-title="false"`.
- Sheet 1's window with its `<cards>` element removed by hand: placed by
  `tableau_create_dashboard`, its zone has no `show-title`; after `tableau_set_worksheet_title`
  with `hide_title=False` (`title_text="Back"`, which works before and after step 2), placing it
  again by `tableau_create_dashboard` also gives a zone without `show-title`.

Slow or integration tests: none.
