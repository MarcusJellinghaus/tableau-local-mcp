# Step 3: Building — no inner container around neighbouring unsized items beside a column's content

## WHERE

- `src/tableau_local_mcp/dashboard_sizing.py`: `_free_runs`
- `src/tableau_local_mcp/dashboard_build.py`: module docstring only
- `tests/test_dashboard_sizing_blank.py`

## WHAT

```python
def _free_runs(direction: str, children: list[Child]) -> list[range]  # signature unchanged
```

Docstring of `_free_runs`: also none in a column with content and no free child
holding a sheet, where unsized children keep their own height or fill the rest.

## HOW

`dashboard_build._build_children` already calls `_free_runs` before `_plan`; with no
runs, `_plan` (step 2) sizes the neighbours one by one, as the add tools do.

## ALGORITHM

After the existing early return in `_free_runs`:

```
if any(_is_content(direction, c) for c in visible) and not any(
    c.has_sheet and _is_free_child(direction, c) for c in visible
):
    return []
```

`dashboard_build.py` module docstring: "Adjacent free children go into an inner even
container of the same direction, except in a column beside a text, filter or legend
without a free sheet."

## DATA

`[legend, blank, blank]` in a column → `[]` (today `[range(1, 3)]`).

## TESTS

Write first, in `tests/test_dashboard_sizing_blank.py`:

1. `_free_runs("vert", [legend, blank, blank]) == []` and
   `_free_runs("vert", [legend, blank, Child("vert", None, False)]) == []`;
   unchanged: `_free_runs("vert", [legend, chart, chart]) == [range(1, 3)]`.
2. Layout tree with two neighbouring blanks: `{"type": "vert", "children":
   [worksheet 'Sheet 1' '300px', color-legend 'Sheet 1', blank, blank]}` → no inner
   `layout-flow` zone is added (the root's children are the four zones), the first
   blank has `is-fixed='true'`, the second and the legend have no `is-fixed`, and the
   reply has no "shared evenly" note.

Slow or integration tests: none.

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_3.md`. Implement step 3
> only, test first: add the tests to `tests/test_dashboard_sizing_blank.py`, see them
> fail, then add the early return to `_free_runs` in
> `src/tableau_local_mcp/dashboard_sizing.py` and update the module docstring of
> `src/tableau_local_mcp/dashboard_build.py`. Run the project's checks and the full
> test suite, then commit once.
