# Step 9 — `parameter` node in the layout tree (decision 11)

## LLM prompt

> Read `pr_info/steps/summary.md` (section "Parameter control zone") and decision 11 of
> issue #214, then implement `pr_info/steps/step_9.md` with TDD. Write the failing tests
> first, then the builder branch, then commit once.

## WHERE

- `src/tableau_local_mcp/dashboard_build.py`
- `src/tableau_local_mcp/tools/dashboard_tree.py`: the `layout_tree` description only
- `tests/tools/test_layout_tree_nodes.py` (from step 8)
- `tests/schema_cases/cases_dashboards.py`, `tests/tool_snapshot.json`,
  `docs/architecture/architecture.md` (`dashboard_build.py` entry: the node kinds)

## WHAT

- `_NODE_KEYS` gets `"parameter": ("name",)`.
- `_build_leaf` gets a branch:

```python
if kind == "parameter":
    name = node.get("name")
    if not isinstance(name, str) or not name:
        raise ToolFailure("A parameter node needs 'name'.")
    _, col = _parameter_column(root, name)
    return _add_zone(parent, zones, *box,
                     {"type-v2": "paramctrl", "param": f"[Parameters].{col.get('name')}"})
```

- Import `_parameter_column` from `tableau_local_mcp.xml_helpers`. This is a lower layer, so
  no `.importlinter` change is needed.
- The description of `layout_tree` adds `'parameter' ('name')`.

## HOW

The planner sees the node type `parameter`, which is in `_TEXT_LIKE` (step 2): in a column
without a size it keeps its own height. In a row it takes a share. Update the `_build_leaf`
docstring (`Raises`).

## ALGORITHM

See WHAT. Nothing else changes.

## DATA

The same zone form as step 7.

## TESTS

`tests/tools/test_layout_tree_nodes.py`:

- A `parameter` node by caption writes the `paramctrl` zone with the exact attributes: no
  `name`, no children.
- In a column next to a chart it has no `is-fixed`, and the chart fills the rest with its
  fit.
- The same parameter twice gives two zones.
- Refused: a missing or non-string `name`, an unknown parameter (the message lists the
  available ones), and a workbook without parameters. The cached workbook is unchanged.
- Schema and checker clean.

Add schema case `build_layout_tree-parameter` with an xpath on the `paramctrl` zone.
Regenerate the tool snapshot (and the reply snapshot if a case is added there) and review the
diffs.

Integration: `tests/test_mcp_client.py` (tool list size). If it fails and shortening this
step's texts can't bring it under `TOOL_LIST_LIMIT`, write one line to
`pr_info/.blocked.txt` and stop.
