# Step 1: Move the box arithmetic into `dashboard_boxes.py`

Pure refactor, no behaviour change. It makes room in `dashboard_sizing.py`
(581 of 600 lines) for the rule of the later steps.

## WHERE

- new `src/tableau_local_mcp/dashboard_boxes.py`
- `src/tableau_local_mcp/dashboard_sizing.py` (symbols leave)
- `src/tableau_local_mcp/dashboard_build.py` (imports `_child_boxes` from the new module)
- `tests/test_dashboard_sizing.py` (`_child_boxes`), `tests/test_dashboard_sizing_xml.py` (`_move_zone`)
- new `tests/test_dashboard_boxes.py` (the moved symbols' tests)
- `.importlinter`
- `docs/architecture/architecture.md`

## WHAT

Move unchanged, with their docstrings:

```python
def _child_boxes(box: tuple[int, int, int, int], direction: str,
                 extents: list[float], length: float) -> list[tuple[int, int, int, int]]
def _digits(zone: etree._Element) -> tuple[int, int, int, int] | None
def _scale(value: int, old_start: int, old_len: int, start: int, length: int) -> int
def _move_zone(zone: etree._Element, box: tuple[int, int, int, int]) -> None
```

Module docstring: the `x/y/w/h` shares of zones, as Tableau stores them (shares of
the whole dashboard, also in nested containers), and moving a zone with its
descendants.

## HOW

- Use the refactoring tool `move_symbol` (source `dashboard_sizing.py`, the four
  names, destination `dashboard_boxes.py`); it updates imports project-wide. Check
  that `import math` went along and is gone from `dashboard_sizing.py` when unused.
- `dashboard_sizing.py` imports `_child_boxes`, `_digits`, `_move_zone` from
  `tableau_local_mcp.dashboard_boxes`.
- `.importlinter`: add `dashboard_boxes` to the layer
  `app | state | xml_helpers | ... | dashboard_fits | dashboard_reference`
  (it imports nothing from the project; `dashboard_sizing` and `dashboard_build`,
  higher up, import it).
- `architecture.md`: a bullet for `dashboard_boxes.py` next to `dashboard_reference.py`;
  remove `_child_boxes` and `_move_zone` from the `dashboard_sizing.py` bullet; in the
  import arrows add `dashboard_boxes` to `dashboard_sizing →` and `dashboard_build →`.

## ALGORITHM

None (move only).

## DATA

Unchanged.

## TESTS

- No new tests. Move the tests of the moved symbols, unchanged, to a new
  `tests/test_dashboard_boxes.py` (tests mirror source):
  - the `# --- _child_boxes ---` section of `tests/test_dashboard_sizing.py`;
  - the `_move_zone` tests of `tests/test_dashboard_sizing_xml.py`
    (`test_move_zone_scales_nested_zones_with_their_container`).
- The `_plan` + `_child_boxes` combination test stays in
  `tests/test_dashboard_sizing.py`; only its import changes.
- Check the test count is unchanged after the move.
- Slow or integration tests: none.

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_1.md`. Implement step 1
> only: move `_child_boxes`, `_digits`, `_scale` and `_move_zone` unchanged from
> `src/tableau_local_mcp/dashboard_sizing.py` into a new module
> `src/tableau_local_mcp/dashboard_boxes.py` with the `move_symbol` tool, give the
> module a layer in `.importlinter`, move the `_child_boxes` and `_move_zone` tests
> to a new `tests/test_dashboard_boxes.py` and update
> `docs/architecture/architecture.md`.
> No behaviour change. Run the project's checks and the full test suite, then
> commit once.
