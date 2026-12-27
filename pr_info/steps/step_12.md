# Step 12 — Removing a parameter removes its controls (decisions 13, 14)

## LLM prompt

> Read `pr_info/steps/summary.md` (sections "Design" and "Deliberate deviations") and
> decisions 13 and 14 of issue #214. Then implement `pr_info/steps/step_12.md` with TDD.
> Change the tests first, then generalise the filter-card helpers, then the remove tool,
> then commit once. Don't change `field_removal.py`.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`: rename and generalise `_remove_filter_zones`
  and `_filter_zones_note`
- `src/tableau_local_mcp/tools/filters_worksheet.py`: the three callers, renamed
- `src/tableau_local_mcp/tools/parameters.py`: `tableau_remove_parameter`
- `tests/tools/test_parameter_remove.py`, plus the tests that import the renamed helpers
  (`find_references`)
- `tests/reply_snapshot.json` if a remove-parameter reply case changes
- `tests/description_snapshot.json`: the new docstring of `tableau_remove_parameter` is its
  tool description
- `docs/architecture/architecture.md`: the `dashboard_xml.py` entry

## WHAT

```python
def _remove_board_zones(
    root: etree._Element, kind: str, column: str, name: str | None = None
) -> tuple[list[str], list[str]]:
    """Remove zones of kind `kind` whose param is `column` (and name `name`, if given)."""

def _board_zones_note(labels: list[str], noun: str) -> str:
    """'<noun>(s) from dashboard 'A', story 'B''; '' without labels."""
```

- Use `mcp__mcp-tools-py__rename_symbol` for the renames, then add the parameters.
- The filter callers pass `"filter"`, `column`, `name=ws_name` and `"filter card"`. Their
  behaviour and replies stay the same.

`tableau_remove_parameter`:

```python
params_ds, col = _parameter_column(root, params.param_name)
column = f"[Parameters].{col.get('name', '')}"
labels, repairs = _remove_board_zones(root, "parameter", column)
note = _remove_unused(root, params_ds, col)       # refuses on any other use (decision 14)
_store_workbook(...)
return _reply(f"Removed parameter '{caption}'.",
              _also("removed", [_board_zones_note(labels, "parameter control")]),
              note, *repairs)
```

## HOW

- `_remove_board_zones` searches every dashboard and story: own zones, device layouts and
  nested containers, as `_remove_filter_zones` does today. It matches by `_zone_kind` and
  `param`, never by the text of a place.
- The controls are gone from the working copy before `_remove_unused` runs, so the check
  can't see or name them. A refusal raises before `_store_workbook`, and the working copy
  from `_parse_workbook_for_edit` is thrown away, so nothing changes (decision 14).
- Update the docstring of `tableau_remove_parameter`: its controls on dashboards, device
  layouts and stories go with it, and any other use still refuses.

## ALGORITHM

```
for zone in root.iter("zone"):
    skip unless _zone_kind(zone) == kind and zone.get("param") == column and (name is None or zone.get("name") == name)
    board = nearest <dashboard> ancestor; label "story '<n>'" or "dashboard '<n>'"
    collect zone
return labels, _remove_zones(collected)
```

## DATA

Reply example: `Removed parameter 'Threshold'. Also removed: parameter control from dashboard
'Dash'.` (the exact form follows `_also`).

## TESTS

`tests/tools/test_parameter_remove.py`:

- Replace `test_parameter_control_in_the_phone_layout_is_refused` with
  `test_parameter_control_goes_with_the_parameter`:
  - The control in the phone layout, on the dashboard itself and in a story all go.
  - The reply names dashboard 'Dash' (and the story).
  - No `paramctrl` zone for `[Parameters].[Parameter 1]` is left.
  - Schema clean.
- New `test_parameter_with_a_control_and_a_formula_is_refused`:
  - The refusal names the formula and not the control.
  - The cached workbook is unchanged, the control included.
- A control of another parameter stays.

`tests/test_field_removal_refusal.py` (case `phone-layout-control`) stays unchanged: it
tests `_refuse_if_used`, which is not changed.

Filter-card tests (`tests/tools/test_filter_zones.py` and the others using the old names)
keep passing after the rename.

Regenerate the description snapshot (`UPDATE_TOOL_SNAPSHOT=1`, which writes
`tests/description_snapshot.json`) for the new docstring, review the diff, and rerun without
the variable, so `test_descriptions_match_snapshot` in `tests/test_tool_snapshot.py` passes.

Integration: `tests/test_mcp_client.py` (tool list size). If it fails, follow the tool-list
rule in `summary.md` (section "Tool list") before writing one line to
`pr_info/.blocked.txt` and stopping.
