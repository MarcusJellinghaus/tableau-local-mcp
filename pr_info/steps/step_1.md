# Step 1: shared legend code and placing a legend

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) of issue
#236 with TDD: write the tests first, then the code, then make all checks pass. One commit.

## WHERE

- new `src/tableau_local_mcp/legend_xml.py`
- `.importlinter`: add `legend_xml` to the layer
  `app | state | xml_helpers | value_keys | xml_order | …` (no new layer)
- `src/tableau_local_mcp/tools/encodings.py` (`tableau_set_legend`)
- `src/tableau_local_mcp/tools/dashboard_objects.py` (`tableau_add_dashboard_filter`)
- `src/tableau_local_mcp/dashboard_build.py` (`_NODE_KEYS`, `_build_leaf`)
- `src/tableau_local_mcp/tools/dashboard_tree.py` (`layout_tree` description)
- `tests/tools/test_parameter_control.py`: the refusal test (around line 118) matches the old
  message anchored with `\.$`; update it to the new wrong-combination message

## WHAT

`legend_xml.py` (imports only `lxml.etree` and `ToolFailure`):

```python
_LEGEND_TYPES = ("color", "size", "shape")

def _legend_type(value: str) -> str: ...
    # value.lower() if in _LEGEND_TYPES, else
    # ToolFailure(f"Invalid legend type '{value}'. Use: color, size, shape")

def _legend_column(ws: etree._Element, legend_type: str) -> str: ...
    # column of the first .//pane/encodings/<legend_type> that has one, else
    # ToolFailure(f"Worksheet '{name}' has no {legend_type} encoding.")

def _legend_attrs(ws: etree._Element, legend_type: str) -> dict[str, str]: ...
```

`tools/encodings.py`: remove `_LEGEND_TYPES` and `_encoding_column`; `tableau_set_legend` calls
`_legend_type` and `_legend_column` (same messages as today). Its description gets a short
addition: it works on the sheet only, and a dashboard legend comes from
`tableau_add_dashboard_filter` with `legend_type`.

`AddDashboardFilterInput` gets:

```python
legend_type: str | None = Field(default=None, description="Or with worksheet_name: 'color', 'size' or 'shape' legend; in a row give w")
```

Tool description: a quick filter card, a parameter control or a sheet's legend.

`dashboard_build._NODE_KEYS` gets `"color-legend"`, `"size-legend"`, `"shape-legend"`, each
`("worksheet",)`. The `layout_tree` description names them and advises a pixel size in a row
(`'160px'`); the sentence "a text or filter without a size keeps its own height" also names legends.

## HOW

- `tableau_add_dashboard_filter` keeps one `_place_zone` call; only `attrs` and `label` differ.
  The worksheet lookup already in the filter branch is shared by filter and legend.
- `_build_leaf`: one branch for `kind.endswith("-legend")`; a missing or unknown `worksheet` gets
  the existing `_tree_worksheet` error. Update its docstring's `Raises`.

## ALGORITHM

```
legend = _legend_type(p.legend_type) if p.legend_type is not None else None
if p.parameter_name and not (sheet or field or legend): paramctrl attrs as today
elif sheet and not p.parameter_name and (field is None) != (legend is None):
    ws = find worksheet or "Worksheet 'X' not found."
    attrs, label = (_legend_attrs(ws, legend), f"{legend} legend") if legend else (filter attrs, "filter")
else: raise ToolFailure("Give parameter_name alone, or worksheet_name with field_name or with legend_type.")
zone, notes = _place_zone(...)   # unchanged
```

The new message replaces "Give parameter_name alone, or worksheet_name with field_name.";
the match in `tests/tools/test_parameter_control.py` (around line 118) is updated to it.

## DATA

- `_legend_attrs` → `{"name": <sheet>, "type-v2": <type>, "pane-specification-id": "0", "param": <ref>}`
- reply: `Added color legend zone 7 to 'D'.` plus the notes of `_place_zone`

## TESTS

Write first, in new `tests/tools/test_dashboard_legend.py` (through the tools; check the zone's
attributes themselves, since the schema accepts any legend):

- each of color, size, shape at a position: `name`, `type-v2`, `pane-specification-id='0'`, `param`
  equal to the sheet's encoding `column`, default `w=20000`, `h=50000`
- inside a `vert` container (`parent_zone_id`) and on top of the layout
- `legend_type` in upper case is accepted; `'colour'` gives the "Invalid legend type" error
- a sheet without that encoding: "Worksheet 'Sheet 1' has no size encoding."
- refused combinations, one message: `field_name` + `legend_type`; `parameter_name` + `legend_type`;
  `legend_type` without `worksheet_name`
- a sheet coloured by Measure Names gives `param` `[<ds>].[:Measure Names]`
- two panes: the first pane with the encoding counts
- a sheet not on the dashboard is accepted; the same legend twice gives two zones
- layout tree: a `color-legend` node in a column and one with `size: '160px'` in a row; a node
  without `worksheet` is refused; a `size-legend` node naming a sheet without a size encoding gives
  the same "Worksheet 'Sheet 1' has no size encoding." as `tableau_add_dashboard_filter`;
  `tableau_set_legend` still refuses an unknown type and a missing encoding with today's messages

Also:

- `tests/schema_cases/cases_dashboards.py`: case `add_dashboard_filter-legend` (Sheet 1's colour on
  `Dash`, xpath on `type-v2='color'` and `param='[federated.sales].[none:Region:nk]'`) and one
  in a container
- `tests/schema_cases/reply_cases_dashboards.py`: one reply line for a placed legend
- regenerate `tests/description_snapshot.json`, `tests/tool_snapshot.json`
  (`UPDATE_TOOL_SNAPSHOT=1`) and `tests/reply_snapshot.json` (`UPDATE_REPLY_SNAPSHOT=1`), review
  the diffs, rerun without the variables
- before writing the texts, measure the current tool list size with a scratch probe using
  `_tool_list_size` from `tests/test_mcp_client.py`; `test_tool_list_size_budget` must pass without
  raising `TOOL_LIST_LIMIT`. If the new texts can't fit under it, write one line to
  `pr_info/.blocked.txt` and stop.

Slow or integration tests: none.
