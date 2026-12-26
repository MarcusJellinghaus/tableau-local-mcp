# Step 3: `tableau_set_dashboard_size` checks fixed and range sizes

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md`: make
> `tableau_set_dashboard_size` check the given fixed width and height and the given range
> bounds with `_check_dashboard_size`. Write the tests in
> `tests/tools/test_dashboard_bounds.py` first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_layout.py`: `tableau_set_dashboard_size`
- `tests/tools/test_dashboard_bounds.py`

## WHAT

No new functions. Uses `_check_dashboard_size(name, value)` from step 1.

## HOW

- Import `_check_dashboard_size` from `dashboard_xml`.
- `fixed` branch, before `_set_fixed_size`: check `width` and `height` when given, under
  the names `width` and `height`. A kept dimension (not given) isn't checked.
- `range` branch, before the existing "min must not exceed max" check: check each given
  bound under its parameter name (`min_width`, `max_width`, `min_height`, `max_height`).
- `automatic` branch: nothing is checked.
- The tool already has `except ValueError`.

## ALGORITHM

```text
fixed:
  for name, value in (("width", params.width), ("height", params.height)):
      if value is not None: _check_dashboard_size(name, value)
range:
  for name, value in (("min_width", params.min_width), ... ("max_height", params.max_height)):
      if value is not None: _check_dashboard_size(name, value)
  then the existing bounds / given / min>max logic, unchanged
```

## DATA

Error reply: `Error: width is -1; it must be 1 to 2147483647.`

## TESTS

`tests/tools/test_dashboard_bounds.py`:

- Fixed `width=-1, height=-2` → error naming `width`; `height=0` → error naming `height`;
  `width=2147483648` → error. The workbook is unchanged after each.
- Range `min_width=-10, max_width=-5` → error naming `min_width`; `max_height=0` → error
  naming `max_height`.
- Limits: fixed `width=1, height=2147483647` and range `min_width=1, max_width=2147483647`
  succeed, with those values written to `<size>`.
- Automatic with `width=-1` succeeds: the ignored value isn't checked.

Slow or integration tests: none.
