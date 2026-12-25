# Step 7: formatted text — bold, italic, font size and colour

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_7.md`). Implement step 7 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bugs fixed

- `tableau_add_dashboard_object`: `<b>` / `<i>` in `text_content` are written as plain text.
- `font_size="12pt"` or `font_color="red"` writes invalid values.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`
- `src/tableau_local_mcp/tools/dashboard_layout.py` (`tableau_add_dashboard_object`, `text` branch; field descriptions)
- `tests/tools/test_dashboard_layout.py`

## WHAT

```python
def _check_color(value: str) -> str:
    """Return value if it is #RRGGBB. Raises: ValueError otherwise."""

def _add_formatted_text(
    parent: etree._Element, text: str, font_size: str | None = None, font_color: str | None = None
) -> etree._Element:
    """Append <formatted-text> with one <run> per <b>/<i> segment.

    Raises:
        ValueError: If font_size is not a whole number above 0 or font_color is not #RRGGBB.
    """
```

## HOW

- The `text` branch of `add_dashboard_object` calls `_add_formatted_text(zone, params.text_content,
  params.font_size, params.font_color)` instead of building the run itself.
- `add_dashboard_object` catches `ValueError` → `f"Error: {e}"`.
- Field descriptions (not in `tests/tool_snapshot.json`):
  - `font_size`: "Font size in points, a whole number such as '12'";
  - `font_color`: "Font color as #RRGGBB";
  - `text_content`: unchanged (it already promises `<b>`, `<i>`).

## ALGORITHM

```
validate font_size (str.isdigit() and int > 0) and font_color (_check_color) first
ft = SubElement(parent, "formatted-text"); bold = italic = False
for part in re.split(r"(</?[bi]>)", text):
    if part in ("<b>", "</b>"): bold = part == "<b>"; continue
    if part in ("<i>", "</i>"): italic = part == "<i>"; continue
    if part: run = SubElement(ft, "run"); run.text = part; set bold/italic="true" when on; set fontsize/fontcolor if given
return ft
```

## DATA

`<formatted-text><run>Total </run><run bold="true">Sales</run></formatted-text>`.

## TESTS

`tests/tools/test_dashboard_layout.py`:

- `text_content="Total <b>Sales</b> <i>2026</i>"` → runs `Total `, `Sales` (`bold="true"`), ` `,
  `2026` (`italic="true"`); no run text contains `<`; `schema_errors == []`;
- `font_size="12pt"` → `Error …`; `font_color="red"` → `Error …`;
- `font_size="12", font_color="#FF0000"` → run `fontsize="12" fontcolor="#FF0000"`, `schema_errors == []`.

Slow / integration tests: `tests/test_tool_snapshot.py` must still pass unchanged.
