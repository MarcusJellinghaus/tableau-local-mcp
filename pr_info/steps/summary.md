# Summary: place a sheet's colour, size or shape legend on a dashboard (#236)

## Goal

A dashboard can show the colour, size or shape legend of a chosen sheet, placed freely, inside a
container, or in a layout tree. Legends are cleaned up when the sheet's encoding goes or changes.
Removing a field that a legend shows names the legend, and `tableau_check_workbook` checks the
legend's field.

The zone Tableau reads (#241, checks 3 to 6):

```xml
<zone name="<sheet>" type-v2="color" pane-specification-id="0" param="<reference>" id="…" x="…" y="…" w="…" h="…"/>
```

`type-v2` is `color`, `size` or `shape`. `param` is exactly the `column` of the sheet's first
pane encoding of that type, for example `[ds].[none:Region:nk]`, or `[ds].[:Measure Names]`.

## Architectural / design changes

- **New core module `legend_xml.py`** (about 40 lines, imports only `lxml` and `ToolFailure`),
  put into the existing lowest-but-one layer of `.importlinter` (beside `xml_helpers`). No new
  layer. It holds what three callers share:
  - `_LEGEND_TYPES = ("color", "size", "shape")`, moved from `tools/encodings.py`
  - `_legend_type(value)`: the type in lower case, else the "Invalid legend type" error
  - `_legend_column(ws, legend_type)`: the first pane's reference, else
    "Worksheet 'X' has no color encoding."; replaces `_encoding_column` of `tools/encodings.py`
  - `_legend_attrs(ws, legend_type)`: the zone attributes above
- **Placing:** `tableau_add_dashboard_filter` gets one optional input `legend_type` (with
  `worksheet_name`). It reuses `_place_zone`, so position, container and default size
  (20,000 x 50,000) come unchanged. No new tool. The layout tree (`dashboard_build.py`) gets three
  node types `color-legend`, `size-legend`, `shape-legend`, each with the key `worksheet`. These
  kinds are already in `dashboard_sizing._TEXT_LIKE`, so in a column a legend keeps its own height.
- **Clean-up stays in the tool module** `tools/encodings.py` (`_drop_legends`): a tool module may
  import both `dashboard_xml` (`_remove_board_zones`, `_board_zones_note`) and `worksheet_xml`
  (`_find_worksheet_window`, `_find_cards`, `_remove_cards`), so no shared module is needed. One rule
  for both encoding tools: an old reference loses its legends (dashboard zones of the sheet,
  stories and device layouts included, and the card in the sheet's window) when no pane of the
  sheet has it on that encoding any more. Color, size and shape only.
- **Field uses:** `field_reading._ZONES` names the three legend zones (`color legend`,
  `size legend`, `shape legend`), so the scan no longer reports them as `other: zone`.
  `field_removal._CHANGEABLE` takes them for kind `dashboard`, and the refusal adds one sentence
  when a legend is among the uses. `field_uses.py` (591 lines) is not touched.
- **Checker:** `checks/structure.zone_findings` checks the `param` of legend zones as it does for
  filter cards and parameter controls.

## Files

Created:

- `src/tableau_local_mcp/legend_xml.py`
- `tests/tools/test_dashboard_legend.py` (placing, step 1)
- `tests/tools/test_encoding_legends.py` (clean-up, step 2)
- `tests/checks/test_check_legends.py` (step 3)

Modified:

- `.importlinter` — `legend_xml` in an existing layer
- `src/tableau_local_mcp/tools/encodings.py` — use `legend_xml`; `tableau_set_legend` description;
  `_drop_legends` in `tableau_add_encoding` and `tableau_remove_encoding`
- `src/tableau_local_mcp/tools/dashboard_objects.py` — `legend_type` on `tableau_add_dashboard_filter`
- `src/tableau_local_mcp/dashboard_build.py` — three legend node types
- `src/tableau_local_mcp/tools/dashboard_tree.py` — `layout_tree` description
- `src/tableau_local_mcp/field_reading.py` — `_ZONES`
- `src/tableau_local_mcp/field_removal.py` — `_CHANGEABLE`, legend sentence in `_refusal`
- `src/tableau_local_mcp/checks/structure.py` — legend zones in `zone_findings`
- `tests/tools/test_dashboard_own_height.py` — legends get a real encoding and `param`
- `tests/test_field_removal_refusal.py` — legend refusal
- `tests/tools/test_parameter_control.py` — new wrong-combination message
- `tests/llm_test_setups.py` — `DASH-13` setup
- `tests/schema_cases/cases_dashboards.py`, `tests/schema_cases/cases_marks.py`,
  `tests/schema_cases/reply_cases_dashboards.py`, `tests/schema_cases/reply_cases_marks.py`
- `tests/description_snapshot.json`, `tests/tool_snapshot.json`, `tests/reply_snapshot.json`
- `README.md`, `docs/architecture/architecture.md`, `tests/LLM_TEST_PLAN.md`

## Steps

1. Shared legend code and placing a legend (add tool, layout tree, `tableau_set_legend` text).
2. Legend clean-up in `tableau_add_encoding` and `tableau_remove_encoding`.
3. Removing a field a legend shows, and the checker's legend field check.
4. Docs: README, architecture, LLM test plan.

## Texts

All tool texts share `TOOL_LIST_LIMIT = 88_000` (`tests/test_mcp_client.py`); about 85,570 are
used. The new texts total about 325 characters. Keep them short, don't raise the limit.

Fixed wordings:

- wrong combination: `Give parameter_name alone, or worksheet_name with field_name or with legend_type.`
- add reply: `Added color legend zone 7 to 'D'.`
- clean-up note: `Also removed: legend from dashboard 'D'.` (`_also` + `_board_zones_note(labels, "legend")`)
- refusal sentence: `Remove a legend with tableau_modify_dashboard and remove_zone_id.`
