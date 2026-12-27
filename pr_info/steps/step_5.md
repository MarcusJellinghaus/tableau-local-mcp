# Step 5 — `parent_zone_id` in the three add tools (decisions 1–4)

## LLM prompt

> Read `pr_info/steps/summary.md` and decisions 1–4 and the "Sizes of a new child" table of
> issue #214. Then implement `pr_info/steps/step_5.md` with TDD. Write one failing test per
> decision first, then the shared helper `_place_zone`, then wire it into the three add
> tools, then commit once.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`: new `_place_zone`, `_ignored_note`
- `src/tableau_local_mcp/tools/dashboard_layout.py`: the three add tools and
  `tableau_set_dashboard_layout`, which now uses `_ignored_note`
- `tests/tools/test_dashboard_place.py` (from step 4)
- `tests/schema_cases/cases_dashboards.py`, `tests/schema_cases/reply_cases_dashboards.py`,
  `tests/reply_snapshot.json`, `tests/tool_snapshot.json`

If `tools/dashboard_layout.py` passes 600 lines, move the three add tools and their models
unchanged into a new `tools/dashboard_objects.py` (`move_symbol`):

- `server.py` imports the new module.
- Update the imports in `tests/` and `tests/schema_cases/`.
- Add the new module to the tool modules named in `docs/architecture/architecture.md`, if
  that doc lists them.

## WHAT

```python
def _ignored_note(ignored: list[str], direction: str) -> str:
    """'x and y have no effect in a vert container.'; '' for no keys."""

def _place_zone(
    root: etree._Element,
    db: etree._Element,
    attrs: dict[str, str],
    box: tuple[int, int, int, int],
    parent_zone_id: str | None,
    given: set[str],
) -> tuple[etree._Element, list[str]]:
    """Add a zone on top of the layout, or at the end of a horz/vert container."""
```

New input on each add model:

```python
parent_zone_id: str | None = Field(
    default=None,
    description="Id of a horz/vert container; the zone goes to its end, sized along it by w or h",
)
```

Keep the text short: the tool list has about 812 characters left for the whole issue.

## HOW

- Each add tool replaces its `_add_zone(zones, zones, …)` and `_edge_notes` block with
  `zone, notes = _place_zone(root, db, attrs, (x, y, w, h), params.parent_zone_id, given)`.
- `given = params.model_fields_set & {"x", "y", "w", "h"}`.
- The rest stays in the tool: the title text, the formatted text and the background style
  of `tableau_add_dashboard_object`, written after the zone exists.
- `tableau_set_dashboard_layout` builds its "no effect" note with `_ignored_note`.
- `_place_zone` imports `_set_child_size`, `_in_flow`/`_DIMENSION`, `_is_content`, `Child`
  and `_fixed_px` from `dashboard_sizing` (already a dependency of `dashboard_xml`).

## ALGORITHM

```
if parent_zone_id is None: zone = _add_zone(own zones, *box); return zone, [_edge_notes([zone])]
parent = zone with that id in db.find("zones"); None ->
    refuse "only in a device layout" if found under devicelayouts, else "not found"
refuse if _zone_kind(parent) not in (horz, vert), or an ancestor <zones> has is-pixels true
zone = _add_zone(parent, own zones, *box, attrs); axis = w for horz, h for vert
share = box[axis] if axis in given else None; content = vert and kind in _TEXT_LIKE
try notes = _set_child_size(root, db, zone, share, refuse=not (content and share is None))
except ToolFailure: raise ToolFailure(add-tool wording)            # decision 4
notes += ignored note (given - {axis}), hidden-container note, "no longer even" note, 1 px note
```

## DATA

Returns `(zone, notes)`; the notes are short sentences for `_reply`. Suggested wording:

- Refusals:
  - `Zone '<id>' not found on '<dashboard>'.`
  - `Zone <id> is only in a device layout; give a zone of the dashboard itself.`
  - `Zone <id> is a <kind>, not a horz or vert container.`
  - `Zone <id> lies in a layout with pixel positions; give another container.`
- Full container on a fixed-size dashboard: `Container <id> has no room left for the new
  zone; make a child smaller with tableau_set_dashboard_layout, or give a smaller size.`
- Notes:
  - `Container <id> is hidden.`
  - `Container <id> is no longer even: its children are fixed at their share and the last
    chart fills the rest.` Only when `share is None`, the container was even before
    (`distribute-evenly`, or no visible fixed child) and is not even after.
  - `Zone <id> gets 1 px: the container is full, so it is practically invisible.` When the
    new zone ends with `fixed-size='1'`.
  - The planner's own notes and the fit notes as `_set_child_size` returns them.

Tool replies keep their head sentence (`Added filter zone 7 to 'Dash'.`).

## TESTS

`tests/tools/test_dashboard_place.py`. Each test asserts the place in the file (parent, last
child) and the form (`is-fixed`, `fixed-size`, `layout-strategy-id`):

- Decision 1:
  - Object, filter and container go to the end of a `vert` and of a `horz` container.
  - A title added to an existing column lands at the bottom.
  - Only `horz`/`vert` parents are accepted.
- Decision 2:
  - `h` given in a column fixes the zone.
  - `w`, `x`, `y` in a column have no effect, and the reply names them.
  - Defaults for `w`/`h` don't count as given.
- Decision 3: one test per refusal (unknown id, worksheet zone, device-layout-only zone,
  zone under `is-pixels='true'`), with the cached workbook unchanged. A hidden container
  is accepted and noted.
- Decision 4:
  - Full container: refused on a fixed-size dashboard, noted on an automatic one (with the
    1 px note).
  - A text without a size in a full column is added with a note.
- Decision 15 through the tool: a text added to an even column; the reply has the "no
  longer even" note.
- An object added to a column holding a chart gives the fit note.

Schema and reply cases:

- Add schema cases `add_dashboard_object-in_container` and `add_dashboard_filter-in_container`
  (parent `3`, the `vert` container of `BASE_TWB` in `tests/schema_cases/schema_case.py`),
  each with an xpath on the new last child of zone 3.
- Add a reply case for one of them.
- Regenerate `tests/reply_snapshot.json` (`UPDATE_REPLY_SNAPSHOT=1`) and the tool snapshot
  (`UPDATE_TOOL_SNAPSHOT=1`), review the diffs, and rerun.

Integration: `tests/test_mcp_client.py` (tool list size). If it fails and shortening this
step's new texts can't bring it under `TOOL_LIST_LIMIT`, write one line to
`pr_info/.blocked.txt` and stop.
