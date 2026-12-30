# Step 2: Planner — images and sheetless inner containers keep their own height, a web page fills the rest

## WHERE

- `src/tableau_local_mcp/dashboard_sizing.py`: `_plan`, two new constants
- `tests/test_dashboard_sizing_blank.py`: new tests (module docstring widened to
  images, web pages and inner containers)

## WHAT

```python
_OWN_HEIGHT = ("image", "horz", "vert")  # beside a column's content: never fixed
_FILLS = ("blank", "web")                # beside a column's content: the last fills the rest
def _plan(direction, children, length, exact, refuse=True) -> Plan  # signature unchanged
```

## HOW

Only `_plan` changes. Both paths reach it already: the layout tree via
`dashboard_build._build_children`, the add tools via `_place_zone` →
`_set_child_size`. Kinds are the `_zone_kind` words (`image` from `bitmap`, `web`,
`horz`/`vert` from `layout-flow`), which are also the layout-tree node types.

## ALGORITHM

In `_plan`, with `own: list[int] = []` set beside `computed = False`; inside the
`else:` branch (free children exist):

```
fill = [i for i in free if children[i].kind in _FILLS]
if content and not sheets: own = [i for i in free if children[i].kind in _OWN_HEIGHT]
kept = sheets[-1] if sheets else (fill[-1] if content and fill else None)
shared = [i for i in free if i != kept and i not in own]
note "fixed at their share" only if shared and kept is None and not exact; computed = bool(shared)
```

Then in the loop writing `px`: `extents[i] = value` for every `i != kept`, but
`fixed[i] = value` only when `i not in own`. Update the comment above `fit`
("every visible child but the kept one is fixed, content or keeps its own height").
`share` stays `rest / len(free)`.

## DATA

`Plan` unchanged. For `[legend, image, blank, web]` in 900 px, not exact:
`kept_free == 3`, `fixed == [None, None, 300, None]`, `extents[1] == 300`.

## TESTS

Write first, in `tests/test_dashboard_sizing_blank.py`:

1. `_plan` parametrized (`"vert"`, 900, `exact=False`), asserting `kept_free`,
   `fixed`, and no "fixed at their share" note:
   - `[legend, image]` → kept None, `[None, None]`
   - `[legend, web]` → kept 1, `[None, None]`
   - `[legend, Child("vert", None, False)]` → kept None, `[None, None]`
   - `[title, image]` → kept None, `[None, None]`
   - `[legend, image, Child("horz", None, False), image]` → all None
   - mix `[legend, blank, image, web]` → kept 3, `[None, 300, None, None]`
   - mix `[legend, web, blank]` → kept 2, `[None, 450, None]`
2. Stays as today: a container holding a sheet (`Child("vert", None, True)`) beside a
   legend is the kept child; an image in a row (`"horz"`, beside a `200px` legend) is
   fixed; an image with a size keeps it; an image beside a free worksheet is fixed.
3. Layout tree (the #245 guard), parametrized over the inner container: build
   `{"type": "vert", "children": [worksheet 'Sheet 1' '300px', color-legend
   'Sheet 1', <inner>]}` with `<inner>` one of
   - `vert`: `{"type": "vert", "children": [{"type": "text", "text": "Note"}]}`
   - `horz`: the inner row with two filter cards the issue checked in Tableau,
     `{"type": "horz", "children": [two "filter" nodes of 'Sheet 1']}` on fields
     the worksheet filters on (as in `tests/schema_cases/cases_dashboards.py`; give
     the test workbook these worksheet filters if `BASE_TWB` has none).

   In both, the inner `layout-flow` zone has neither `is-fixed` nor `fixed-size`,
   and neither has the legend. Docstring: this fails when the planner no longer
   recognises the layout-tree word `vert` or `horz`.
4. Adding step by step with the tools: build `[worksheet 'Sheet 1' '300px',
   color-legend]`, then add into the root `vert` (its id as `parent_zone_id`), in this
   order, asserting after the last add: `tableau_add_dashboard_object` blank;
   `tableau_add_dashboard_object` image (`url='https://example.com/a.png'`);
   `tableau_add_dashboard_object` web (`url='https://example.com'`);
   `tableau_add_dashboard_container` vertical. Expected: blank `is-fixed='true'`;
   image, web zone, new container and legend without `is-fixed`; the worksheet keeps
   `fixed-size='300'`.

Slow or integration tests: none.

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_2.md`. Implement step 2
> only, test first: add the tests to `tests/test_dashboard_sizing_blank.py`, see them
> fail, then change `_plan` in `src/tableau_local_mcp/dashboard_sizing.py` with the
> constants `_OWN_HEIGHT` and `_FILLS` as described. Don't touch `_free_runs` or
> `_is_free` (later steps). Fix existing tests only if they expected a fixed image,
> web page or sheetless container beside a column's content. Run the project's
> checks and the full test suite, then commit once.
