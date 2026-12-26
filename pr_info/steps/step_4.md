# Step 4 — `tableau_add_dashboard_object`: no empty text zones, no dropped `text_content`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`) only.
Write the tests first, see them fail, then implement. One commit: tests + implementation, all
project checks passing.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py` — new `_has_text`, next to `_add_formatted_text`
- `src/tableau_local_mcp/tools/dashboard_layout.py` — `tableau_add_dashboard_object`
- `tests/tools/test_titles_and_texts.py` — add tests

## WHAT

```python
def _has_text(text: str) -> bool:
    """Tell whether text shows anything once <b>/<i> tags and whitespace are removed."""
    return bool(_STYLE_TAG.sub("", text).strip())
```

It reuses `_STYLE_TAG`, the tags `_add_formatted_text` turns into bold/italic runs.

## HOW

`dashboard_layout.py` imports `_has_text` from `dashboard_xml`. Both checks go next to the
existing `url` check, before `_add_zone`, so a refused call changes nothing.

## ALGORITHM

```
if obj_type == "text" and not _has_text(params.text_content or ""):
    return "Error: object_type 'text' needs text_content; for an empty area use object_type 'blank'."
if obj_type in ("blank", "image", "web") and _has_text(params.text_content or ""):
    return f"Error: object_type '{obj_type}' takes no text_content; use object_type 'text' for text."
...
if obj_type == "text": _add_formatted_text(zone, params.text_content, font_size, font_color)
```

(The old `and params.text_content` guard on the text branch goes; the check above covers it.)

## DATA

Error strings as above; success reply unchanged.

## TESTS

Add to `tests/tools/test_titles_and_texts.py`; each error case asserts the workbook is unchanged.

- `object_type="text"` with `text_content` omitted, `""`, `"   "`, `"<b></b>"`, `"<b> </b><i></i>"`:
  error naming `blank`.
- `object_type="text"` with `"<b>Hi</b>"`: success, one run "Hi" (bold).
- `object_type` `blank`, `image`, `web` (with `url` where needed) and `text_content="Hi"`: error.
- `object_type="blank"` with `text_content=""`: success.

Slow or integration tests: `tests/schema_cases/test_schema_cases.py`.
