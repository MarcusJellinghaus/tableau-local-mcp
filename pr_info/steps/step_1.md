# Step 1: Note when a title is set on a dashboard without a title zone

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) for
> issue #134. Write the tests first, then the code. Keep it minimal: one helper in
> `dashboard_xml.py` and a few changed lines in `tableau_modify_dashboard`. The step is one
> commit, with its tests passing.

## Precondition

Check main for a shared zone-kind reader from #99 or #131, e.g. in `xml_helpers.py`. If
there is one, `_has_title_zone` uses it. If there is none, compare `type-v2`. Neither case
is a blocker.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`: new function `_has_title_zone`.
- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_modify_dashboard`, title branch;
  import `_has_title_zone`.
- `tests/tools/test_dashboard_title.py`: new file.

## WHAT

```python
def _has_title_zone(db: etree._Element) -> bool:
    """Tell whether the dashboard's own zones include a title zone.

    Hidden title zones count. Zones of phone and tablet layouts (``devicelayouts``)
    don't: they don't show the dashboard's title.
    """
```

## HOW

- `dashboards.py` adds `_has_title_zone` to its `from tableau_local_mcp.dashboard_xml import (...)`.
- The note is a module-level constant in `dashboards.py`, e.g. `_TITLE_NOT_SHOWN`, with the
  exact text from the summary.
- No change to the input model or the tool description.

## ALGORITHM

```
_has_title_zone(db):
    zones = db.find("zones")                      # own zones only, never devicelayouts
    return zones is not None and any(z.get("type-v2") == "title" for z in zones.iter("zone"))

tableau_modify_dashboard, title branch (after the remove_zone_id branch, as today):
    _set_layout_title(db, params.title)
    if params.title and not _has_title_zone(db): changes.append(_TITLE_NOT_SHOWN)
    else: changes.append(f"Title → '{params.title}'")
```

## DATA

- `_has_title_zone` returns `bool`.
- The reply has the same structure as today. Only the title bullet changes:
  `- Title set, but not shown: the dashboard has no title zone. Add one with tableau_add_dashboard_object (object_type "title") and give x/y/w/h where there is room.`

## TESTS

New file `tests/tools/test_dashboard_title.py`. It uses the fixtures `sheet_workbook`,
`dashboard_workbook`, `run_tool` and `schema_errors` from the conftest files.
`dashboard_workbook` is dashboard "D" with Sheet 1 in the vertical layout: root
`layout-basic` → flow container → title zone + sheet zone. Tests find the title zone and
its container by `type-v2` rather than by fixed ids.

- `test_title_with_title_zone_reply_as_today`: parametrized over a plain title zone and one
  with `hidden="true"` set in the XML. The reply contains `Title → 'Hello'` and not the
  note.
- `test_title_without_title_zone_has_note`: parametrized over setups, each leaving "D"
  without a title zone in its own zones. Then `title="Hello"`. Assert the reply starts with
  `✅`, contains the note, and doesn't contain `Title → `. Assert the text is written to
  `layout-options/title` and the file is schema-valid. Setups:
  - created with `show_title=False`;
  - after `tableau_build_layout_tree` with a `vert` root holding the worksheet;
  - title zone removed by an earlier `remove_zone_id` call;
  - the title zone's container removed by an earlier `remove_zone_id` call;
  - created with `show_title=False`, plus a `type-v2="title"` zone written into
    `devicelayouts/devicelayout/zones` (phone layout only).
- `test_remove_title_zone_and_set_title_in_one_call`: `remove_zone_id` of the title zone
  and `title="Hello"` in the same call. The reply lists `Removed zone …` and has the note.
- `test_empty_title_without_title_zone_has_no_note`: created with `show_title=False`, then
  `title=""`. The reply contains `Title → ''` and not the note.

Slow or integration tests: none.
