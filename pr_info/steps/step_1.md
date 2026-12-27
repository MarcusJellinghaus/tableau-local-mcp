# Step 1: Row bands follow the background

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 1 only: tests first, then the
code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/tools/themes.py` — `tableau_apply_theme`, section "2g) Row banding"
- `tests/tools/test_themes.py`
- `tests/schema_cases/cases_look.py` — case `apply_theme-background_color`
- `tests/LLM_TEST_PLAN.md` — LOOK-08

## WHAT

No new function. One changed condition in `tableau_apply_theme`.

## ALGORITHM

```
band = params.row_band_color or params.background_color
if band:
    for el in ("pane", "header", "cell"):
        _set_fmt(_get_rule(el), "band-color", band, scope="rows")
    _set_fmt(_get_rule("table"), "band-size", "1", scope="rows")
```

Comment above it: the background as band colour hides Tableau's default bands, which are
near-white and make light text unreadable.

## DATA

Written XML per targeted worksheet, `table/style`:

- `style-rule[@element='pane'|'header'|'cell']/format attr='band-color' scope='rows' value=<band>`
- `style-rule[@element='table']/format attr='band-size' scope='rows' value='1'`

Reply unchanged.

## TESTS

`tests/tools/test_themes.py` — add a helper and one parametrized test:

```python
def _band_formats(path: Path) -> list[tuple[str, dict[str, str]]]:
    """(rule element, format attributes) of every band-color/band-size format of Sheet 1."""
```

`test_row_bands(workbook, kwargs, expected)`, comparing the exact format attributes:

| id | kwargs | expected |
|---|---|---|
| `background` | `background_color='#111111'` | pane/header/cell `{"attr": "band-color", "scope": "rows", "value": "#111111"}`, table `{"attr": "band-size", "scope": "rows", "value": "1"}` |
| `row-band-wins` | `background_color='#111111', row_band_color='#222222'` | same with `#222222` |
| `row-band-without-background` | `row_band_color='#222222'` | same with `#222222` |
| `neither` | `text_color='#FFFFFF'` | `[]` |

`tests/schema_cases/cases_look.py` — `apply_theme-background_color`: add a predicate on the
style, e.g. `[style-rule[@element='pane']/format[@attr='band-color'][@scope='rows'][@value='#0B0D17']]`,
keeping the existing predicates. No new case (the reply snapshot stays unchanged).

`tests/LLM_TEST_PLAN.md` — LOOK-08 Check: add that the rows show no light bands: `band-color`
with `scope='rows'` in `pane`, `header` and `cell` equals the background.

Slow or integration tests: none.
