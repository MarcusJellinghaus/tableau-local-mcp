# Step 5: fixed size

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_5.md`). Implement step 5 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bugs fixed

- `tableau_modify_dashboard`: a new width on an automatic dashboard leaves it automatic.
- `tableau_set_dashboard_size`: switching to fixed leaves `sizing-mode="automatic"` or `"range"`.
- `tableau_set_dashboard_size`: `fixed` with only a width silently resets the height to 800.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`
- `src/tableau_local_mcp/tools/dashboards.py` (`tableau_create_dashboard`, `tableau_modify_dashboard`)
- `src/tableau_local_mcp/tools/dashboard_layout.py` (`tableau_set_dashboard_size`)
- `tests/tools/test_dashboards.py`, `tests/tools/test_dashboard_layout.py`

## WHAT

```python
def _set_fixed_size(size: etree._Element, width: int | None, height: int | None) -> tuple[int, int]:
    """Make the size fixed; a missing dimension keeps its current fixed value.

    Raises:
        ValueError: If a dimension is missing and the dashboard has no fixed value for it.
    """
```

## HOW

- `create_dashboard`: `_set_fixed_size(size, params.width, params.height)` instead of the four `set` calls.
- `modify_dashboard`: if `new_width` or `new_height` is given →
  `w, h = _set_fixed_size(_dashboard_size(db), params.new_width, params.new_height)`; one change line
  `Size → fixed {w}×{h}px`.
- `set_dashboard_size` `fixed`: same helper; drop the 1000/800 defaults; `desc = f"Fixed {w}×{h}"`.
- Each tool catches `ValueError` before its generic `except` and returns `f"Error: {e}"`.

## ALGORITHM

```
def current(dim):  # dim in ("width", "height")
    if size.get("sizing-mode") in ("automatic", "range"): return None
    lo, hi = size.get("min" + dim), size.get("max" + dim)
    return int(hi) if hi is not None and lo == hi else None
w = width if width is not None else current("width"); same for h
if w is None or h is None: raise ValueError("The dashboard has no fixed size to keep; give both width and height.")
set minwidth = maxwidth = w, minheight = maxheight = h, sizing-mode = "fixed"; return w, h
```

## DATA

`(width, height)` that was written.

## TESTS

- `tests/tools/test_dashboard_layout.py` (`set_dashboard_size`):
  - automatic → fixed with both → `sizing-mode="fixed"`, min = max, `schema_errors == []`;
  - range → fixed → `sizing-mode="fixed"`;
  - fixed 1200×900 dashboard, `fixed` with only `width=800` → height stays 900;
  - automatic dashboard, `fixed` with only a width → `Error …`, workbook unchanged.
- `tests/tools/test_dashboards.py` (`modify_dashboard`):
  - automatic dashboard + `new_width` and `new_height` → fixed;
  - automatic dashboard + only `new_width` → `Error …`;
  - created (fixed) dashboard + only `new_width` → height kept.
- Existing tests that exercise this step: `tests/test_failed_calls.py` (`dashboard_size`, `modify_dashboard`).
- Slow / integration tests: none.
