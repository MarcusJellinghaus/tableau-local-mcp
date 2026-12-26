# Step 2 — titles change only the zones showing the sheet

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`)
only. Step 1 (`_zone_kind` in `xml_helpers.py`) is done. Write the tests first, then the
code. Produce exactly one commit with tests, implementation and all checks passing.

## WHERE

- `src/tableau_local_mcp/worksheet_xml.py`: `_hide_title`, `_show_title`.
- `src/tableau_local_mcp/tools/worksheets_manage.py`: docstring of
  `tableau_set_worksheet_title` only (not the `description=` of `@mcp.tool`, not the field
  descriptions: `tests/tool_snapshot.json` stays unchanged).
- `tests/tools/test_dashboard_sheet_zones.py`: new file.

## WHAT

Signatures stay as they are:

```python
def _hide_title(root: etree._Element, ws_name: str) -> None
def _show_title(root: etree._Element, ws_name: str) -> None
```

Both zone loops get the same condition:

```python
for zone in root.iter("zone"):
    if zone.get("name") == ws_name and _zone_kind(zone) == "worksheet":
        ...  # unchanged body
```

## HOW

- `worksheet_xml.py`: add `_zone_kind` to the existing import from
  `tableau_local_mcp.xml_helpers`.
- `tableau_modify_worksheet` (`title`) calls `_show_title`, so it is fixed with no change
  of its own.
- Keep `root.iter("zone")`: zones in `<devicelayouts>` stay included.

## Docstrings

- `_hide_title`: every dashboard zone showing the sheet itself (name is the sheet, kind
  `worksheet` per `_zone_kind`) gets `show-title='false'`; filter cards and legends of
  the sheet keep their own setting.
- `_show_title`: removes `show-title='false'` only from the zones showing the sheet
  itself; a filter card or legend whose title is hidden stays hidden.
- `tableau_set_worksheet_title`: "…sets `show-title='false'` on the dashboard zones
  showing the sheet itself (not its filter cards or legends); setting a title shows the
  title card and those sheet zones again (filter cards and legends keep their own
  setting)."

## ALGORITHM

```
hide: drop title cards from the window (unchanged)
      for zone in all zones: if name == ws and kind == "worksheet": show-title = "false"
show: add title card if missing (unchanged)
      for zone in all zones: if name == ws and kind == "worksheet" and show-title == "false": delete it
```

## DATA

No return values change; only the `show-title` attribute of the sheet's zones.

## TESTS

New file `tests/tools/test_dashboard_sheet_zones.py`. Module docstring: the dashboard
zones of a sheet; title and layout tools change only the zone showing the sheet itself.

Fixture and helpers (tools deep-copy the cached tree, so look zones up again by id after
every tool call; read the cache via `state.context.workbooks[_check_path(str(path))]`):

```python
@pytest.fixture
def card_workbook(dashboard_workbook: Path, run_tool: RunTool) -> tuple[Path, str, str]:
    """Dashboard "D" with Sheet 1 and a Region filter card of Sheet 1.

    Returns (path, sheet zone id, card zone id).
    """
    # tableau_add_worksheet_filter on Sheet 1: field_name="Region",
    #   filter_type="categorical", mode="all" (needed before the dashboard filter)
    # tableau_add_dashboard_filter: dashboard_name="D", worksheet_name="Sheet 1",
    #   field_name="Region"; card id = reply.split("**Zone ID:** ")[1].split("\n")[0]
    # sheet id: the zone in D's <zones> with name "Sheet 1" and no type-v2

def _zone(path: Path, zone_id: str) -> etree._Element:
    """The zone with this id in the <zones> of dashboard D, from the cached workbook."""
```

Test (one function, parametrized):

```python
# variant: how the zones are written before the tool runs
#   "filter":   unchanged (card type-v2='filter')
#   "type":     card: drop type-v2, set type='filter'
#   "prefixed": card: drop type-v2, set '_.fcp.SetMembershipControl.true...type-v2'='filter'
#   "legend":   card: type-v2='color' (a legend written directly in the XML)
#   "visual":   sheet zone: type-v2='visual'
# set_title: "set_worksheet_title" | "modify_worksheet"
def test_title_changes_only_the_sheet_zone(card_workbook, run_tool, schema_errors, variant, set_title):
    apply variant to the cached zones
    card_before = dict(_zone(path, card_id).attrib)
    tableau_set_worksheet_title(worksheet_name="Sheet 1", title_text="", hide_title=True)
    assert sheet zone show-title == "false"
    assert dict(card.attrib) == card_before
    set card show-title="false" in the cache; card_before = dict(card.attrib)
    set a title: tableau_set_worksheet_title(title_text="Back")
                 or tableau_modify_worksheet(title="Back")
    assert sheet zone has no show-title
    assert dict(card.attrib) == card_before     # still show-title='false'
    assert schema_errors(path) == []
```

Device layouts (second test, parametrized over `set_title` as above): `_hide_title` and
`_show_title` keep `root.iter("zone")`, so zones in `<devicelayouts>` stay covered; this
test pins that.

```python
def test_title_reaches_the_device_layout_zone(card_workbook, run_tool, schema_errors, set_title):
    # In the cache: give D's "Phone" <devicelayout> (written by tableau_create_dashboard,
    # without zones) a <zones> holding a deep copy of the sheet zone with a new unused id
    tableau_set_worksheet_title(worksheet_name="Sheet 1", title_text="", hide_title=True)
    assert the device-layout zone show-title == "false"
    set a title (as above)
    assert the device-layout zone has no show-title
    assert schema_errors(path) == []
```

Look the device-layout zone up again by id under
`./dashboards/dashboard[@name='D']/devicelayouts` after every tool call (`_zone` only
searches D's own `<zones>`).

Existing tests `tests/tools/test_worksheets_manage.py::test_hide_then_set_restores_card_and_zone`
and `tests/tools/test_worksheets_modify.py::test_modify_title_shows_a_hidden_title` stay
unchanged and must still pass (their dashboards hold only the sheet zone).

Slow or integration tests: none.
