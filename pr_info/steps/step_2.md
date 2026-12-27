# Step 2: Dashboard title colour

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 2 only: tests first, then the
code, then make all checks pass. One commit. Step 1 is done.

## WHERE

- `src/tableau_local_mcp/tools/themes.py`
- `tests/tools/test_themes.py`
- `tests/schema_cases/cases_look.py` — case `apply_theme-dashboard_background_color`

## WHAT

New module-level helper next to `_style_rule`:

```python
def _remove_format(style: etree._Element, element: str, attr: str) -> None:
    """Remove every ``attr`` format from the ``element`` rules of a ``<style>``.

    A rule left without children is removed too.
    """
```

It replaces the existing loop that removes `background-color` from the old `dashboard` rule
(same behaviour: other formats of that rule stay).

In `tableau_apply_theme`: compute `title_color = params.header_font_color or params.text_color`
once, before the worksheet loop; section "2c" uses it instead of its local `hc`.

## ALGORITHM

Dashboard section of `tableau_apply_theme`:

```
if dash is not None and title_bg:
    ds = _dashboard_style(dash)
    if dash_bg:
        _set_fmt(_style_rule(ds, "table"), "background-color", dash_bg)
        _remove_format(ds, "dashboard", "background-color")   # Tableau ignores it there
        if title_color: _set_fmt(_style_rule(ds, "dash-title"), "color", title_color)
        else:           _remove_format(ds, "dash-title", "color")
    _set_fmt(_style_rule(ds, "dash-subtitle"), "background-color", title_bg)
```

`_remove_format`:

```
for rule in style.findall(f"style-rule[@element='{element}']"):
    for fmt in rule.findall(f"format[@attr='{attr}']"):
        rule.remove(fmt)
    if len(rule) == 0:
        style.remove(rule)
```

## DATA

With `dashboard_background_color` and a text colour, the dashboard's `<style>` holds
`<style-rule element="dash-title"><format attr="color" value="#ffffff"/></style-rule>`.
Title runs (`layout-options/title/formatted-text/run/@fontcolor`) are not touched. Reply
unchanged.

## TESTS

`tests/tools/test_themes.py`:

- helper `_title_rule(dash) -> bytes | None`: `etree.tostring` of the dashboard's
  `style/style-rule[@element='dash-title']`, or None. Every `_apply` stores a fresh deep
  copy of the tree, so tests pass `_find_dashboard(workbook, "Dash")`, looked up again after
  each apply, to `_title_rule`, as the existing tests do. Never reuse a `dash` element
  fetched before the call.
- `test_dashboard_title_colour(workbook, kwargs, expected)`, parametrized, all with
  `dashboard_name='Dash'` and `dashboard_background_color='#0b5345'`; compares exact XML:

  | id | kwargs | expected |
  |---|---|---|
  | `text-colour` | `text_color='#ffffff'` | `b'<style-rule element="dash-title"><format attr="color" value="#ffffff"/></style-rule>'` |
  | `header-before-text` | `text_color='#cccccc', header_font_color='#ffffff'` | same, `#ffffff` |

- `test_second_call_without_text_colour_removes_title_colour`: first call with
  `text_color`, second call with `dashboard_name='Dash'` and `dashboard_background_color`,
  no text colour (without `dashboard_name` the tool refuses the call) → `_title_rule` is None.
- `test_without_dashboard_background_title_is_untouched`: first call with
  `dashboard_name`, `dashboard_background_color` and `text_color='#ffffff'`; second call
  with `dashboard_name`, `background_color` and `text_color='#000000'`, without
  `dashboard_background_color` → `_title_rule` still equals exactly the first call's XML,
  `b'<style-rule element="dash-title"><format attr="color" value="#ffffff"/></style-rule>'`.
- `test_title_runs_keep_their_colour`: `_dashboard(workbook, "Dash", title="Hello")`, set
  `fontcolor='#ff0000'` on its `layout-options/title/formatted-text/run`, apply with
  `dashboard_background_color` and `text_color` → the run still has `#ff0000`, and the
  `dash-title` rule is written.
- The existing tests on the old `dashboard` rule keep passing unchanged.

`tests/schema_cases/cases_look.py` — `apply_theme-dashboard_background_color`: add
`"text_color": "#FFFFFF"` to the arguments and a predicate
`[style-rule[@element='dash-title']/format[@attr='color'][@value='#FFFFFF']]` on the
dashboard's style, keeping the existing predicates. No new case.

Slow or integration tests: none.
