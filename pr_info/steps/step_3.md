# Step 3: Zone formatter in `dashboard_xml.py`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md` (issue #99). Write the
tests first, then the code, and make all checks pass. One commit.

## WHERE

`src/tableau_local_mcp/dashboard_xml.py`: new `_format_zone_block`, `_format_dashboard_overview`,
below the reader of step 2 and separate from it.

## WHAT

```python
def _format_zone_block(layout: DashboardLayout) -> str:
    """Header plus one line per zone: id kind name x,y w×h, nested by two spaces."""

def _format_dashboard_overview(layout: DashboardLayout) -> str:
    """One line: name, size, number of zones and of worksheet zones."""
```

## ALGORITHM

```
label = layout.name + (" (story)" if layout.is_story else "")
unit = "pixels" if layout.is_pixels else "100000 = full width/height"
notes = "".join(f", also has a {n} layout ({c} zones, not shown)" for n, c in layout.device_layouts)
header = f"{label} {layout.size}{notes}, zones id kind name x,y w×h ({unit}):"
per zone: shown = f'"{name}"' if kind in (title, text) and name; "(dashboard name)" for a title without text; else name
line = "  " * depth + " ".join(part for part in (id, kind, shown, f"{x},{y}", f"{w}×{h}", "hidden" if hidden) if part)
```

Overview: `f"{label} {layout.size}, {len(layout.zones)} zones, {sheets} sheets"`, where
`sheets` counts the zones of kind `worksheet`.

## HOW

Pure functions on `DashboardLayout`; no XML access. Steps 4 and 5 call
`_format_zone_block(_read_dashboard(root, db))`.

## DATA

`str`, lines joined with `"\n"`, no trailing newline. A dashboard without zones gives the
header alone.

## TESTS

`tests/test_dashboard_xml.py`, on `DashboardLayout` / `Zone` built in the test:

- the issue's example block, exactly (container, nested title with text, nested worksheet,
  top-level filter)
- title without text → `title (dashboard name)`; text zone without text → no name part
- `hidden` at the end of the line
- `is_pixels` → `(pixels)` in the header
- a Phone layout note in the header
- story: ` (story)` after the name, in the block and in the overview
- overview: `Overview 1200×900, 3 zones, 1 sheets` counts only `worksheet` zones

Slow or integration tests: none.
