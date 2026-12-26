# Step 6: `tableau_build_layout_tree` checks given and computed values

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_6.md`: give
> `_build_zone` the node's path, check every node's given and computed `x`, `y`, `w`, `h`
> with `_check_zone`, and add the edge notes to the reply. Write the tests in
> `tests/tools/test_dashboard_tree.py` first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_tree.py`: `_build_zone`,
  `tableau_build_layout_tree`
- `tests/tools/test_dashboard_tree.py`

## WHAT

```python
def _build_zone(
    node: Any,
    parent: etree._Element,
    zones: etree._Element,
    root: etree._Element,
    dashboard_name: str,
    box: tuple[int, int, int, int],
    path: str,
) -> None:
```

`path` is `"layout_tree"` for the root and `f"{path}.children[{i}]"` for the i-th child.

## HOW

- Import `_check_zone` and `_edge_notes` from `dashboard_xml`.
- `tableau_build_layout_tree` calls `_build_zone(..., _ROOT_BOX, "layout_tree")` and, after
  the build, `notes = _edge_notes(zones.iter("zone"))`. The reply inserts `{notes}` before
  its `**Important:**` line. The tool already has `except ValueError`.
- Children are built with `f"{path}.children[{i}]"`.

## ALGORITHM

```text
given = {k: int(node[k]) for k in "xywh" if k in node}
x, y, w, h = (given.get(k, d) for k, d in zip("xywh", box, strict=True))
_check_zone(*(given.get(k) for k in "xywh"), prefix=f"{path}.")
_check_zone(*(None if k in given else v for k, v in zip("xywh", (x, y, w, h), strict=True)),
            prefix=f"{path}: computed ")
... build the zone and children as today ...
```

The check runs after `int()`, so `0.9` is refused as `0`. Write the two calls with explicit
arguments if mypy refuses the starred generators.

## DATA

- Given value: `Error: layout_tree.w is -7; it must be 1 to 100000.`
- Computed value: `Error: layout_tree.children[1]: computed h is 0; it must be 1 to 100000.`

## TESTS

`tests/tools/test_dashboard_tree.py` (stays far below the size limit):

- Root `x=-5, w=-7` → error `layout_tree.x is -5; ...`. Child with `h=300000` →
  `layout_tree.children[0].h is 300000; ...`. Child with `w=0.9` → `... w is 0; ...`.
- Computed value: a `vert` root with `h=3` and four blank children → child height 0 →
  `layout_tree.children[0]: computed h is 0; it must be 1 to 100000.`
- Computed position: a `horz` root at `x=90000, w=100000` with two children → the second
  child's computed `x` is 140000 → error naming `layout_tree.children[1]: computed x`.
- The workbook is unchanged after each error (compare `etree.tostring` before and after, as
  `test_invalid_node_is_an_error` does).
- Limits: root `x=0, y=0, w=1, h=1` with no children succeeds; root `x=100000, y=100000,
  w=100000, h=100000` with no children succeeds.
- Edge note: a `blank` child with `x=50000` in a root that keeps the default `w` →
  the reply contains `right edge`; with `y=50000` → `bottom edge`.
- The existing tests still pass unchanged.

Slow or integration tests: none.
