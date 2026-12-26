# Step 7: colour checks of `tableau_set_axis` and `tableau_apply_theme`

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 7 only: tests first, then the
code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py` (`_check_color` option)
- `src/tableau_local_mcp/tools/formatting.py` (`tableau_set_axis`)
- `src/tableau_local_mcp/tools/themes.py` (`tableau_apply_theme`)
- Tests: `tests/test_dashboard_xml.py` (new, for `_check_color`; mirrors `dashboard_xml.py`),
  `tests/tools/test_formatting.py`, `tests/tools/test_themes.py`,
  `tests/schema_cases/cases_look.py`

## WHAT

```python
def _check_color(value: str, alpha: bool = False) -> str:
    """Check ``value`` is #RRGGBB, or with alpha=True also #AARRGGBB.

    Raises:
        ValueError: "Color '<v>' must be #RRGGBB, such as '#FF0000'." (with alpha:
            "… #RRGGBB or #AARRGGBB …").
    """
```

## HOW

- `tableau_set_axis`: `tick_color` → `_check_color(tick_color)` before the tree is touched.
- `tableau_apply_theme`: in the "validate everything" block, check `background_color`,
  `text_color`, `header_font_color`, `dashboard_background_color`, `border_color`,
  `row_band_color` and `mark_color` with `_check_color(value, alpha=True)` (the tool documents
  `#AARRGGBB`). `ValueError` → `Error: …` before any purge.
- Field descriptions of `tableau_apply_theme` say: `#RRGGBB` or `#AARRGGBB`.

## ALGORITHM

```
pattern = r"#[0-9A-Fa-f]{6}" + (r"(?:[0-9A-Fa-f]{2})?" if alpha else "")
if not re.fullmatch(pattern, value): raise ValueError(message)
return value
```

## DATA

Error replies: `Error: Color 'red' must be #RRGGBB or #AARRGGBB, such as '#FF0000'.`

## Size

`formatting.py` is at risk (summary, "600-line limit"). If the step would push it past 600,
`tableau_format_field` with its input model moves to a new `tools/formatting_field.py`
(registered in `server.py`), unless step 6 already moved it; the step says so.

## TESTS

- `tests/test_dashboard_xml.py`, `_check_color`: `#00000000` passes only with `alpha=True`; `zz`, `red` fail.
- `test_themes.py`: `row_band_color='red'` and `mark_color='zz'` return `Error` and leave the
  cache unchanged; `border_color='#00000000'` still works.
- `test_formatting.py`: `tick_color='blue'` returns `Error`.
- Cases (`cases_look.py`): `tableau_set_axis` with `tick_color='#112233'` (xpath on the
  `tick-color` format) and with `title`; `tableau_apply_theme` with `background_color` and
  `row_band_color`.
- Slow / integration tests: none.
