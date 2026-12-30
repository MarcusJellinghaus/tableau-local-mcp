# Step 4: Removing an image or sheetless inner container keeps a worksheet's size

## WHERE

- `src/tableau_local_mcp/dashboard_sizing.py`: `_is_free`
- `tests/test_dashboard_sizing_blank.py`

## WHAT

```python
def _is_free(zone: etree._Element) -> bool  # signature unchanged
```

Docstring: also false for an image or a `horz`/`vert` without a sheet in a column:
it keeps its own height and doesn't fill the rest.

## HOW

`_remove_zones` repairs a container only when it lost a free child
(`_repair_container` clears the last sheet's fixed size). With this change, losing an
image or sheetless inner container in a column no longer triggers the repair; losing a
blank or web page still does. `_repair_container` also uses `_is_free` to see whether
a free child is left; an image left behind no longer counts as one.

## ALGORITHM

In `_is_free`, before the final `return`:

```
kind = _zone_kind(zone)
if direction == "vert" and kind in _OWN_HEIGHT and not _sheets_in(zone):
    return False
return not _is_content(direction, Child(kind, None, False))
```

## DATA

Unchanged.

## TESTS

Write first, in `tests/test_dashboard_sizing_blank.py`, parametrized over the item:
build `[worksheet 'Sheet 1' '300px', color-legend 'Sheet 1']`, add the item into the
root `vert` with the add tools (blank, web page, image, vertical container), then
remove it with `tableau_modify_dashboard(remove_zone_id=...)`:

- blank, web page → the worksheet has neither `is-fixed` nor `fixed-size`
- image, container → the worksheet keeps `is-fixed='true' fixed-size='300'`

Reuse the build/add helpers written in step 2. The existing
`test_removing_the_blank_lets_the_sheet_fill_the_column` may be folded into this
parametrized test.

Slow or integration tests: none.

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_4.md`. Implement step 4
> only, test first: add the parametrized removal test to
> `tests/test_dashboard_sizing_blank.py`, see it fail for image and container, then
> change `_is_free` in `src/tableau_local_mcp/dashboard_sizing.py` as described. Run
> the project's checks and the full test suite, then commit once.
