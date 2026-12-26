# Step 2: Adding the title zone keeps the title text

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) for
> issue #134. Step 1 is done: `_has_title_zone` exists in `dashboard_xml.py`. Write the
> tests first, then the code. Keep the text handling inline in
> `tableau_add_dashboard_object`, with no new helper. The step is one commit, with its tests
> passing.

## Precondition

`_has_title_zone` exists in `src/tableau_local_mcp/dashboard_xml.py`. If it doesn't, write
one line to `pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_layout.py`: `tableau_add_dashboard_object`;
  import `_has_title_zone`.
- `tests/tools/test_dashboard_title.py`: add tests.

## WHAT

- The "already has a title" check uses `_has_title_zone(db)` instead of its own
  `any(z.get("type-v2") == "title" ...)`. The error text stays the same.
- Title branch: without `text_content`, an existing title text stays, and `font_size` /
  `font_color` apply to its runs. Otherwise it behaves as today:
  `_set_layout_title(db, text_content or dashboard_name, font_size, font_color)`.
- No new function, no model change, no description change.

## HOW

- Add `_has_title_zone` to the `from tableau_local_mcp.dashboard_xml import (...)` list.
- Font values are already checked by `_check_font` before the zone is added, so the inline
  code writes them unchecked.

## ALGORITHM

```
elif obj_type == "title":
    runs = db.findall("layout-options/title/formatted-text/run")
    if not params.text_content and any(r.text for r in runs):
        for run in runs:                      # bold, italic, font name stay
            if params.font_size is not None: run.set("fontsize", params.font_size)
            if params.font_color is not None: run.set("fontcolor", params.font_color)
    else:
        _set_layout_title(db, params.text_content or params.dashboard_name,
                          params.font_size, params.font_color)
```

## DATA

The reply is unchanged: zone ID, position, edge notes.

## TESTS

Add to `tests/tools/test_dashboard_title.py`. Each test starts from dashboard "D" created
with `show_title=False`.

- `test_title_object_keeps_existing_text_and_format`: set `title="<b>Hello</b>"` with
  `tableau_modify_dashboard`, then add `object_type="title"` without `text_content`, with
  `font_size="20"` and `font_color="#FF0000"`. Assert:
  - the run texts in `layout-options/title` are still `["Hello"]`;
  - the run still has `bold="true"`, and now has `fontsize="20"` and `fontcolor="#FF0000"`;
  - the dashboard has a `type-v2="title"` zone;
  - a following `tableau_modify_dashboard` with `title="Hello"` has no note, so the text
    shows in the zone;
  - the file is schema-valid.
- `test_title_object_with_empty_text_keeps_existing_text`: same as above with
  `text_content=""` and no font values. The text and its formatting are unchanged.
- `test_title_object_without_any_title_uses_dashboard_name`: no title text at all, then add
  the title object without `text_content`. The run texts are `["D"]`.
- `test_title_object_with_text_replaces_title`: an existing title, then add the title
  object with `text_content="New"`. The run texts are `["New"]`, as today.

The existing tests `test_title_object_writes_layout_options_title` and
`test_title_object_on_titled_dashboard_is_an_error` in
`tests/tools/test_dashboard_layout.py` must still pass without changes.

Slow or integration tests: none.
