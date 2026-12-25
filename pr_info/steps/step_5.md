# Step 5 — Action listings show type, URL and activation

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`) only.
Write the tests first and confirm they fail, then implement until they pass and the project's checks
are clean. Produce exactly one commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`: new `_action_info`
- `src/tableau_local_mcp/tools/actions.py`: `tableau_list_actions`
- `src/tableau_local_mcp/tools/analysis_visuals.py`: `_analyze_actions`, `_format_visual_analysis`
- `tests/tools/test_actions.py` (new)

## WHAT

```python
# xml_helpers.py
_COMMAND_TYPES = {"tsc:tsl-filter": "filter", "tsc:brush": "highlight", "tsc:tsl-navigate": "url"}

def _action_info(action: etree._Element) -> tuple[str, str]:
    """Return (type, url) of an action: type from its command, else type-v2/type; url from the url param."""
```

## ALGORITHM

```
command = action.find("command")
name = command.get("command", "") if command is not None else ""
action_type = _COMMAND_TYPES.get(name) or action.get("type-v2", action.get("type", ""))
url = value of command's <param name="url"> if present, else ""
return action_type, url
```

## HOW

- `tableau_list_actions`: `action_type, url = _action_info(action)`; `readable_type` from the existing
  `type_map` (fallback `"unknown"` when empty). Activation:
  `act = action.find("activation")`, `activation = act.get("type", "") if act is not None else action.get("activation", "")`.
  Print `**URL:**` only when `url` is set; the command name is no longer printed as URL.
- `_analyze_actions`: `a_info["type"], url = _action_info(action)`; store `a_info["url"] = url` when
  set, drop the `command` key. `_format_visual_analysis` prints `URL:` from `a["url"]`.

## DATA

`_analyze_actions` dicts: `name`, `type`, optional `sources`, `targets`, `url`.

## TESTS

`tests/tools/test_actions.py`, with `sheet_workbook`, a dashboard from `tableau_create_dashboard` placing
"Sheet 1", and actions from `tableau_add_action`:

- filter action → list shows `**Type:** Filter` and `**Activation:** On Select`; no `tsc:` in output
- highlight action with `activation="on-hover"` → `**Type:** Highlight`, `**Activation:** On Hover`
- url action → `**Type:** URL` and `**URL:** \`https://example.com\``
- `tableau_analyze_visuals` → `(type: filter)` / `(type: url)` and `URL: \`https://example.com\``,
  no `tsc:` in output

Slow/integration tests: none.
