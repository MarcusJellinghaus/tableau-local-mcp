# Step 1: range helpers, used by the object, filter and container tools

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md`: add
> `_check_dashboard_size`, `_check_zone` and `_edge_notes` to `dashboard_xml.py` and use the
> zone check and the edge note in `tableau_add_dashboard_object`,
> `tableau_add_dashboard_filter` and `tableau_add_dashboard_container`. Write the tests in
> `tests/tools/test_dashboard_bounds.py` first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`: new helpers, after `_add_zone`
- `src/tableau_local_mcp/tools/dashboard_layout.py`: the three zone tools
- `docs/architecture/architecture.md`: the `dashboard_xml.py` line becomes "dashboard
  lookups and zone, size, title and filter helpers, and the range checks for sizes and zones"
- `tests/tools/test_dashboard_bounds.py`: new

## WHAT

```python
_ZONE_MAX = 100_000
_DASHBOARD_SIZE_MAX = 2_147_483_647


def _check_dashboard_size(name: str, value: int) -> int:
    """Raises ValueError: "<name> is <value>; it must be 1 to 2147483647." Returns value."""


def _check_zone(
    x: int | None, y: int | None, w: int | None, h: int | None, prefix: str = ""
) -> None:
    """Raises ValueError for the first value outside its range; None values are skipped."""


def _edge_notes(zones: Iterable[etree._Element]) -> str:
    """Return one line per zone whose x + w or y + h is above 100000, plus "\n\n"; or ""."""
```

`_check_dashboard_size` gets its first caller in step 3; it is added here so all range
checks land together. Its test cases come with step 3.

## HOW

- `dashboard_layout.py` imports `_check_zone` and `_edge_notes` from `dashboard_xml`.
- Each of the three tools calls `_check_zone(params.x, params.y, params.w, params.h)` before
  `_add_zone`, and `notes = _edge_notes([zone])` after it.
- The reply inserts `{notes}` just before its `**Important:**` line.
- `tableau_add_dashboard_container` gets `except ValueError as e: return f"Error: {e}"`
  before its `except Exception`.

## ALGORITHM

```text
_check_zone:
  for letter, value, low in (x, 0), (y, 0), (w, 1), (h, 1):
      if value is not None and not low <= value <= 100000:
          raise ValueError(f"{prefix}{letter} is {value}; it must be {low} to 100000.")
_edge_notes:
  for each zone: read x, y, w, h; skip the zone unless all four are digit strings
  parts = "right edge (x + w = S > 100000)" if x + w > 100000, same for "bottom edge" / y + h
  if parts: line = f"Zone {id} reaches over the " + " and the ".join(parts) + "."
  return "\n".join(lines) + "\n\n" if lines else ""
```

## DATA

- Error reply: `Error: w is 0; it must be 1 to 100000.`
- Note in the reply: `Zone 7 reaches over the right edge (x + w = 150000 > 100000).`

## TESTS

`tests/tools/test_dashboard_bounds.py` (fixtures `dashboard_workbook`, `run_tool` from the
conftest files):

- A helper `_xml(path) -> bytes` returns `etree.tostring` of the cached workbook
  (`state.context.workbooks[_check_path(str(path))]`).
- A table `ZONE_TOOLS` of (tool, model, extra fields, setup): blank object, vertical
  container, and the filter tool with `worksheet_name="Sheet 1"`, `field_name="Region"`.
  The filter setup first adds a categorical filter on Region to Sheet 1 with
  `tableau_add_worksheet_filter`, as `tests/tools/test_dashboard_tree.py` does.
- Parametrized over the tools and over bad values: `x=-1`, `w=0`, `y=100001`, `h=100001`.
  The reply is `Error: <name> is <value>; it must be <low> to 100000.` and `_xml` is
  unchanged.
- At the limits: `x=0, y=0, w=1, h=1` and `x=100000, y=100000, w=100000, h=100000` succeed,
  with the values written to the new zone.
- Edge note: object with `x=50000` (default `w` 100000) → the reply contains
  `reaches over the right edge (x + w = 150000 > 100000)`. Object with `y=95000, h=10000`
  → `bottom edge (y + h = 105000 > 100000)`. Default values → no `reaches over` in the
  reply.

Slow or integration tests: none.
