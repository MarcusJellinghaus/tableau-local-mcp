# Step 8: dashboard title

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_8.md`). Implement step 8 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bug fixed

`tableau_modify_dashboard` writes the title to `<title>` directly under the dashboard, which is invalid.
`tableau_create_dashboard` uses `<layout-options><title>`, so such a dashboard ends up with two titles.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`
- `src/tableau_local_mcp/tools/dashboards.py` (`tableau_create_dashboard`, `tableau_modify_dashboard`)
- `tests/tools/test_dashboards.py`

## WHAT

```python
def _set_dashboard_title(
    db: etree._Element, text: str, font_size: str | None = None, font_color: str | None = None
) -> None:
    """Write the title to layout-options/title, the dashboard's first child; drop a stray <title>."""
```

## HOW

- `create_dashboard`: replace the inline `layout-options` block with
  `_set_dashboard_title(dash, params.title)` (same condition as today).
- `modify_dashboard`: replace the `<title>` block with `_set_dashboard_title(db, params.title)`.

## ALGORITHM

```
for stray in db.findall("title"): db.remove(stray)
lo = db.find("layout-options")
if lo is None: lo = _insert_in_order(db, "layout-options", _DASHBOARD_ORDER)
old = lo.find("title"); if old is not None: lo.remove(old)
title = Element("title"); lo.insert(0, title)
_add_formatted_text(title, text, font_size, font_color)
```

## DATA

`<dashboard><layout-options><title><formatted-text><run>Sales</run></formatted-text></title></layout-options>…`

## TESTS

`tests/tools/test_dashboards.py`:

- `modify_dashboard(title="New")` on a dashboard created with `title="Old"` → exactly one `title` element,
  under `layout-options`, with text "New"; no `dashboard/title`; `schema_errors == []`;
- a dashboard with a stray `<title>` child (inserted by the test) → it is removed by `modify_dashboard(title=…)`;
- `create_dashboard(title="T")` → `layout-options` is the dashboard's first child, `schema_errors == []`.

Slow / integration tests: none.
