# Step 5: `tableau_build_layout_tree` writes sizes Tableau respects

## LLM prompt

Read `pr_info/steps/summary.md` and issue #177 ("API of `tableau_build_layout_tree`",
"Decisions" 1–5 and 11, "Constraints", "Measured in Tableau"), then implement this step
(`pr_info/steps/step_5.md`) only. Write the tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/dashboard_build.py`: sizes in the builder
- `src/tableau_local_mcp/tools/dashboard_tree.py`: field description, docstring, fits and notes
- `README.md`: the layout tree example and the `size` rule
- New: `tests/tools/test_dashboard_tree_sizes.py`
- Changed: `tests/tools/test_dashboard_tree.py` (`test_given_position_wins`,
  `test_zone_value_out_of_range_is_an_error`, `test_non_numeric_zone_value_is_an_error`,
  `test_digit_string_zone_value_is_accepted`, `test_zone_over_the_edge_is_noted`,
  `test_unknown_node_key_is_an_error`), `tests/tools/test_dashboard_zones.py`
  (`test_build_layout_tree_reply_lists_the_new_zones`), `tests/tools/test_dashboard_bounds.py`
  and any other test passing `x/y/w/h` on a child of a layout tree
- Snapshots: `tests/reply_snapshot.json`, `tests/tool_snapshot.json`; `TOOL_LIST_LIMIT` in
  `tests/test_mcp_client.py` only if the new description passes it

## WHAT

```python
@dataclass
class Built:
    notes: list[str]
    fits: dict[str, set[str]]    # sheet -> {"width"} / {"height"} / both

@dataclass(frozen=True)
class _Inner:                    # an inner even container the builder adds
    direction: str
    children: list[Any]

def _build_layout(root, db, node, parent, *, allow_title: bool = False) -> Built
def _node_child(node: Any, direction: str, path: str) -> Child    # Size, kind, has_sheet
```

`_build_zone` gets the pixel lengths of its box (`length: tuple[float, float]`), a `Built` to
fill, the `RefSize` and `is_root`.

## HOW

- Validation (before anything is written, as today):
  - the root takes `x/y/w/h` as today; `size` on the root →
    `"layout_tree.size: size is only for children of a container."`
  - a child with `x/y/w/h` → `"{path}.{key}: x/y/w/h are only for the root; give a child
    'size', such as '200px' or '20%'."`
  - `size` parsed with `_parse_size`
- Root pixel lengths: `RefSize` of the dashboard's `<size>` × root share / 100000.
- `_Inner` nodes become `layout-flow` zones of the same direction; the reply names them:
  `"Zone 7 holds zones 8–9 side by side, shared evenly."` (one sentence per inner zone).
- Text or filter without a size in a row and a blank without a size are free children
  (decision 11).
- Sizing attributes are written after all children of a container exist.
- Tool: after building, `_apply_fits(root, name, built.fits)`; reply notes = `built.notes`,
  the `RefSize.note` once when a pixel value was computed on a non-fixed dashboard, the fit note
  and the edge notes.
- Field description (draft from the issue): "Children of a container share it evenly. To change
  that, give a child a 'size': '200px' keeps it fixed, '20%' is converted to pixels. Children
  without a size take the rest." Also: x/y/w/h only on the root; a row of filters between a
  headline and charts should get a `size`.

## ALGORITHM (container node in `_build_zone`)

```
kids = node["children"]; specs = [_node_child(k, direction, path) for k in kids]
for run in reversed(_free_runs(direction, specs)): kids[run] = [_Inner(direction, kids[run])]; specs likewise
plan = _plan(direction, specs, length[along], ref.exact)          # may raise on a fixed dashboard
boxes = _child_boxes(box, direction, plan.extents, length[along])
along[i] = plan.extents[i] + _CONTENT_PX * (number of content children) if i == plan.kept_free
           else plan.fixed[i] if plan.fixed[i] is not None   # its computed pixels, not the
                                                             # normalised extent (decision 2)
           else plan.extents[i]     # the kept child's full length: content counts as 0 (decision 2)
build each kid in its box with lengths (along[i] along, length[other] across)
# plan.extents (with _CONTENT_PX taken off, possibly normalised) only feed _child_boxes,
# i.e. the w/h shares
_write_sizes(zone, plan, kid zones); if plan.fit: built.fits[s] |= {dim} for s in _sheets_in(kept zone)
built.notes += plan.notes
```

## DATA

`Built` as above. Reply: confirmation line, zone block (with `even` / `fixed`), notes line.

## TESTS

`tests/tools/test_dashboard_tree_sizes.py` (attributes in the file, schema-valid, checker clean):

- two charts in `horz` and in `vert`: `distribute-evenly`, no `is-fixed`, shares 50000/50000
- three equal children; nested even containers
- `[filter '200px', chart]` in `horz`: `fixed-size='200'`, chart free, chart gets `fit-width`
- `'20%'` → pixels and the note; `[chart 60%, chart 40%]` → 60% free
- headline + chart in `vert`: headline without size attributes, chart `fit-height`
- headline + two charts: inner even `vert`, reply names it, both charts `fit-height`
- `[filter '200px', chart, chart]` in `horz` on 1200: inner even `horz` holds the two charts
  (`distribute-evenly`, reply names it), filter `fixed-size='200'`, both charts `fit-width`
- headline + `vert[chart '50%', chart]` on a fixed 1200×900 dashboard: the `50%` chart gets
  `fixed-size='450'` (the headline counts as 0, not `_CONTENT_PX`)
- headline + `vert '450px'[chart '50%', chart]` + `'450px'` on a fixed 900px dashboard: the
  `50%` chart gets `fixed-size='225'` (built against the fixed 450 px, not the normalised extent)
- `[chart, filter '200px', text]` in `horz`: text fixed, chart free
- `[chart '900px', vert of filters]`: all fixed, note
- 800px + 600px + chart: refused on a fixed dashboard, noted on an automatic one
- automatic and range dashboards: reference size and its note
- a sheet placed twice in a row and a column → `entire-view`; an existing `fit-width` that lacks
  height → `entire-view`
- refusals: plain number, `size` on the root, `x` on a child
- an unmodified 18.1 copy of the sample (`SAMPLE` copied without `_edit`): build, schema and
  checker clean

Slow or integration tests: `tests/schema_cases/` (schema and reply snapshot cases of
`tableau_build_layout_tree`).
