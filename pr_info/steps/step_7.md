# Step 7 (B5): `tableau_modify_dashboard_layout`

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 4
(`modify_dashboard_layout`) and this file. Implement step 7 only: tests first, then the
code, then make every check pass. One commit.

`tableau_build_layout_tree` becomes `tableau_modify_dashboard_layout`, its input
`layout_tree` becomes `layout`, and its nodes use the words of `add_dashboard_item`.
68 tools.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_tree.py`: tool name, input, description,
  `_LOST_TITLE` text
- `src/tableau_local_mcp/dashboard_build.py`: node types and keys
- `src/tableau_local_mcp/tools/dashboards.py`: `_create_tree` builds nodes with the new
  words; `create_dashboard`'s own `layout` input keeps its name, the two descriptions
  tell them apart
- Texts naming the old tool or node words (`checks` messages keep their finding), plus
  the chores of the summary

## WHAT

| Node today | Node new |
|---|---|
| `vert`, `horz` | `vertical_container`, `horizontal_container` |
| `color-legend`, `size-legend`, `shape-legend` (`worksheet`) | `legend` with `worksheet_name`, `mark_property` |
| `worksheet` (`name`) | `worksheet` (`worksheet_name`) |
| `parameter` (`name`) | `parameter` (`parameter_name`) |
| `filter` (`worksheet`, `field`) | `filter` (`worksheet_name`, `field_name`) |

`text`, `title`, `blank`, `children`, `size`, `x/y/w/h` stay. `image` and `web` don't exist
here. The rules of #250 (legend/filter card refused when its sheet isn't in the layout,
blanks) stay.

## ALGORITHM

```
_build_zone: map node["type"] through the new names; read the new keys
legend: _legend_type(node["mark_property"]) → _legend_attrs as today
an unknown type → refused: "unknown type '<t>', use: <valid types>"; an unknown key →
  refused with the keys that type takes (no table of old words in the code, decision 2)
a layout that holds no item (e.g. {} or an empty container tree) → refused
```

## DATA

Unchanged reply: confirmation line, zone lines, notes.

## TESTS

- Change every tree in `tests/tools/test_dashboard_tree.py`,
  `test_dashboard_tree_sizes.py`, `test_layout_tree_nodes.py`,
  `test_dashboard_controls_on_board.py`, `test_dashboard_sizing*.py` and the schema cases.
- Add: `legend` with `mark_property`; type `vert` refused with the list of valid types;
  key `name` on a `worksheet` node refused with the keys it takes;
  `{}` refused; `create_dashboard` vertical/horizontal unchanged in result.
- Slow/integration: `tests/test_mcp_client.py`.
