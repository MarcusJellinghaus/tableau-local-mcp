# Step 3 (B1): `tableau_add_dashboard_item`

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 4
(`add_dashboard_item`) and this file. Implement step 3 only: tests first, then the
code, then make every check pass. One commit.

Joins `tableau_add_dashboard_object`, `tableau_add_dashboard_container`,
`tableau_add_dashboard_filter` and the inputs `add_worksheet`, `add_ws_*` of
`tableau_modify_dashboard`. 71 → 69 tools.

## WHERE

- `src/tableau_local_mcp/sheet_lookup.py`: add `_dashboard_named(root, name)`, the same
  rule as `_worksheet_named` among `./dashboards/dashboard` (exact name, else ignoring
  case; the refusal lists the dashboards)
- `git mv` `src/tableau_local_mcp/tools/dashboard_objects.py` →
  `src/tableau_local_mcp/tools/dashboard_items.py`; the three old tools go;
  `server.py` imports `dashboard_items` instead of `dashboard_objects`
- `tools/dashboards.py`: `tableau_modify_dashboard` loses `add_worksheet`, `add_ws_x`,
  `add_ws_y`, `add_ws_w`, `add_ws_h` and that branch; `_TITLE_NOT_SHOWN` names
  `tableau_add_dashboard_item (item_type 'title'), with container_id`
- Texts naming the old tools (`dashboard_xml.py`, `dashboard_sizing.py`, descriptions,
  `INSTRUCTIONS`), plus the chores of the summary

## WHAT

```python
_ITEM_INPUTS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    # item type: (required, also allowed)
    "worksheet": ({"worksheet_name"}, set()),
    "text": ({"text"}, {"font_size", "font_color", "background_color"}),
    "title": (set(), {"text", "font_size", "font_color", "background_color"}),
    "blank": (set(), {"background_color"}),
    "image": ({"url"}, {"background_color"}), "web": ({"url"}, {"background_color"}),
    "horizontal_container": (set(), set()), "vertical_container": (set(), set()),
    "filter": ({"worksheet_name", "field_name"}, set()),
    "parameter": ({"parameter_name"}, set()),
    "legend": ({"worksheet_name", "mark_property"}, set()),
}  # frozensets in the code
_DEFAULT_SIZES: dict[str, tuple[int, int]]  # (w, h) per type, as in the issue's table

class AddDashboardItemInput(BaseModel):  # extra="forbid"; 17 inputs
    filepath: WorkbookPath; dashboard_name: str; item_type: str
    x: int | None = None; y: int | None = None; w: int | None = None; h: int | None = None
    container_id: str | None = None
    worksheet_name: str | None = None; field_name: str | None = None
    parameter_name: str | None = None; mark_property: str | None = None
    text: str | None = None; url: str | None = None
    font_size: str | None = None; font_color: str | None = None
    background_color: str | None = None

@mcp.tool(name="tableau_add_dashboard_item",
          annotations=tool_labels(read_only=False, destructive=False, idempotent=False))
async def tableau_add_dashboard_item(params: AddDashboardItemInput) -> str: ...

def _check_item_inputs(item_type: str, given: set[str]) -> None: ...
```

## ALGORITHM

```
db = _dashboard_named(root, dashboard_name); kind = item_type.lower(), unknown refused
sent = {k for k in model_fields_set if getattr(params, k) is not None}   # explicit null = left out
given = sent - {filepath, dashboard_name, item_type, x, y, w, h, container_id}
_check_item_inputs: missing required → refuse naming them; given - required - allowed → refuse
attrs per kind (the code of today's three tools; sheet: {"name": ws name via _worksheet_named})
  filter/legend: lookup of filter/encoding first, then _refuse_off_board(db, sheet)
box = given value or 0 / _DEFAULT_SIZES[kind]; zone, notes = _place_zone(..., container_id,
  sent & {"x","y","w","h"})
worksheet: _apply_hidden_titles(root, [zone]); _add_viewpoint(root, db name, sheet)
text/title/background: today's code of add_dashboard_object
```

## DATA

Reply `Added <label> item <id> to '<dashboard>'.` plus the notes of `_place_zone`
(labels: worksheet, text, title, blank, image, web page, horizontal container, vertical
container, filter card, parameter control, `<mark property>` legend). The description
lists the default `w` × `h` per type.

## TESTS

- `tests/test_sheet_lookup.py`: `_dashboard_named` — exact match wins over a case
  variant; case-insensitive fallback; the refusal lists the dashboards.
- New `tests/tools/test_dashboard_items.py`: each type with its required inputs;
  parametrized refused combinations (`url` with `text`, `font_size` with `filter`,
  `text` with `blank`, missing `worksheet_name` for `legend`, …); a sheet inside a
  container (`container_id`) gets a viewpoint and keeps a hidden title hidden; default
  sizes per type; `w` given in a row container; legend/filter card refused when the
  sheet isn't on the dashboard, and the missing encoding error wins over it; a hidden
  worksheet zone counts as present; unknown input (`parent_zone_id`) refused; a field
  sent as explicit null next to a valid `item_type` is accepted (`item_type: "text"`
  with `url: null`, `w: null` gets the default size).
- Move the cases of `tests/tools/test_dashboard_place.py`, `test_dashboard_filter.py`,
  `test_dashboard_legend.py`, `test_dashboard_controls_on_board.py`,
  `test_parameter_control.py`, `test_dashboard_title.py`, `test_dashboard_zones.py`,
  `test_dashboard_container_sizes.py`, `test_dashboard_own_height.py`,
  `test_dashboards.py` (add_worksheet) to the new tool.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
