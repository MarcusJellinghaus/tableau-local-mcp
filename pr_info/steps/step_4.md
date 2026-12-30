# Step 4: Removing an image or sheetless inner container keeps a worksheet's size

## WHERE

- `src/tableau_local_mcp/dashboard_sizing.py`: `_is_free`, one small helper
- `tests/test_dashboard_sizing_blank.py`

## WHAT

```python
def _is_free(zone: etree._Element) -> bool  # signature unchanged
def _keeps_own_height(zone: etree._Element, container: etree._Element) -> bool
```

`_keeps_own_height` docstring: an image or a `horz`/`vert` without a sheet in a
column with unsized content and no free sheet, the condition `_plan` uses for
`_OWN_HEIGHT`; such a child keeps its own height and doesn't fill the rest.

`_is_free` docstring: also false for such a child.

## HOW

`_remove_zones` repairs a container only when it lost a free child
(`_repair_container` clears the last sheet's fixed size). With this change, losing an
image or sheetless inner container in such a column no longer triggers the repair;
losing a blank or web page still does, and so does losing an unfixed image or
sheetless container in a column without unsized content. `_repair_container` also
uses `_is_free` to see whether a free child is left; an own-height child left behind
no longer counts as one.

## ALGORITHM

```
_keeps_own_height(zone, container):
    if _zone_kind(container) != "vert" or _zone_kind(zone) not in _OWN_HEIGHT or _sheets_in(zone):
        return False
    siblings = [s for s in container.findall("zone") if not _is_hidden(s) and s.get("is-fixed") not in _TRUE]
    kinds = [Child(_zone_kind(s), None, bool(_sheets_in(s))) for s in siblings]
    content = any(_is_content("vert", c) for c in kinds)
    free_sheet = any(c.has_sheet and not _is_content("vert", c) for c in kinds)
    return content and not free_sheet
```

In `_is_free`, before the final `return`:

```
if _keeps_own_height(zone, container):
    return False
```

## DATA

Unchanged.

## TESTS

Write first, in `tests/test_dashboard_sizing_blank.py`:

1. Parametrized over the item: build `[worksheet 'Sheet 1' '300px', color-legend
   'Sheet 1']`, add the item into the root `vert` with the add tools (blank, web page,
   image, vertical container), then remove it with
   `tableau_modify_dashboard(remove_zone_id=...)`:
   - blank, web page → the worksheet has neither `is-fixed` nor `fixed-size`
   - image, container → the worksheet keeps `is-fixed='true' fixed-size='300'`
2. Column without unsized content (as today): build `[worksheet 'Sheet 1' '300px',
   {"type": "vert", "children": [{"type": "text", "text": "Note"}]}]`, then drop
   `is-fixed` and `fixed-size` from the inner `layout-flow` zone in the stored tree
   (as a file Tableau wrote), remove that zone with
   `tableau_modify_dashboard(remove_zone_id=...)` → the worksheet has neither
   `is-fixed` nor `fixed-size`.

Reuse the build/add helpers written in step 2. The existing
`test_removing_the_blank_lets_the_sheet_fill_the_column` may be folded into test 1.

Slow or integration tests: none.

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_4.md`. Implement step 4
> only, test first: add the removal tests to `tests/test_dashboard_sizing_blank.py`,
> see test 1 fail for image and container, then add `_keeps_own_height` and use it
> in `_is_free` in `src/tableau_local_mcp/dashboard_sizing.py` as described. Run the
> project's checks and the full test suite, then commit once.
