# Step 10 — `title` node in the layout tree (decisions 7, 8)

## LLM prompt

> Read `pr_info/steps/summary.md` and decisions 7 and 8 of issue #214, then implement
> `pr_info/steps/step_10.md` with TDD. Write the failing tests first, then the builder and
> tool changes, then commit once.

## WHERE

- `src/tableau_local_mcp/dashboard_build.py`
- `src/tableau_local_mcp/tools/dashboard_tree.py`
- `src/tableau_local_mcp/tools/dashboards.py`: the `_build_layout(..., allow_title=True)` call
- new test file `tests/tools/test_layout_tree_nodes.py`
- `tests/tool_snapshot.json`, `docs/architecture/architecture.md` (`dashboard_build.py`
  entry)

## WHAT

- `_NODE_KEYS` gets `"title": ()`. `_NODE_TYPES` then lists it in the "Unknown node type"
  message.
- `_TITLE`, its comment, `_Context.allow_title` and the `allow_title` parameter of
  `_build_layout` go. `_build_zone` checks only `kind in _NODE_KEYS`. `_build_leaf` keeps
  its title branch, comparing with `"title"`.
- Update the `_build_layout` docstring: a title node adds the dashboard title's zone, which
  shows the stored title, else the dashboard's name, and keeps its own height in a column.
- The title node writes no `<layout-options><title>`.
- `tableau_build_layout_tree`:
  - `had_title = _has_title_zone(dash)` before the old zones are removed.
  - After the build, count `type-v2='title'` zones in the new zones. More than one:
    `ToolFailure("A layout tree takes at most one title node.")`.
  - `had_title` and no title now: add the warning
    `The old layout had a title; the new one has none, so the title isn't shown. Add a
    {'type': 'title'} node to show it.`
- The `layout_tree` field description adds `'title'` to the node types. Keep it short.

## HOW

`tableau_create_dashboard` already passes title nodes through `_create_tree`; it just drops
`allow_title=True`.

## ALGORITHM

```
had_title = _has_title_zone(dash)
remove old zones; built = _build_layout(root, dash, tree, zones)
if count(title zones in zones) > 1: raise ToolFailure(...)
notes = built.notes + fit note + edge notes + (warning if had_title and not _has_title_zone(dash))
```

## DATA

The zone is `<zone type-v2='title' …/>`, sized as other text-like children (34 px measured
for #177).

## TESTS

`tests/tools/test_layout_tree_nodes.py` (new):

- Decision 7:
  - A `title` node in a column gives one title zone where it was placed, with no
    `is-fixed`, and the stored title is unchanged.
  - Without a stored title, no `<layout-options><title>` is written.
  - Two title nodes are refused and the cached workbook is unchanged.
  - A title node with an extra key is refused (`_check_keys`).
- Decision 8:
  - Rebuilding a dashboard that had a title zone with a tree without one gives the
    warning.
  - With a title node, there is no warning.
  - A dashboard without a title zone gives no warning.
- `tests/tools/test_dashboard_title.py` keeps passing. Its `layout_tree` case still expects
  `NOTE` after the rebuild without a title.
- Schema and checker clean.

Regenerate the tool snapshot and review the diff. If the rebuild reply of a snapshotted
case changes, regenerate the reply snapshot too.

Integration: `tests/test_mcp_client.py` (tool list size). If it fails, follow the tool-list
rule in `summary.md` (section "Tool list") before writing one line to
`pr_info/.blocked.txt` and stopping.
