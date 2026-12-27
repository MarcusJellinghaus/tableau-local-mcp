# Step 4: move the layout-tree builder to the core module `dashboard_build.py`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`) only.
A pure move: no behaviour, reply or test expectation changes. One commit.

## WHERE

- New: `src/tableau_local_mcp/dashboard_build.py`
- `src/tableau_local_mcp/tools/dashboard_tree.py`: keeps the input model and the tool only
- `.importlinter`: layer line `field_reading` becomes `field_reading | dashboard_build`
- `docs/architecture/architecture.md`: bullet for `dashboard_build.py`; import rule
  `dashboard_build` → `dashboard_xml`, `dashboard_sizing`, `xml_order`
- Tests importing moved names: `tests/tools/test_dashboard_tree.py`,
  `tests/tools/test_dashboard_bounds.py` (import from `tableau_local_mcp.dashboard_build`)

## WHAT

Moved unchanged: `_NODE_KEYS`, `_NODE_TYPES`, `_ROOT_BOX`, `_tree_worksheet`, `_zone_value`,
`_build_zone`. New entry point used by the tool:

```python
def _build_layout(root: etree._Element, db: etree._Element, node: Any,
                  parent: etree._Element) -> None
```

## HOW

- `_build_layout` calls `_build_zone(node, parent, _dashboard_zones(db), root, db name,
  _ROOT_BOX, "layout_tree")`.
- The tool removes the old `<zones>`, creates new ones and calls `_build_layout`; the rest of
  the tool (hidden titles, edge notes, zone block, reply) stays.
- Check before moving: if `dashboard_build` can't sit in the `field_reading` layer without an
  import-linter error, write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

None (move only).

## DATA

Unchanged.

## TESTS

- Only import paths change in `tests/tools/test_dashboard_tree.py` and
  `tests/tools/test_dashboard_bounds.py`; all tests pass as before, reply snapshot unchanged.

Slow or integration tests: none.
