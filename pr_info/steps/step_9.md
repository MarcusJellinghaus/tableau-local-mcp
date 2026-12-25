# Step 9: object types and background in `tableau_add_dashboard_object`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_9.md`). Implement step 9 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bug fixed

`tableau_add_dashboard_object` writes the undeclared attributes `type`, `image` and `background-color`.
The decision for object type `title` is part of this step.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_layout.py` (`tableau_add_dashboard_object`)
- `tests/tools/test_dashboard_layout.py`

## WHAT / HOW

All checks come before `_add_zone`:

- object type not in `text, title, blank, image, web` → the existing error;
- `image`/`web` without `url` → `"Error: object_type '<t>' needs url."`;
- `title` when `zones.iter("zone")` has a zone with `type-v2="title"` →
  `"Error: Dashboard 'D' already has a title; change its text with tableau_modify_dashboard."`;
- `background_color` → `_check_color` (from step 7).

Zone attributes per type (`attrs` for `_add_zone`):

| type | attrs | children |
|---|---|---|
| text | `type-v2="text"`, `is-centered="false"` | `_add_formatted_text` (step 7) |
| title | `type-v2="title"` | none; `_set_dashboard_title(db, text_content or dashboard_name, font_size, font_color)` |
| blank | `type-v2="empty"` | — |
| image | `type-v2="bitmap"`, `param=url`, `image-file-url=url` | — |
| web | `type-v2="web"`, `url=url` | — |

Background: after the children, append
`<zone-style><format attr="background-color" value="#…"/></zone-style>`, the zone's last child.

## ALGORITHM

```
validate (see above)
zone = _add_zone(zones, zones, x, y, w, h, ATTRS[type])
if type == "text" and text_content: _add_formatted_text(zone, ...)
if type == "title": _set_dashboard_title(db, ...)
if background_color: style = SubElement(zone, "zone-style"); SubElement(style, "format", attr="background-color", value=color)
```

## DATA

Reply unchanged.

## TESTS

`tests/tools/test_dashboard_layout.py`, parametrised over the five types:

- `schema_errors == []`;
- the zone has the `type-v2` and other attributes from the table and no `type`, `image` or
  `background-color` attribute;
- `background_color="#112233"` → `zone-style/format[@attr='background-color'][@value='#112233']` is the
  last child; `background_color="blue"` → `Error …`;
- `image` without `url` → `Error …`;
- `title` on a dashboard created with `show_title=False` (no title zone) writes `layout-options/title`
  and a `type-v2="title"` zone;
- `title` on "D" from `dashboard_workbook` (created with the default `show_title=True`, so it has a
  title zone) → `Error …` naming `tableau_modify_dashboard`.
- For the parametrised cases, `title` uses the `show_title=False` dashboard.

Existing tests that exercise this step: `tests/test_failed_calls.py` (`dashboard_object`).
Slow / integration tests: none.
