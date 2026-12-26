# Step 2 — List and analyse all four action types

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step
> (`pr_info/steps/step_2.md`). Write the tests first and see them fail, then implement.
> Step 1 is done: the describe code lives in `action_describe.py`. One commit.

## WHERE

- `src/tableau_local_mcp/action_describe.py`
- `src/tableau_local_mcp/tools/actions.py` (`tableau_list_actions`)
- `src/tableau_local_mcp/tools/analysis_visuals.py` (`_analyze_actions`,
  `_format_visual_analysis`, docstring of `tableau_analyze_visuals`)
- `tests/tools/test_action_listing.py`

## WHAT

In `action_describe.py`:

```python
_TAG_TYPES = {
    "nav-action": "go-to-sheet",
    "edit-parameter-action": "parameter",
    "edit-group-action": "set",
}
# Param name -> label; parameter and set are shown by caption (see _ref_caption)
_PARAM_LABELS = {
    "target-parameter": "Parameter",
    "target-group": "Set",
    "source-field": "Field",
}

def _ref_caption(root: etree._Element, ref: str) -> str: ...
def _action_details(root: etree._Element, action: etree._Element) -> list[tuple[str, str]]: ...
```

- `_action_info`: `if action.tag in _TAG_TYPES: return _TAG_TYPES[action.tag], ""` comes first.
- `_describe_action` adds `"details": _action_details(root, action)`. It also applies the raw
  target fallback.
- The docstrings name the param names as Tableau knowledge that isn't verified against a real
  workbook.

## HOW

- `_command_params` and `_target_params` are imported from `action_xml`.
- `tableau_list_actions` and `_analyze_actions` loop over `_workbook_actions(root)` (from
  `action_xml`) instead of `root.findall(".//action")`. The empty check and "Total actions" use
  that list.
- `type_map` in `tableau_list_actions`: remove `"viz"`; the entries are `filter`, `highlight`,
  `url`, `go-to-sheet` → "Go to Sheet", `parameter` → "Change Parameter" and `set` →
  "Change Set Values".
- List line per detail, after the Target line: ``**{label}:** `{value}` ``.
- Analyse line per detail, after the Targets line: ``  - {label}: `{value}` ``.
- Docstrings:
  - `tableau_list_actions`: lists filter, highlight, URL, go-to-sheet, change-parameter and
    change-set-values actions of the workbook (not those of a datasource). A parameter action
    shows its parameter and source field, a set action its set; any other param is shown as
    `name: value`.
  - `tableau_analyze_visuals`: "Also lists the workbook's actions (filter, highlight, URL,
    go-to-sheet, parameter, set)."
  - `_analyze_actions`: the same list. Remove the comment about dashboard-level actions.

## ALGORITHM

```
_ref_caption(root, ref):
    ds_part, sep, rest = ref.partition("].[")
    if sep: ds = datasource in ./datasources/datasource with name == ds_part[1:]
            child = first child of ds with name == "[" + rest
            if child has a caption: return it
    return ref

_action_details(root, action):
    if action.tag == "action": return []
    for each param in _command_params(action) except name "target":
        label = _PARAM_LABELS.get(name, name)
        value = _ref_caption(root, value) if name in ("target-parameter", "target-group") else value
        append (label, value)

_describe_action, raw target fallback:
    if action.tag != "action" and not targets:
        targets = [p.get("value", "") for p in _target_params(action)]
```

## DATA

`_describe_action` returns `{"name", "type", "activation", "sources", "targets", "url",
"mappings", "details"}`. `details` is a `list[tuple[str, str]]` in param order, and `[]` for an
`<action>`.

## TESTS

`tests/tools/test_action_listing.py`. Add a fixture `four_actions(action_workbook) -> Path`
that adds:

- A filter "Filt" through `tableau_add_action` (`_add`).
- A parameter "Rate" through `tableau_add_parameter`. Its internal name is `[Parameter 1]`.
- A set "Top" through `tableau_add_set` on `Region` (`members=["East"]`). Then set the group's
  `name` to `[Set 1]` by hand, so that caption and name differ.
- Three hand-written actions, inserted with `_insert_in_order(actions, tag, _ACTIONS_ORDER)`.
  Each has `caption`, `name="[ActionN_X]"`, `<activation type="on-select"/>`,
  `<source dashboard="Dash" type="sheet" worksheet="Sheet 1"/>` and `<params>`:
  - `nav-action` "Go": `target=Sheet 4`
  - `edit-parameter-action` "SetP": `source-field=[federated.sales].[none:Region:nk]`,
    `target-parameter=[Parameters].[Parameter 1]`, `extra-thing=42` (an unknown param)
  - `edit-group-action` "SetS": `target-group=[federated.sales].[Set 1]`

Tests, parametrised over list and analyse where both apply (`TOOLS`; extend `Tool` with the
line formats needed):

- All four names appear, with their types: "Go to Sheet", "Change Parameter",
  "Change Set Values" (list); `(type: go-to-sheet)`, `(type: parameter)`, `(type: set)`
  (analyse).
- "Go" has Source `Sheet 1` and Target `Sheet 4`.
- "SetP" shows Parameter `` `Rate` `` and Field `` `[federated.sales].[none:Region:nk]` ``.
  "SetS" shows Set `` `Top` ``.
- The unknown param shows as `tool.detail.format("extra-thing", "42")`. `Tool` gains a field
  `detail`: ``"**{}:** `{}`"`` (list) and ``"  - {}: `{}`"`` (analyse), matching the line
  formats in HOW. The Parameter, Field and Set checks use the same format.
- A `nav-action` whose target is `Nowhere` shows Target `Nowhere`.
- A reference that is not found (`target-parameter=[Parameters].[Parameter 9]`) is shown as
  written.
- A datasource action is not listed. The helper `_ds_action(path)` adds `<actions>` to
  `federated.sales` with `_insert_in_ds_order`, holding `<action caption="DsAct"
  name="[Action9_DS]">` with `<activation type="on-select"/>` and
  `<command command="tsc:tsl-filter"><param name="field-captions"
  value="[federated.sales].[none:Amount:qk]"/></command>`. Steps 3 and 4 reuse it. In the
  listing, "DsAct" is not in the reply, and
  `**Total actions:** 4` (list) or `## Actions (4)` (analyse).
- Only presence is checked, never the absence of a field name: the field search matches parts
  of words (#100).

Slow or integration tests: none.
