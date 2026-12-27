# Step 3 — `_set_child_size` for a new child without a size

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md` with TDD.
> Write the parametrized test of the sizes table first, then the small change in
> `_set_child_size`, then commit once. Don't write new planner logic: `_plan` already gives
> every row.

## WHERE

- `src/tableau_local_mcp/dashboard_sizing.py`
- new test file `tests/test_dashboard_sizing_add.py`

## WHAT

```python
def _set_child_size(
    root: etree._Element,
    db: etree._Element,
    zone: etree._Element,
    share: int | None,
    refuse: bool = True,
) -> list[str]: ...
```

- `share=None`: the zone has no size. Its `Child.size` is `None`, so `_plan` treats it as a
  free child, or as content when it keeps its own height in a column.
- `refuse=False`: `_plan` is called with `exact=False`, so an overflow becomes a note
  (decision 4: a text, title, filter or parameter control without a size is never
  refused).
- The reference-size note (`ref.note`, "Pixels computed for…") is added only when the plan
  fixed at least one child, so pixels were written. An even plan writes none, and neither
  does an uneven plan that only holds content, such as a text without a size in an empty
  column.
- The hidden-zone branch needs `share`. Callers only pass a hidden zone with a share, so
  keep it as it is, behind `share is not None`.

## HOW

Only the `child is zone` line of the spec loop, the `_plan(...)` call and the notes line
change. Update the docstring: `share` None, `refuse`, and when the reference note appears.
`tableau_set_dashboard_layout` keeps calling it with an int, so its behaviour is unchanged.

## ALGORITHM

```
even = container has distribute-evenly or no visible fixed child   # unchanged
for child: size = Size(px of share) if child is zone and share is not None
           else fixed px if not even and child fixed else None
plan = _plan(direction, specs, length, ref.exact and refuse)
write sizes, move boxes, apply fits                                 # unchanged
fixed_any = any(px is not None for px in plan.fixed)                # pixels were written
notes = plan.notes + ([ref.note] if fixed_any else []) + fit note
```

## DATA

Returns the list of reply notes, as today.

## TESTS

`tests/test_dashboard_sizing_add.py` (new). Build a 1200 × 900 fixed dashboard in lxml with
one `vert` or `horz` container, append the new zone (`_add_zone`), then call
`_set_child_size(root, db, new, None)`. Use one parametrized test over the rows of the
issue's "Sizes of a new child" table, and assert `layout-strategy-id`, `is-fixed` and
`fixed-size` of every child:

| Container before | New child | Expected |
|---|---|---|
| even, two charts | blank in a row / blank in a column | stays even (thirds) |
| even, two charts | text in a column | `distribute-evenly` gone, first chart fixed 450, last chart free (decision 15) |
| no sizes, two charts | blank | becomes even |
| no sizes, two charts | text in a column | as decision 15 |
| one child fixed 200, one free chart | blank in a row | new 500, chart free |
| one child fixed 200, one free chart | blank in a column | new 350, chart free |
| one child fixed 200, one free chart | text in a column | new without fixed size, chart free |
| all fixed, 300 px left | blank | new 300 |
| all fixed, full | blank | `ToolFailure` (fixed size) / note (automatic) |
| full column: one child fixed 900, one free chart (fixed-size dashboard) | text in a column | `refuse=True`: `ToolFailure` from `_plan`; `refuse=False`: added, a note, no failure |
| empty | blank | even |
| empty | text in a column | no fixed size, not even |
| even with a title, one chart (column) | blank | new 450 |
| column of only text/filters | blank | fixed at the full height (900) |

Also test:

- On an automatic dashboard (where `ref.note` is not empty):
  - The reference note appears for a plan that fixes a child.
  - It doesn't appear for an even plan.
  - It doesn't appear when a text without a size is added to an empty column: the plan is
    not even but writes no pixels.
- A sibling that was fixed stays fixed.
- A fixed child of an inner container keeps its pixels.

Slow or integration tests: none.
