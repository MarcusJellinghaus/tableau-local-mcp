# Step 9 — Parameter control in `tableau_add_dashboard_filter` (decisions 9, 10, 12)

## LLM prompt

> Read `pr_info/steps/summary.md` (section "Parameter control zone") and decisions 9, 10
> and 12 of issue #214. Then implement `pr_info/steps/step_9.md` with TDD. Write the failing
> tests first, then the new input, then commit once.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_objects.py` (moved there in step 4):
  `AddDashboardFilterInput`, `tableau_add_dashboard_filter`
- new test file `tests/tools/test_parameter_control.py`
- `tests/schema_cases/cases_dashboards.py`, `tests/schema_cases/reply_cases_dashboards.py`,
  `tests/reply_snapshot.json`, `tests/tool_snapshot.json`

600-line rule (as in steps 6 and 7): this step makes no move. If a source file it changes
would pass 600 lines, write one line to `pr_info/.blocked.txt` naming the file and stop, so
the split is made as its own pure-move commit before the logic change.

## WHAT

```python
worksheet_name: str | None = Field(default=None, description="Worksheet that contains the filter")
field_name: str | None = Field(default=None, description="…as today…")
parameter_name: str | None = Field(
    default=None, description="Or: a parameter whose control to show, alone"
)
```

Keep the texts short (tool-list budget). The tool's description names the parameter control
in a few words.

## HOW

- `_parameter_column` from `xml_helpers` (step 1) finds the parameter by caption or internal
  name and refuses an unknown one.
- The zone goes through `_place_zone` (steps 6 and 8), so `parent_zone_id` and the "on top"
  note work for controls too. In a column, a control without a size keeps its own height
  (`parameter` is in `_TEXT_LIKE`, step 2).
- Nothing stops the same control from being placed twice (decision 12).
- Update the docstring (`Returns`/`Raises`).

## ALGORITHM

```
form_param = parameter_name is not None
form_filter = worksheet_name is not None and field_name is not None
if form_param == (worksheet_name is not None or field_name is not None) or not (form_param or form_filter):
    raise ToolFailure("Give parameter_name alone, or worksheet_name with field_name.")
if form_param: _, col = _parameter_column(root, parameter_name)
    attrs = {"type-v2": "paramctrl", "param": f"[Parameters].{col.get('name')}"}; label = "parameter control"
else: attrs as today (name, type-v2 filter, param from _quick_filter_param); label = "filter"
zone, notes = _place_zone(...); reply f"Added {label} zone {id} to '{db}'."
```

## DATA

Zone: `<zone h=… id=… param='[Parameters].[Parameter 1]' type-v2='paramctrl' w=… x=… y=… />`.
It has no `name` and no children. Reply: `Added parameter control zone 6 to 'Dash'. …notes`.

## TESTS

`tests/tools/test_parameter_control.py` (new):

- Decision 10: `parameter_name` alone writes the zone above. Assert the attributes exactly:
  no `name`, no children, `param` with the internal name, found by caption.
- Decision 10: refused for `parameter_name` with `worksheet_name` or `field_name`, for
  `worksheet_name` without `field_name`, for nothing given, and for an unknown parameter.
  The cached workbook is unchanged each time.
- Decision 12: the same control added twice gives two zones.
- With `parent_zone_id` in a column, the control keeps its own height (no `is-fixed`) and
  the chart fills the rest.
- Schema and checker clean (`_clean` pattern from `test_dashboard_container_sizes.py`). If
  the checker reports a finding for the minimal `paramctrl` zone, write one line to
  `pr_info/.blocked.txt` and stop.

Schema and reply cases:

- Add schema case `add_dashboard_filter-parameter` (Threshold of `BASE_TWB`) with an xpath
  on `zone[@type-v2='paramctrl'][@param='[Parameters].[Parameter 1]'][not(@name)]`.
- Add a reply case.
- Regenerate the reply and tool snapshots and review the diffs.

Integration: `tests/test_mcp_client.py` (tool list size). If it fails, follow the tool-list
rule in `summary.md` (section "Tool list") before writing one line to
`pr_info/.blocked.txt` and stopping.
